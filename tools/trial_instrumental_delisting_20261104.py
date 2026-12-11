"""Bounded, reversible pilot: delist 23 instrumental PDFs; never delete R2 objects."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.build_storage_manifest import build_manifest, file_sha256, write_manifest
from website_sync import publication_lock

BATCH = 'instrumental-trial-20261104'
AUDIT = ROOT / 'output' / 'instrumental_delisting_trial' / '2026-11-04'
BASELINE = ROOT / 'backup' / 'deleted' / '_batches' / BATCH
IDS = frozenset('''
ce79fe4d-9191-5c26-bb98-5c76351ec6d4
3853fbcc-da11-54f6-bed5-eb2744f92488
a5def2af-8a49-5bab-a605-c8fda059fdbf
74a55bff-3088-59b5-adab-083382eda139
d8c79e08-bd95-5d9c-966a-44c1cfec523b
aa7bd41c-9d39-53ae-bf39-f19c691d4c8f
d3183782-7ed7-5760-a291-81b218f44f4e
bd3857c5-9910-544b-b0bc-95b498a3b141
163c0809-7279-5fe3-a396-6d2c3f2cc3d7
e02bcd2e-8089-5541-81f3-c5dfbd920017
18040fa8-7eca-5596-8258-e1df53b45328
ff618d2c-7e6f-593f-a4c7-6916ac528eec
b98e758f-76ac-5b10-b95c-80c23e1d874f
f44bcfff-6355-5b16-b9e9-e9846e1f8d05
39fda756-68dd-5652-a1a3-dbaf33a0267e
3bfc2e2b-3b22-56d2-95c8-38b668a5f563
5e645ea9-e9fc-5465-a788-01f4fb65c159
1a259d34-1f73-56c6-9b25-91a3f1109bc5
0b4b43d7-c3a5-5a47-a98f-c4c6f8da110c
9db844aa-442e-50a7-aee2-8f81369e2699
87b5784c-becf-5717-92fc-c287f7d821c0
db4c4806-75a1-52d2-aa7e-5cd1a6d0787f
25efb776-81a6-5059-8fd7-f8c71d0986ea
'''.split())
SOURCE_NAMES = ('data.json', 'logs.json', 'storage-manifest.json', 'literature.json')


def write_json(path, value, indent=2):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name('.' + path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=indent) + '\n', encoding='utf-8', newline='\n')
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def inspect():
    sources = {name: (ROOT / name).read_bytes() for name in SOURCE_NAMES}
    data = json.loads(sources['data.json'])
    manifest = json.loads(sources['storage-manifest.json'])
    entries = {row['public_id']: row for row in manifest['entries']}
    selected = [row for row in data if row['public_id'] in IDS]
    if len(selected) != 23 or {row['public_id'] for row in selected} != IDS:
        raise RuntimeError('Expected exactly the 23 frozen pilot entries; stop instead of expanding scope.')
    for row in selected:
        if row['category'] not in {'器乐独奏', '乐谱书/曲集'} or row['voice_types'] not in {'钢琴独奏', '小提琴'}:
            raise RuntimeError('Unexpected category/instrumentation: ' + row['title'])
        source = (ROOT / 'scores' / row['filename']).resolve()
        if not source.is_relative_to((ROOT / 'scores').resolve()) or source.is_symlink():
            raise RuntimeError('Unsafe score path')
        if row.get('has_lyrics') or (ROOT / 'lyrics' / f"{row['id']}.json").exists():
            raise RuntimeError('Pilot must not include lyrics files')
        entry = entries[row['public_id']]
        if source.stat().st_size != entry['file_size'] or file_sha256(source) != entry['sha256']:
            raise RuntimeError('PDF changed: ' + row['title'])
    plan = dict(batch=BATCH, count=23, before_count=len(data), after_count=len(data)-23,
                total_bytes=sum(entries[row['public_id']]['file_size'] for row in selected),
                cloud_objects_deleted=False, storage_bytes_released=0,
                baseline_hashes={name: hashlib.sha256(value).hexdigest() for name, value in sources.items()},
                entries=[dict(item=row, storage=entries[row['public_id']],
                              trash_entry=BATCH + '-' + row['public_id']) for row in selected])
    return sources, data, plan


def prepare():
    _, _, plan = inspect()
    write_json(AUDIT / 'plan.json', plan)
    lines = ['# 纯器乐试下架：第一批', '',
             '用户于2026-11-04授权先试下架一部分纯器乐；大型声乐作品保留。', '',
             f"本批23份，PDF共{plan['total_bytes']/1e6:.2f} MB。只调整公开目录，云端原PDF保留，当前释放空间为0。", '',
             '保留所有未入本批的条目及全部文献，包括歌剧、清唱剧、声乐交响曲、声乐伴奏和含声乐的混合曲集。', '',
             '| 标题 | 作曲者 | 大小（MB） |', '| --- | --- | ---: |']
    for entry in plan['entries']:
        item = entry['item']
        lines.append(f"| {item['title']} | {item['composer']} | {entry['storage']['file_size']/1e6:.2f} |")
    lines += ['', '恢复方法：在本地后台“回收站”中查找本批标题并恢复；回到“乐谱管理”，对恢复条目点击云朵按钮核验R2并补回存储清单，随后点击“同步网站”。云端已有相同PDF时会核验复用。',
              '整批恢复应按plan.json合并原条目，保留后来新增/修改的数据；不要用整份旧目录覆盖当前目录。',
              f'本批原始JSON和数据库快照位于 backup/deleted/_batches/{BATCH}/；各PDF在回收站对应目录。',
              '本批不改写PDF、不修改投稿审核状态、不更新导入源清单，不执行Git提交或网页界面部署。', '']
    (AUDIT / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({k: plan[k] for k in ('count', 'before_count', 'after_count', 'total_bytes', 'storage_bytes_released')}, ensure_ascii=False))


def apply():
    expected = json.loads((AUDIT / 'plan.json').read_text(encoding='utf-8'))
    with publication_lock(ROOT):
        sources, data, plan = inspect()
        if plan != expected or BASELINE.exists():
            raise RuntimeError('Preview changed or pilot already started; inspect before retrying.')
        remaining = [row for row in data if row['public_id'] not in IDS]
        print('Verifying fingerprints and rebuilding the retained catalog manifest...', flush=True)
        manifest = build_manifest(remaining, ROOT / 'scores')
        if any((ROOT / name).read_bytes() != content for name, content in sources.items()):
            raise RuntimeError('Catalog changed during verification; nothing delisted.')
        BASELINE.mkdir(parents=True, exist_ok=False)
        for name, content in sources.items():
            (BASELINE / name).write_bytes(content)
        write_json(BASELINE / 'plan.json', plan)
        connection = sqlite3.connect(ROOT / 'submissions.db', timeout=15)
        with sqlite3.connect(BASELINE / 'submissions.db') as snapshot:
            connection.backup(snapshot)
        moved = []
        created = []
        wrote_catalog = False
        try:
            connection.execute('PRAGMA foreign_keys=ON')
            connection.execute('BEGIN IMMEDIATE')
            for entry in plan['entries']:
                item = entry['item']
                directory = (ROOT / 'backup' / 'deleted' / entry['trash_entry']).resolve()
                source = (ROOT / 'scores' / item['filename']).resolve()
                if directory.parent != (ROOT / 'backup' / 'deleted').resolve():
                    raise RuntimeError('Trash path escaped workspace')
                directory.mkdir(exist_ok=False)
                created.append(directory)
                target = directory / source.name
                source.rename(target)
                moved.append((source, target))
                write_json(directory / 'manifest.json', dict(version=1, batch=BATCH,
                           deleted_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                           reason='声乐专题试下架；纯器乐，原文件保留，可恢复', item=item,
                           files={'score': target.name}))
            if any((ROOT / name).read_bytes() != content for name, content in sources.items()):
                raise RuntimeError('Catalog changed; rolling back pilot.')
            logs = json.loads(sources['logs.json'])
            date = datetime.now(timezone(timedelta(hours=-7))).strftime('%Y-%m-%d %H:%M')
            logs.insert(0, dict(date=date, type='update', msg='声乐专题试调整：下架23份纯器乐乐谱，保留大型声乐作品、声乐伴奏及音乐文献。'))
            wrote_catalog = True
            write_json(ROOT / 'data.json', remaining, indent=4)
            write_json(ROOT / 'logs.json', logs, indent=4)
            write_manifest(ROOT / 'storage-manifest.json', manifest)
            connection.executemany('DELETE FROM catalog_items WHERE public_id=?', [(identifier,) for identifier in IDS])
            connection.commit()
        except Exception:
            connection.rollback()
            if wrote_catalog:
                for name in ('data.json', 'logs.json', 'storage-manifest.json'):
                    (ROOT / name).write_bytes(sources[name])
            for source, target in reversed(moved):
                if target.exists():
                    target.rename(source)
            for directory in created:
                (directory / 'manifest.json').unlink(missing_ok=True)
                directory.rmdir()
            raise
        finally:
            connection.close()
        write_json(AUDIT / 'publication.json', dict(batch=BATCH, status='local_applied',
                   before_count=len(data), after_count=len(remaining), delisted_count=23,
                   pdf_bytes=plan['total_bytes'], cloud_objects_deleted=False, storage_bytes_released=0))
        print('Local pilot applied; 23 PDFs preserved in the admin recycle bin. Live sync pending.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    apply() if args.execute else prepare()
