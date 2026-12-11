"""Archive published score originals to a separate drive, then optionally evict local copies."""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import score_storage
import website_sync
from tools.sync_object_storage import (
    LocalDirectoryTarget, ManifestEntry, file_sha256, resolve_inside, safe_relative_path,
)


def live_scores(target):
    pointer, _ = website_sync.get_pointer(target)
    if not pointer or pointer.get('key') != f"website/releases/{pointer['revision']}.json":
        raise ValueError('线上目录指针无效')
    body = target.client.get_object(Bucket=target.bucket, Key=pointer['key'])['Body']
    with body:
        snapshot = body.read()
    if website_sync.digest(snapshot) != pointer['revision']:
        raise ValueError('线上目录摘要不匹配')
    rows = json.loads(snapshot)['scores']
    by_id = {row['public_id']: row for row in rows}
    if len(rows) != len(by_id) or len(rows) != pointer['score_count']:
        raise ValueError('线上乐谱数量或标识无效')
    return pointer['revision'], by_id


def archive_entries(data, manifest, public, destination):
    scores = ROOT / 'scores'
    seen = set()
    result = []
    for item in data:
        identifier = item['public_id']
        live = public.get(identifier)
        record = score_storage.matching_manifest_record(item, manifest)
        if not live or not record or not score_storage.matching_manifest_record(live, manifest):
            continue
        relative = safe_relative_path(item['filename'], label='乐谱文件名')
        source = resolve_inside(scores, relative, label='乐谱原件')
        if source != scores.joinpath(*relative.parts) or source.suffix.lower() != '.pdf':
            raise ValueError(f'乐谱路径不是普通 PDF：{relative}')
        if source in seen:
            raise ValueError(f'目录中重复使用乐谱路径：{relative}')
        seen.add(source)
        name = f'scores/{relative.as_posix()}'
        entry = ManifestEntry(identifier, name, name, record['file_size'], record['sha256'], source)
        if source.exists() or destination.destination_for(entry).exists():
            result.append((record, entry))
    return result


def copy_entry(destination, entry):
    state = destination.inspect(entry)
    if state.status == 'verified':
        return
    if state.status != 'missing' or not entry.source.is_file():
        raise ValueError(f'归档目标有冲突或原件缺失：{entry.source_path}')
    destination.upload(entry)


def backup_delisted(destination):
    recycle = ROOT / 'backup' / 'deleted'
    batches = ('instrumental-trial-20261104', 'vocal-focus-20261104')
    directories = [d for d in recycle.iterdir() if d.is_dir() and d.name.startswith(tuple(b + '-' for b in batches))]
    if len(directories) != 610 or any(len(list(d.glob('*.pdf'))) != 1 for d in directories):
        raise ValueError('下架回收站数量与两批回执不一致')
    directories.extend(recycle / '_batches' / batch for batch in batches)
    for directory in directories:
        for path in directory.rglob('*'):
            if path.resolve() != path:
                raise ValueError(f'回收站存在链接：{path}')
            if path.is_file():
                name = path.relative_to(ROOT).as_posix()
                copy_entry(destination, ManifestEntry('', name, name, path.stat().st_size, file_sha256(path), path))
    print('已校验 610 份下架备份及其回收站记录。', flush=True)


def require_admin_stopped():
    port = int(os.environ.get('ADMIN_PORT', '5000'))
    try:
        with socket.socket() as probe:
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            probe.bind(('127.0.0.1', port))
    except OSError as error:
        raise ValueError('无法独占后台端口，请停止本地后台后重试') from error


