"""Delete only the 23 explicitly authorized pilot objects after backup/reference checks."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from botocore.exceptions import ClientError
from dotenv import load_dotenv
import score_storage
import website_sync
from tools.build_storage_manifest import file_sha256
from tools.trial_instrumental_delisting_20261104 import AUDIT, BASELINE, BATCH, IDS

PREVIEW = AUDIT / 'cloud_deletion_plan.json'
RECEIPT = AUDIT / 'cloud_deletion_receipt.json'


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def head(target, key):
    try:
        return target.client.head_object(Bucket=target.bucket, Key=key)
    except ClientError as error:
        code = str(error.response.get('Error', {}).get('Code'))
        status = error.response.get('ResponseMetadata', {}).get('HTTPStatusCode')
        if status == 404 and code in {'404', 'NoSuchKey', 'NotFound'}:
            return None
        raise


def live_bundle(target):
    pointer, _ = website_sync.get_pointer(target)
    if not pointer or pointer.get('key') != f"website/releases/{pointer['revision']}.json":
        raise RuntimeError('Invalid live pointer; stop.')
    response = target.client.get_object(Bucket=target.bucket, Key=pointer['key'])
    content = response['Body'].read()
    if hashlib.sha256(content).hexdigest() != pointer['revision']:
        raise RuntimeError('Live release digest mismatch; stop.')
    bundle = json.loads(content)
    if len(bundle['scores']) != pointer['score_count'] or len(bundle['literature']['documents']) != pointer['document_count']:
        raise RuntimeError('Live release count mismatch; stop.')
    return pointer, bundle


def references(bundle):
    keys = {row.get('storage_key') or score_storage.storage_key_for(row['public_id']) for row in bundle['scores']}
    keys.update(row['storage_key'] for row in bundle['literature']['documents'])
    return keys


def preflight(target):
    plan = json.loads((AUDIT / 'plan.json').read_text(encoding='utf-8'))
    frozen = json.loads((BASELINE / 'plan.json').read_text(encoding='utf-8'))
    if plan != frozen or plan['count'] != 23 or plan['total_bytes'] != 485685714:
        raise RuntimeError('Frozen pilot plan changed; stop.')
    if {entry['item']['public_id'] for entry in plan['entries']} != IDS or len(plan['entries']) != 23:
        raise RuntimeError('Pilot ID allowlist changed; stop.')
    local, source_bytes = website_sync.load_bundle(ROOT)
    pointer, live = live_bundle(target)
    local_keys, live_keys = references(local), references(live)
    active_ids = {row['public_id'] for row in local['scores'] + live['scores']}
    selected = []
    for entry in plan['entries']:
        item, storage = entry['item'], entry['storage']
        identifier = item['public_id']
        key = f'scores/{identifier[:2]}/{identifier}.pdf'
        if storage['storage_key'] != key or identifier in active_ids or key in local_keys | live_keys:
            raise RuntimeError('Object is referenced or key differs from allowlist: ' + identifier)
        folder = ROOT / 'backup' / 'deleted' / entry['trash_entry']
        if folder.resolve().parent != (ROOT / 'backup' / 'deleted').resolve():
            raise RuntimeError('Unsafe recycle-bin folder.')
        trash = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
        filename = trash['files']['score']
        path = folder / filename
        if Path(filename).name != filename or path.is_symlink() or trash['item'] != item:
            raise RuntimeError('Invalid local backup metadata: ' + identifier)
        if path.stat().st_size != storage['file_size'] or file_sha256(path) != storage['sha256']:
            raise RuntimeError('Local backup verification failed: ' + identifier)
        with path.open('rb') as backup:
            if backup.read(5) != b'%PDF-':
                raise RuntimeError('Local backup is not a PDF.')
        remote = head(target, key)
        if not remote or remote['ContentLength'] != storage['file_size'] or remote.get('Metadata', {}).get('sha256') != storage['sha256']:
            raise RuntimeError('Remote object missing or fingerprint differs: ' + key)
        selected.append(dict(public_id=identifier, title=item['title'], key=key,
                             file_size=storage['file_size'], sha256=storage['sha256'], etag=remote['ETag']))
    preview = dict(batch=BATCH, operation='delete_only_listed_objects', count=23,
                   total_bytes=sum(row['file_size'] for row in selected),
                   local_backups_verified=23, active_references_found=0,
                   live_revision=pointer['revision'], score_count=pointer['score_count'],
                   document_count=pointer['document_count'], objects=selected)
    if len({row['key'] for row in selected}) != 23:
        raise RuntimeError('Duplicate deletion keys; stop.')
    return preview, source_bytes, pointer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    load_dotenv(ROOT / '.env')
    target = website_sync.storage_target()
    with website_sync.publication_lock(ROOT):
        print('Verifying all 23 local backups, cloud fingerprints and current catalog references...', flush=True)
        preview, source_bytes, pointer = preflight(target)
        if not args.execute:
            website_sync.atomic_json(PREVIEW, preview)
            print(json.dumps({key: preview[key] for key in ('count', 'total_bytes', 'local_backups_verified', 'active_references_found', 'score_count', 'document_count')}, ensure_ascii=False))
            return
        if json.loads(PREVIEW.read_text(encoding='utf-8')) != preview or RECEIPT.exists():
            raise RuntimeError('Preflight changed or deletion already started; inspect receipt before retrying.')
        if website_sync.load_bundle(ROOT)[1] != source_bytes or website_sync.get_pointer(target)[0] != pointer:
            raise RuntimeError('Catalog changed; no cloud files deleted.')
        receipt = dict(preview, status='deletion_started', started_at=now())
        website_sync.atomic_json(RECEIPT, receipt)
        # Exact allowlist only. Never enumerate or delete by prefix, never touch releases or literature.
        response = target.client.delete_objects(Bucket=target.bucket, Delete={
            'Objects': [{'Key': row['key']} for row in preview['objects']], 'Quiet': False})
        receipt.update(deleted_response=response.get('Deleted', []), errors=response.get('Errors', []))
        website_sync.atomic_json(RECEIPT, receipt)
        absent = [row for row in preview['objects'] if head(target, row['key']) is None]
        receipt.update(verified_absent_count=len(absent),
                       storage_bytes_released=sum(row['file_size'] for row in absent))
        after_pointer, after_bundle = live_bundle(target)
        receipt.update(live_pointer_unchanged=after_pointer == pointer,
                       live_score_count=len(after_bundle['scores']),
                       live_document_count=len(after_bundle['literature']['documents']))
        if receipt['errors'] or len(absent) != 23 or after_pointer != pointer:
            receipt['status'] = 'verification_incomplete'
            website_sync.atomic_json(RECEIPT, receipt)
            raise RuntimeError('Deletion requires follow-up; see cloud_deletion_receipt.json.')
        receipt.update(status='verified_deleted', completed_at=now())
        website_sync.atomic_json(RECEIPT, receipt)
        publication = json.loads((AUDIT / 'publication.json').read_text(encoding='utf-8'))
        publication.update(cloud_objects_deleted=True, cloud_deleted_count=23,
                           cloud_deleted_at=receipt['completed_at'], storage_bytes_released=receipt['storage_bytes_released'],
                           cloud_deletion_status='verified_deleted')
        website_sync.atomic_json(AUDIT / 'publication.json', publication)
        print(json.dumps({key: receipt[key] for key in ('status', 'verified_absent_count', 'storage_bytes_released', 'live_pointer_unchanged', 'live_score_count', 'live_document_count')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
