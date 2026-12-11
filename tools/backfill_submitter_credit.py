"""Backfill only confirmed approved submission credits; never publish contact details."""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    import admin_tool as admin
    import submission_store as store
    snapshot = (ROOT / 'data.json').read_bytes()
    data, logs = admin.load_data_and_log()
    original = json.loads(json.dumps(data, ensure_ascii=False))
    changes = []
    for row in store.list_submissions('approved'):
        matches = [item for item in data if item.get('public_id') == row['public_id']
                   and item['id'] == row['published_item_id']]
        if len(matches) != 1:
            raise RuntimeError('Approved submission does not match exactly one catalog item.')
        item = matches[0]
        name = row['submitter_name'].strip()
        if not name:
            continue
        existing = item.get('submitter_name', '')
        if existing and existing != name:
            raise RuntimeError('Existing public credit differs; it was not overwritten.')
        if existing == name:
            continue
        item['submitter_name'] = name
        changes.append({'public_id': item['public_id'], 'item_id': item['id'], 'submitter_name': name})
    if args.execute and changes:
        backup = ROOT / 'private_uploads/review-backups' / ('submitter-credit-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
        backup.mkdir(parents=True)
        for name in ('data.json', 'logs.json'):
            shutil.copy2(ROOT / name, backup / name)
        with sqlite3.connect(ROOT / 'submissions.db') as source, sqlite3.connect(backup / 'submissions.db') as target:
            source.backup(target)
        if (ROOT / 'data.json').read_bytes() != snapshot:
            raise RuntimeError('Catalog changed concurrently; backfill cancelled.')
        admin.add_log(logs, 'update', f'补充{len(changes)}份用户投稿乐谱的公开署名。')
        admin.save_all(data, logs)
        current = json.loads((ROOT / 'data.json').read_text(encoding='utf-8-sig'))
        ids = {row['public_id'] for row in changes}
        for before, after in zip(original, current, strict=True):
            expected = dict(before)
            if before['public_id'] in ids:
                expected['submitter_name'] = next(row['submitter_name'] for row in changes if row['public_id'] == before['public_id'])
            if expected != after:
                raise RuntimeError('Unexpected catalog mutation; inspect the private backup.')
    receipt = {'executed': args.execute, 'changes': changes, 'contact_fields_added': False}
    output = ROOT / 'output/user_submissions'
    output.mkdir(parents=True, exist_ok=True)
    (output / 'submitter_credit_backfill.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == '__main__':
    main()
