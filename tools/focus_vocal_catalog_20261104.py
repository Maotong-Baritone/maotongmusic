"""Frozen 587-file delisting and cloud cleanup, preserving nine vocal/mixed records."""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
import website_sync
from tools.build_storage_manifest import build_manifest, file_sha256, write_manifest
from tools.delete_instrumental_trial_cloud_20261104 import head, live_bundle, references
from tools.trial_instrumental_delisting_20261104 import write_json

BATCH = 'vocal-focus-20261104'
AUDIT = ROOT / 'output' / 'instrumental_delisting' / '2026-11-04'
BASELINE = ROOT / 'backup' / 'deleted' / '_batches' / BATCH
CATEGORIES = {'器乐独奏', '器乐分谱', '室内乐', '管弦乐/交响曲', '协奏曲总谱'}
RECLASSIFY = {
    '36375e11-b695-4d23-9c94-ada08c699675': {'category': '艺术歌曲'},
    'bc122e23-a4d9-4cb6-9219-27f5ede38785': {'category': '艺术歌曲'},
    '43d8338f-3663-45eb-8a8a-e1b81f2954f1': {'category': '艺术歌曲'},
    '1740273e-736a-5411-97b3-9cd555576948': {'category': '乐谱书/曲集', 'sub_category': '器乐与康塔塔研究混合曲集', 'language': '德语'},
    'cad00ec5-a2f8-42cb-acc9-c055b9a2c357': {'category': '乐谱书/曲集', 'sub_category': '双钢琴与声乐混合曲集', 'language': '法语'},
    '6ed02fa2-5e42-42bc-a2ce-bbfda56afb94': {'category': '其他', 'sub_category': '舞台声乐作品'},
    '171a9ab9-f8fa-4155-95fa-4608c783e047': {'category': '其他', 'sub_category': '舞台声乐作品'},
    '946eb4bd-0b0a-5536-8fe9-97ed17588793': {'category': '合唱作品', 'sub_category': '声乐交响作品'},
    '467a2ae1-5b6a-56bd-9a0e-0232b492b079': {'category': '合唱作品', 'sub_category': '声乐交响作品'},
}
NAMES = ('data.json', 'logs.json', 'storage-manifest.json', 'literature.json')


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def safe_score(filename):
    path = ROOT / 'scores' / filename
    if path.is_symlink() or not path.resolve().is_relative_to((ROOT / 'scores').resolve()):
        raise RuntimeError('Unsafe local score path.')
    return path


