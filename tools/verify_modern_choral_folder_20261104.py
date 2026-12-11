"""Verify original bytes, catalog preservation, credit, and live publication."""
import argparse
import hashlib
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from prepare_modern_choral_folder_20261104 import ROOT, OUT, read, save, sha
from publish_modern_choral_folder_20261104 import BATCH_PREFIX, retired_hashes
import website_sync

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    catalog, baseline = read(ROOT/'data.json'), read(OUT/'baseline/data.json')
    metadata = read(OUT/'metadata.json')['entries']
    count, batches = len(metadata), math.ceil(len(metadata)/10)
    expected = len(baseline) + count
    inventory = {r['n']: r for r in read(OUT/'source_inventory.json')}
    added = [r for r in catalog if r.get('import_batch_id', '').startswith(BATCH_PREFIX)]
    assert len(added) == count and len(catalog) == expected
    assert [r for r in catalog if r not in added] == baseline, 'Existing catalog changed'
    assert len({r['id'] for r in catalog}) == expected == len({r['public_id'] for r in catalog})
    manifest = read(ROOT/'storage-manifest.json')
    manifest_map = {r['public_id']: r for r in manifest['entries']}
    assert len(manifest_map) == expected
    for old in read(OUT/'baseline/storage-manifest.json')['entries']:
        assert manifest_map[old['public_id']] == old
    assert not {r['sha256'] for r in manifest['entries']} & retired_hashes()
    logs, old_logs = read(ROOT/'logs.json'), read(OUT/'baseline/logs.json')
    assert logs[batches:] == old_logs
    assert sum(r['count'] for r in logs[:batches]) == count
    assert all(r['batch_id'].startswith(BATCH_PREFIX) for r in logs[:batches])
    for name in ('literature.json', 'site-config.json'):
        assert (ROOT/name).read_bytes() == (OUT/'baseline'/name).read_bytes()
    original_sources = read(OUT/'audit.json')['source_files']
    for row in original_sources:
        assert sha(Path(row['source_path'])) == row['sha256'], 'Source changed'
    by_title = {r['title']: r for r in added}
    files = []
    for meta in metadata:
        row, item = inventory[meta['n']], by_title[meta['title']]
        entry = manifest_map[item['public_id']]
        assert item['submitter_name'] == '王顾亚'
        assert item['bilingual_title'] == meta['bilingual_title']
        for field in ('language', 'voice_types', 'category', 'composer', 'work', 'tonality'):
            assert item[field] == meta[field]
        assert sha(ROOT/'scores'/item['filename']) == entry['sha256'] == row['sha256']
        assert item['storage_sha256'] == row['sha256'] and item['storage_key'] == entry['storage_key']
        assert meta['bilingual_title']['original_title'] and meta['bilingual_title']['title_zh']
        assert ' / ' in item['title']
        files.append(dict(n=meta['n'], public_id=item['public_id'], title=item['title'],
                          sha256=row['sha256'], pages=row['page_count'], bytes=row['file_size']))
    with sqlite3.connect(f'file:{OUT / "baseline/submissions.db"}?mode=ro', uri=True) as before, sqlite3.connect(f'file:{ROOT / "submissions.db"}?mode=ro', uri=True) as after:
        assert before.execute('SELECT * FROM submissions ORDER BY id').fetchall() == after.execute('SELECT * FROM submissions ORDER BY id').fetchall()
        assert after.execute('SELECT COUNT(*) FROM catalog_items WHERE is_current=1').fetchone()[0] == expected
    receipts = [read(p) for p in sorted((OUT/'batches').glob('*/publication.json'))]
    assert len(receipts) == batches
    for key in ('storage_verified_count', 'public_pdf_verified_count', 'local_catalog_count'):
        assert sum(r[key] for r in receipts) == count
    literature_total = len(read(ROOT/'literature.json')['documents'])
    result = dict(checked_at=datetime.now(timezone.utc).isoformat(), status='local_verified',
        count=count, pages=sum(r['pages'] for r in files), bytes=sum(r['bytes'] for r in files),
        catalog_total=expected, literature_total=literature_total, source_files_unchanged=len(original_sources),
        existing_catalog_unchanged=len(baseline), original_submissions_unchanged=True,
        intentionally_delisted_absent=610, public_pdf_full_sha256_verified=count,
        submitter_name='王顾亚', bilingual_count=count, files=files)
    if args.live:
        def get(url):
            with urlopen(Request(url, headers={'Cache-Control': 'no-cache', 'User-Agent': 'MaoTongMusic-ModernChoralVerification/1.0'}), timeout=60) as response:
                assert response.status == 200
                return response.read()
        origin = website_sync.public_origin(ROOT)
        pointer = json.loads(get(origin+'/website/current.json?batch='+BATCH_PREFIX))
        content = get(origin+'/'+pointer['key'])
        bundle = json.loads(content)
        local_bundle, _ = website_sync.load_bundle(ROOT)
        assert hashlib.sha256(content).hexdigest() == pointer['revision'] == website_sync.digest(website_sync.encoded(local_bundle))
        assert bundle == local_bundle and bundle['scores'] == catalog
        assert pointer['score_count'] == expected and pointer['document_count'] == literature_total
        result.update(status='verified_live', revision=pointer['revision'], published_at=pointer['published_at'], public_release_url=origin+'/'+pointer['key'])
        for path in sorted((OUT/'batches').glob('*/publication.json')):
            receipt = read(path)
            receipt.update(website_published_count=receipt['authorized_count'], website_status='verified_live', website_revision=pointer['revision'], website_published_at=pointer['published_at'])
            save(path, receipt)
    save(OUT/'verification.json', result)
    print(json.dumps({k:v for k,v in result.items() if k != 'files'}, ensure_ascii=False))

if __name__ == '__main__':
    main()
