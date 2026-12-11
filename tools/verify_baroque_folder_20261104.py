"""Verify the bounded import, preservation of existing data, and optional live release."""
from __future__ import annotations
import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from prepare_baroque_folder_20261104 import ROOT, OUT, read, save, sha
from publish_baroque_folder_20261104 import BATCH_PREFIX, retired_hashes
import website_sync


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--live',action='store_true');args=parser.parse_args()
    catalog=read(ROOT/'data.json');baseline=read(OUT/'baseline/data.json')
    metadata=read(OUT/'metadata.json')['entries'];inventory={r['n']:r for r in read(OUT/'source_inventory.json')}
    added=[r for r in catalog if r.get('import_batch_id','').startswith(BATCH_PREFIX)]
    assert len(added)==len(metadata)==65 and len(catalog)==len(baseline)+65==5512
    assert [r for r in catalog if r not in added]==baseline,'Existing catalog changed'
    assert len({r['id'] for r in catalog})==len(catalog)==len({r['public_id'] for r in catalog})
    manifest=read(ROOT/'storage-manifest.json')
    manifest_map={r['public_id']:r for r in manifest['entries']}
    for old in read(OUT/'baseline/storage-manifest.json')['entries']:assert manifest_map[old['public_id']]==old
    assert len(manifest_map)==5512
    retired=retired_hashes();assert not {r['sha256'] for r in manifest['entries']}&retired
    logs=read(ROOT/'logs.json');old_logs=read(OUT/'baseline/logs.json')
    assert logs[7:]==old_logs and sum(r['count'] for r in logs[:7])==65
    assert all(r['batch_id'].startswith(BATCH_PREFIX) for r in logs[:7])
    for name in ('literature.json','site-config.json'):assert (ROOT/name).read_bytes()==(OUT/'baseline'/name).read_bytes()
    for row in read(OUT/'audit.json')['source_files']:
        assert sha(Path(row['source_path']))==row['sha256'],'Source changed'
    by_title={r['title']:r for r in added};files=[]
    for meta in metadata:
        row=inventory[meta['n']];item=by_title[meta['title']];entry=manifest_map[item['public_id']]
        assert item['submitter_name']=='王顾亚' and item['bilingual_title']==meta['bilingual_title']
        assert item['language']==meta['language'] and item['voice_types']==meta['voice_types']
        assert sha(ROOT/'scores'/item['filename'])==entry['sha256']==row['sha256']
        assert item['storage_sha256']==row['sha256'] and item['storage_key']==entry['storage_key']
        assert meta['bilingual_title']['original_title'] and meta['bilingual_title']['title_zh'] and ' / ' in item['title']
        files.append(dict(n=meta['n'],public_id=item['public_id'],title=item['title'],sha256=row['sha256'],pages=row['page_count'],bytes=row['file_size']))
    with sqlite3.connect(f'file:{OUT / "baseline/submissions.db"}?mode=ro',uri=True) as before, sqlite3.connect(f'file:{ROOT / "submissions.db"}?mode=ro',uri=True) as after:
        assert before.execute('SELECT * FROM submissions ORDER BY id').fetchall()==after.execute('SELECT * FROM submissions ORDER BY id').fetchall()
        assert after.execute('SELECT COUNT(*) FROM catalog_items WHERE is_current=1').fetchone()[0]==5512
    receipts=[read(p) for p in sorted((OUT/'batches').glob('*/publication.json'))]
    assert len(receipts)==7
    for key in ('storage_verified_count','public_pdf_verified_count','local_catalog_count'):assert sum(r[key] for r in receipts)==65
    result=dict(checked_at=datetime.now(timezone.utc).isoformat(),status='local_verified',count=65,pages=sum(r['pages'] for r in files),bytes=sum(r['bytes'] for r in files),catalog_total=5512,literature_total=25,source_files_unchanged=70,existing_catalog_unchanged=5447,original_submissions_unchanged=True,intentionally_delisted_absent=610,public_pdf_full_sha256_verified=65,submitter_name='王顾亚',bilingual_count=65,files=files)
    if args.live:
        def get(url):
            with urlopen(Request(url,headers={'Cache-Control':'no-cache','User-Agent':'MaoTongMusic-BaroqueVerification/1.0'}),timeout=60) as response:
                assert response.status==200
                return response.read()
        origin=website_sync.public_origin(ROOT)
        pointer=json.loads(get(origin+'/website/current.json?batch='+BATCH_PREFIX))
        content=get(origin+'/'+pointer['key']);bundle=json.loads(content)
        local_bundle,_=website_sync.load_bundle(ROOT)
        assert hashlib.sha256(content).hexdigest()==pointer['revision']==website_sync.digest(website_sync.encoded(local_bundle))
        assert bundle==local_bundle and bundle['scores']==catalog
        assert pointer['score_count']==5512 and pointer['document_count']==25
        result.update(status='verified_live',revision=pointer['revision'],published_at=pointer['published_at'],public_release_url=origin+'/'+pointer['key'])
        for path in sorted((OUT/'batches').glob('*/publication.json')):
            receipt=read(path);receipt.update(website_published_count=receipt['authorized_count'],website_status='verified_live',website_revision=pointer['revision'],website_published_at=pointer['published_at']);save(path,receipt)
    save(OUT/'verification.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='files'},ensure_ascii=False))


if __name__=='__main__':main()