def run(archive, *, evict=False, expected=None, include_delisted=False):
    archive = archive.resolve()
    if archive.is_relative_to(ROOT) or ROOT.is_relative_to(archive) or (archive.drive and archive.drive == ROOT.drive):
        raise ValueError('请选择项目所在卷之外的备份目录')
    if evict:
        require_admin_stopped()
    destination = LocalDirectoryTarget(archive, source_scores_dir=ROOT / 'scores')
    data_path = ROOT / 'data.json'
    manifest_path = ROOT / 'storage-manifest.json'
    with website_sync.publication_lock(ROOT):
        data_bytes, manifest_bytes = data_path.read_bytes(), manifest_path.read_bytes()
        manifest = score_storage.manifest_records(manifest_path)
        target = website_sync.storage_target()
        revision, public = live_scores(target)
        entries = archive_entries(json.loads(data_bytes), manifest, public, destination)
        if not entries or (expected is not None and len(entries) != expected):
            raise ValueError(f'可归档 {len(entries)} 份，未达到指定数量 {expected}')
        count, size = len(entries), sum(entry.file_size for _, entry in entries)
        archive_id = website_sync.digest(data_bytes + b'\0' + manifest_bytes + b'\0' + revision.encode('ascii'))
        snapshot = archive / 'snapshots' / archive_id
        receipt_path = snapshot / 'receipt.json'
        receipt = dict(revision=revision, archive_id=archive_id, count=count, bytes=size)

        if not evict:
            with ThreadPoolExecutor(max_workers=10) as pool:
                jobs = pool.map(lambda pair: score_storage.verify_remote_pdf(pair[0], target), entries)
                for index, _ in enumerate(jobs, 1):
                    if index % 500 == 0 or index == count:
                        print(f'R2 已核验 {index}/{count}', flush=True)
            for index, (_, entry) in enumerate(entries, 1):
                copy_entry(destination, entry)
                if index % 500 == 0 or index == count:
                    print(f'独立备份已校验 {index}/{count}', flush=True)
            if include_delisted:
                backup_delisted(destination)
            if data_path.read_bytes() != data_bytes or manifest_path.read_bytes() != manifest_bytes:
                raise ValueError('备份期间目录变动，请重新运行')
            snapshot.mkdir(parents=True, exist_ok=True)
            (snapshot / 'data.json').write_bytes(data_bytes)
            (snapshot / 'storage-manifest.json').write_bytes(manifest_bytes)
            website_sync.atomic_json(receipt_path, dict(receipt, verified_at=datetime.now(timezone.utc).isoformat(),
                                                       delisted=610 if include_delisted else 0))
            print(json.dumps(receipt, ensure_ascii=False), flush=True)
            return

        saved = json.loads(receipt_path.read_bytes())
        if (any(saved.get(key) != value for key, value in receipt.items())
                or (include_delisted and saved.get('delisted') != 610)
                or (snapshot / 'data.json').read_bytes() != data_bytes
                or (snapshot / 'storage-manifest.json').read_bytes() != manifest_bytes):
            raise ValueError('独立备份回执与当前目录不一致，请先重新备份')
        if (datetime.now(timezone.utc) - datetime.fromisoformat(saved['verified_at'])).total_seconds() > 86400:
            raise ValueError('R2 核验已超过 24 小时，请先重新核验')
        to_remove = []
        for index, (_, entry) in enumerate(entries, 1):
            if destination.inspect(entry).status != 'verified':
                raise ValueError(f'独立备份未通过重新核验：{entry.source_path}')
            if entry.source.exists():
                stat = entry.source.stat()
                if stat.st_size != entry.file_size or file_sha256(entry.source) != entry.sha256:
                    raise ValueError(f'本地原件和备份不一致：{entry.source_path}')
                to_remove.append((entry.source, stat))
            if index % 500 == 0 or index == count:
                print(f'清理前复核 {index}/{count}', flush=True)
        if data_path.read_bytes() != data_bytes or manifest_path.read_bytes() != manifest_bytes:
            raise ValueError('复核期间目录变动，未清理本地副本')
        pointer, _ = website_sync.get_pointer(target)
        if not pointer or pointer['revision'] != revision:
            raise ValueError('复核期间线上目录变动，未清理本地副本')
        require_admin_stopped()
        for source, stat in to_remove:
            if source.resolve() != source:
                raise ValueError(f'本地原件路径在复核后变动：{source}')
            current = source.stat()
            if (current.st_size, current.st_mtime_ns, current.st_ino) != (stat.st_size, stat.st_mtime_ns, stat.st_ino):
                raise ValueError(f'本地原件在复核后变动：{source}')
        for source, _ in to_remove:
            source.unlink()
        print(json.dumps(dict(receipt, removed=len(to_remove), released_bytes=sum(stat.st_size for _, stat in to_remove))),
              flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--evict', action='store_true', help='复核已存在的备份后清理本地副本')
    parser.add_argument('--expect-count', type=int)
    parser.add_argument('--include-delisted', action='store_true', help='同时备份 2026-11-04 两批下架原件')
    args = parser.parse_args()
    load_dotenv(ROOT / '.env')
    run(args.archive, evict=args.evict, expected=args.expect_count, include_delisted=args.include_delisted)


if __name__ == '__main__':
    main()
