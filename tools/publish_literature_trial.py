"""Publish only the three inspected books to separate R2 literature objects."""
import argparse
import concurrent.futures
import hashlib
import json
import sys
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
import score_storage
from tools.sync_object_storage import ManifestEntry,S3Target,file_sha256
from tools.publish_brahms_op116 import atomic_bytes,prepend_json,json_bytes
from tools.publish_local_musicals import denver_now
from tools.validate_literature import validate

OUT=ROOT/'output/literature_trial/2026-10-29'
SOURCE=Path('C:/Users/yumao/Desktop/Sheetmusic/书').resolve()
ORIGIN='https://scores.maotong.me'


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def save(data):atomic_bytes(OUT/'publication.json',json_bytes(data))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--execute',action='store_true');args=parser.parse_args()
    draft=read(OUT/'draft_catalog.json');inventory=read(OUT/'source_inventory.json');auth=read(OUT/'authorization.json')
    assert len(draft['documents'])==len(inventory)==auth['selected_count']==3
    assert auth['classification_choice']=='8个宽方向＋细分标签（推荐）'
    assert not validate(draft)
    score_snapshot={name:(ROOT/name).read_bytes() for name in ['data.json','storage-manifest.json','site-config.json']}
    db_hash=file_sha256(ROOT/'submissions.db')
    old_literature=(ROOT/'literature.json').read_bytes();old_logs=(ROOT/'logs.json').read_bytes()
    existing=read(ROOT/'literature.json')['documents']
    already=bool(existing)
    if already:
        assert existing==draft['documents'] and sum(r.get('batch_id')=='literature-trial-20261029' for r in json.loads(old_logs))==1
    else:assert not any(r.get('batch_id')=='literature-trial-20261029' for r in json.loads(old_logs))
    score_hashes={r['sha256'] for r in read(ROOT/'storage-manifest.json')['entries']}
    entries=[]
    for doc,row,approved in zip(draft['documents'],inventory,auth['files']):
        path=Path(row['source_path']).resolve()
        assert path.is_relative_to(SOURCE) and approved['sha256']==row['sha256']==doc['sha256']
        assert file_sha256(path)==doc['sha256'] and path.stat().st_size==doc['file_size']
        assert doc['sha256'] not in score_hashes, 'Existing identical library PDF; review before adding'
        rendered=read(ROOT/f'tmp/pdfs/literature-trial/{row["n"]:02d}/rendered.json')
        assert rendered['pages']==doc['page_count'] and rendered['sha256']==doc['sha256']
        entries.append(ManifestEntry(doc['id'],row['relative_path'],doc['storage_key'],doc['file_size'],doc['sha256'],path))
    print(json.dumps({'books':3,'pages':sum(d['page_count'] for d in draft['documents']),'already_published':already,'execute':args.execute},ensure_ascii=False),flush=True)
    if not args.execute or already:return
    load_dotenv(ROOT/'.env')
    assert read(ROOT/'site-config.json')['scoreStorage']['baseUrl'].rstrip('/')==ORIGIN
    target=S3Target(**vars(score_storage._configuration(force=True)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:states=list(pool.map(target.inspect,entries))
    assert not any(s.status=='different' for s in states), 'Conflicting R2 object; no writes made'
    backup=ROOT/'backup/literature_publications'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup.mkdir(parents=True,exist_ok=False)
    (backup/'literature.json').write_bytes(old_literature);(backup/'logs.json').write_bytes(old_logs)
    receipt={'batch_id':'literature-trial-20261029','status':'uploading','books':3,'pages':1307,
             'backup_directory':str(backup.relative_to(ROOT)),'rights_review_status':'deferred_by_user','rights_confirmed':False,
             'public_pdf_verified_count':0,'website_status':'not_deployed','files':draft['documents']}
    save(receipt)
    def upload(pair):
        entry,state=pair
        if state.status!='verified':target.upload(entry)
        assert target.inspect(entry).status=='verified'
        h=hashlib.sha256();size=0
        with urlopen(Request(ORIGIN+'/'+entry.storage_key,headers={'User-Agent':'MaoTongMusic-LiteraturePublication'}),timeout=60) as response:
            assert response.status==200
            for chunk in iter(lambda:response.read(1024*1024),b''):h.update(chunk);size+=len(chunk)
        assert h.hexdigest()==entry.sha256 and size==entry.file_size
        assert file_sha256(entry.source)==entry.sha256
        print('Public PDF verified: '+entry.public_id,flush=True)
        return entry.public_id
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:verified=list(pool.map(upload,zip(entries,states)))
    receipt.update(status='public_pdfs_verified',public_pdf_verified_count=len(verified));save(receipt)
    assert (ROOT/'literature.json').read_bytes()==old_literature and (ROOT/'logs.json').read_bytes()==old_logs
    assert all((ROOT/name).read_bytes()==value for name,value in score_snapshot.items())
    assert file_sha256(ROOT/'submissions.db')==db_hash
    log={'date':denver_now().strftime('%Y-%m-%d %H:%M'),'type':'add','batch_id':receipt['batch_id'],'count':3,
         'msg':'新增音乐文献页：采用8个学科方向与细分标签，首批收录3本书籍、共1307页，涵盖音乐思想与作曲家研究、和声理论及法国艺术歌曲诠释；作者、译者、版本与相关作曲家分别著录。'}
    new_literature=json_bytes(draft);new_logs=prepend_json(old_logs,[log])
    atomic_bytes(ROOT/'literature.json',new_literature)
    try:
        assert (ROOT/'logs.json').read_bytes()==old_logs
        atomic_bytes(ROOT/'logs.json',new_logs)
    except Exception:
        if (ROOT/'literature.json').read_bytes()==new_literature:atomic_bytes(ROOT/'literature.json',old_literature)
        raise
    receipt.update(status='catalog_written_awaiting_deployment',website_status='awaiting_deployment',
                   catalog_score_count=len(read(ROOT/'data.json')),score_catalog_unchanged=True,submissions_unchanged=True)
    save(receipt)
    print(json.dumps({'public_pdf_verified_count':len(verified),'literature_count':3,'score_count':receipt['catalog_score_count']},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