def prepare():
    sources = {name: (ROOT / name).read_bytes() for name in NAMES}
    data = json.loads(sources['data.json'])
    manifests = {x['public_id']: x for x in json.loads(sources['storage-manifest.json'])['entries']}
    selected = [x for x in data if x['category'] in CATEGORIES and x['public_id'] not in RECLASSIFY]
    preserved = [x for x in data if x['public_id'] in RECLASSIFY]
    if len(selected) != 587 or len(preserved) != 9:
        raise RuntimeError('Expected the reviewed 587 deletions and nine preserved records.')
    for item in selected + preserved:
        entry = manifests[item['public_id']]
        source = safe_score(item['filename'])
        if source.stat().st_size != entry['file_size'] or file_sha256(source) != entry['sha256']:
            raise RuntimeError('Local PDF fingerprint changed: ' + item['public_id'])
        if item in selected and (item.get('has_lyrics') or (ROOT / 'lyrics' / f"{item['id']}.json").exists()):
            raise RuntimeError('Deletion selection includes a lyrics file; inspect before proceeding.')
    plan = dict(batch=BATCH, count=587, before_count=len(data), after_count=len(data)-587,
                total_bytes=sum(manifests[x['public_id']]['file_size'] for x in selected),
                baseline_hashes={name: hashlib.sha256(content).hexdigest() for name, content in sources.items()},
                entries=[dict(item=x, storage=manifests[x['public_id']], trash_entry=BATCH+'-'+x['public_id']) for x in selected],
                reclassified=[dict(before=x, changes={**RECLASSIFY[x['public_id']],
                                  'filename': RECLASSIFY[x['public_id']]['category']+'/'+x['public_id']+'.pdf'}) for x in preserved])
    if plan['total_bytes'] != 1204651395:
        raise RuntimeError('Reviewed byte total changed.')
    write_json(AUDIT / 'plan.json', plan)
    with (AUDIT / 'delisted.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['public_id', 'title', 'composer', 'category', 'instrumentation', 'bytes', 'storage_key'])
        for entry in plan['entries']:
            x, m = entry['item'], entry['storage']
            writer.writerow([x['public_id'], x['title'], x['composer'], x['category'], x.get('voice_types'), m['file_size'], m['storage_key']])
    print(json.dumps(dict(count=587, total_bytes=plan['total_bytes'], remaining=plan['after_count'], reclassified=9), ensure_ascii=False))


def apply():
    plan = read(AUDIT / 'plan.json')
    sources = {name: (ROOT / name).read_bytes() for name in NAMES}
    if {name: hashlib.sha256(value).hexdigest() for name, value in sources.items()} != plan['baseline_hashes'] or BASELINE.exists():
        raise RuntimeError('Catalog changed or this batch already started.')
    ids = {entry['item']['public_id'] for entry in plan['entries']}
    data = json.loads(sources['data.json'])
    retained = copy.deepcopy([x for x in data if x['public_id'] not in ids])
    updates = {x['before']['public_id']: x for x in plan['reclassified']}
    for item in retained:
        if item['public_id'] in updates:
            item.update(updates[item['public_id']]['changes'])
    if len(ids) != 587 or len(retained) != plan['after_count'] or any(x['category'] in CATEGORIES for x in retained):
        raise RuntimeError('Unexpected catalog scope.')
    moved, folders = [], []
    wrote = False
    with website_sync.publication_lock(ROOT):
        BASELINE.mkdir(parents=True, exist_ok=False)
        for name, content in sources.items():
            (BASELINE / name).write_bytes(content)
        write_json(BASELINE / 'plan.json', plan)
        connection = sqlite3.connect(ROOT / 'submissions.db', timeout=15)
        with sqlite3.connect(BASELINE / 'submissions.db') as snapshot:
            connection.backup(snapshot)
        try:
            connection.execute('PRAGMA foreign_keys=ON')
            connection.execute('BEGIN IMMEDIATE')
            for entry in plan['entries']:
                item = entry['item']
                source = safe_score(item['filename'])
                directory = (ROOT / 'backup' / 'deleted' / entry['trash_entry']).resolve()
                if directory.parent != (ROOT / 'backup' / 'deleted').resolve():
                    raise RuntimeError('Unsafe recycle-bin path.')
                if file_sha256(source) != entry['storage']['sha256']:
                    raise RuntimeError('PDF changed after preview.')
                directory.mkdir(exist_ok=False)
                folders.append(directory)
                target = directory / source.name
                source.rename(target)
                moved.append((source, target))
                write_json(directory / 'manifest.json', dict(version=1, batch=BATCH, deleted_at=now(),
                           reason='声乐方向调整；用户授权下架纯器乐和乐队分部，并删除对应云端对象；本地原件保留。',
                           item=item, files={'score': target.name}))
            for change in plan['reclassified']:
                source = safe_score(change['before']['filename'])
                target = safe_score(change['changes']['filename'])
                if target.exists():
                    raise RuntimeError('Reclassified PDF destination already exists.')
                target.parent.mkdir(parents=True, exist_ok=True)
                source.rename(target)
                moved.append((source, target))
            print('587 PDFs preserved in recycle bin; checking all retained PDF fingerprints...', flush=True)
            manifest = build_manifest(retained, ROOT / 'scores')
            if any((ROOT / name).read_bytes() != value for name, value in sources.items()):
                raise RuntimeError('Another local edit occurred; rolling back this batch.')
            logs = json.loads(sources['logs.json'])
            logs.insert(0, dict(date=datetime.now(timezone(timedelta(hours=-7))).strftime('%Y-%m-%d %H:%M'), type='update',
                        msg='网站聚焦声乐乐谱与音乐文献：下架587份纯器乐及器乐分谱；大型声乐、人声分谱与混合曲集保留。'))
            wrote = True
            write_json(ROOT / 'data.json', retained, indent=4)
            write_json(ROOT / 'logs.json', logs, indent=4)
            write_manifest(ROOT / 'storage-manifest.json', manifest)
            connection.executemany('DELETE FROM catalog_items WHERE public_id=?', [(x,) for x in ids])
            connection.executemany('UPDATE catalog_items SET category=?,filename=? WHERE public_id=?',
                [(x['changes']['category'],x['changes']['filename'],x['before']['public_id']) for x in plan['reclassified']])
            connection.commit()
        except Exception:
            connection.rollback()
            if wrote:
                for name in ('data.json', 'logs.json', 'storage-manifest.json'):
                    (ROOT / name).write_bytes(sources[name])
            for source, target in reversed(moved):
                if target.exists():
                    source.parent.mkdir(parents=True, exist_ok=True)
                    target.rename(source)
            for directory in folders:
                (directory / 'manifest.json').unlink(missing_ok=True)
                directory.rmdir()
            raise
        finally:
            connection.close()
    write_json(AUDIT / 'publication.json', dict(batch=BATCH, status='local_applied', delisted_count=587,
               pdf_bytes=plan['total_bytes'], reclassified_count=9, score_count=len(retained), document_count=25,
               cloud_objects_deleted=False, storage_bytes_released=0))
    print('Local catalog applied. Live publication and cloud deletion remain separate.', flush=True)


def cloud(execute):
    plan = read(AUDIT / 'plan.json')
    if plan != read(BASELINE / 'plan.json') or plan['count'] != 587 or plan['total_bytes'] != 1204651395:
        raise RuntimeError('Frozen deletion plan mismatch.')
    load_dotenv(ROOT / '.env')
    target = website_sync.storage_target()
    receipt_path = AUDIT / 'cloud_deletion_receipt.json'
    with website_sync.publication_lock(ROOT):
        local, sources = website_sync.load_bundle(ROOT)
        pointer, live = live_bundle(target)
        active_keys = references(local) | references(live)
        active_ids = {x['public_id'] for x in local['scores'] + live['scores']}
        def check(entry):
            x, m = entry['item'], entry['storage']
            key = f"scores/{x['public_id'][:2]}/{x['public_id']}.pdf"
            if m['storage_key'] != key or key in active_keys or x['public_id'] in active_ids:
                raise RuntimeError('Object still referenced or key mismatch: '+key)
            directory = ROOT / 'backup' / 'deleted' / entry['trash_entry']
            trash = read(directory / 'manifest.json')
            filename = trash['files']['score']
            path = directory / filename
            if directory.resolve().parent != (ROOT / 'backup' / 'deleted').resolve() or Path(filename).name != filename or path.is_symlink():
                raise RuntimeError('Unsafe backup path.')
            if trash['item'] != x or path.stat().st_size != m['file_size'] or file_sha256(path) != m['sha256']:
                raise RuntimeError('Backup fingerprint mismatch: '+key)
            remote = head(target, key)
            if not remote or remote['ContentLength'] != m['file_size'] or remote.get('Metadata', {}).get('sha256') != m['sha256']:
                raise RuntimeError('Remote fingerprint mismatch: '+key)
            return dict(key=key, public_id=x['public_id'], file_size=m['file_size'], sha256=m['sha256'], etag=remote['ETag'])
        print('Checking 587 local backups, remote fingerprints and active references...', flush=True)
        with ThreadPoolExecutor(max_workers=8) as pool:
            objects = list(pool.map(check, plan['entries']))
        preview = dict(batch=BATCH, count=587, total_bytes=plan['total_bytes'], objects=objects,
                       live_revision=pointer['revision'], score_count=pointer['score_count'], document_count=pointer['document_count'])
        if len({x['key'] for x in objects}) != 587:
            raise RuntimeError('Duplicate object keys.')
        preview_path = AUDIT / 'cloud_deletion_plan.json'
        if not execute:
            write_json(preview_path, preview)
            print(json.dumps({k:v for k,v in preview.items() if k!='objects'},ensure_ascii=False)); return
        if read(preview_path) != preview or receipt_path.exists():
            raise RuntimeError('Preview changed or cleanup already started; inspect before retrying.')
        if website_sync.get_pointer(target)[0] != pointer or website_sync.load_bundle(ROOT)[1] != sources:
            raise RuntimeError('Catalog changed; no cloud deletion performed.')
        receipt = dict(preview, status='deletion_started', started_at=now())
        write_json(receipt_path, receipt)
        result = target.client.delete_objects(Bucket=target.bucket, Delete={'Objects':[{'Key':x['key']} for x in objects], 'Quiet':False})
        receipt.update(deleted_response=result.get('Deleted',[]), errors=result.get('Errors',[]))
        write_json(receipt_path,receipt)
        with ThreadPoolExecutor(max_workers=8) as pool:
            states=list(pool.map(lambda x:head(target,x['key']), objects))
        absent=[x for x,state in zip(objects,states) if state is None]
        after,_=live_bundle(target)
        receipt.update(verified_absent_count=len(absent),storage_bytes_released=sum(x['file_size'] for x in absent),
                       live_pointer_unchanged=after==pointer,completed_at=now())
        exact_keys={x['Key'] for x in receipt['deleted_response']}=={x['key'] for x in objects}
        receipt['status']='verified_deleted' if len(absent)==587 and not receipt['errors'] and after==pointer and exact_keys else 'verification_incomplete'
        write_json(receipt_path,receipt)
        if receipt['status']!='verified_deleted':
            raise RuntimeError('Deletion verification incomplete; see receipt.')
        publication=read(AUDIT/'publication.json')
        publication.update(cloud_objects_deleted=True,cloud_deleted_count=587,cloud_deleted_at=receipt['completed_at'],
                           storage_bytes_released=receipt['storage_bytes_released'],cloud_deletion_status=receipt['status'])
        write_json(AUDIT/'publication.json',publication)
        print(json.dumps({k:receipt[k] for k in ('status','verified_absent_count','storage_bytes_released','live_pointer_unchanged')},ensure_ascii=False))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=('prepare','apply','cloud-preview','delete-cloud'),default='prepare')
    args=parser.parse_args()
    if args.phase=='prepare':prepare()
    elif args.phase=='apply':apply()
    else:cloud(args.phase=='delete-cloud')
