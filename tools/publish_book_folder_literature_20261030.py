"""Publish only nine reviewed references; preserve score and submission data."""
import argparse
import concurrent.futures
import copy
import hashlib
import json
import shutil
import sys
import uuid
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import Request,urlopen
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
import score_storage
from tools.sync_object_storage import ManifestEntry,S3Target,file_sha256
from tools.publish_brahms_op116 import atomic_bytes,json_bytes,prepend_json
from tools.publish_local_musicals import denver_now
from tools.validate_literature import validate

BASE=ROOT/'output/local_sheetmusic/2026-10-30/book_folder'
OUT=BASE/'literature'
ORIGIN='https://scores.maotong.me'
BATCH='book-folder-20261030-literature'
NUMBERS=[1,4,6,8,9,10,11,12,13]


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def save(receipt):atomic_bytes(OUT/'publication.json',json_bytes(receipt))


def prepare():
    OUT.mkdir(parents=True,exist_ok=True)
    inventory={r['n']:r for r in read(BASE/'source_inventory.json')}
    metadata=read(BASE/'metadata.json')['literature'];assert [r['n'] for r in metadata]==NUMBERS
    catalog=read(BASE/'baseline/literature.json');original=copy.deepcopy(catalog['documents']);assert len(original)==5
    private=OUT/'validation_root'
    for doc in original:
        target=private/doc['cover'];target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/doc['cover'],target)
    docs=[]
    for m in metadata:
        row=inventory[m['n']];id=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:literature:sha256:'+row['sha256']))
        doc=copy.deepcopy(m);doc.pop('n');doc.update(id=id,document_type='book',page_count=row['page_count'],file_size=row['file_size'],sha256=row['sha256'],storage_key=f'literature/{id[:2]}/{id}.pdf',cover=f'img/literature/{id}.jpg',added_at='2026-10-30',source='用户提供的PDF文件')
        doc.setdefault('translators',[]);doc.setdefault('is_translation',False);doc.setdefault('related_composers',[]);doc.setdefault('original_title','');doc.setdefault('isbn','')
        target=private/doc['cover'];target.parent.mkdir(parents=True,exist_ok=True)
        with Image.open(BASE/f'previews/{m["n"]:02d}/page-0001.jpg') as image:
            image=image.convert('RGB');image.thumbnail((420,600));image.save(target,quality=84,optimize=True)
        docs.append(doc)
    catalog['documents']=docs+original;assert len(docs)==9 and sum(d['page_count'] for d in docs)==2039
    errors=validate(catalog,root=private);assert not errors,errors
    frozen=OUT/'draft_catalog.json'
    if frozen.exists():assert read(frozen)==catalog,'Frozen literature changed'
    atomic_bytes(frozen,json_bytes(catalog))
    atomic_bytes(OUT/'authorization.json',json_bytes(dict(user_instruction='继续上传该文件夹中的内容',standing_literature_classification='8个宽方向＋细分标签（推荐）',source_root=read(BASE/'audit.json')['source_root'],files=[dict(n=m['n'],sha256=inventory[m['n']]['sha256']) for m in metadata],rights_confirmed=False,rights_review_status='deferred_by_user')))
    return catalog,docs,inventory


def main():
    p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');a=p.parse_args();catalog,docs,inventory=prepare()
    existing=read(ROOT/'literature.json')['documents'];original=read(BASE/'baseline/literature.json')['documents']
    if existing==catalog['documents']:
        assert sum(r.get('batch_id')==BATCH for r in read(ROOT/'logs.json'))==1
        print('All nine references are already cataloged; no writes made.');return
    assert existing==original
    source_root=Path(read(BASE/'audit.json')['source_root']).resolve();entries=[]
    for doc,n in zip(docs,NUMBERS):
        row=inventory[n];path=Path(row['source_path']).resolve();proof=BASE/'render_checks'/f'{n:02d}.json'
        if not proof.exists():proof=ROOT/f'tmp/pdfs/book-folder-20261030/{n:02d}/rendered.json'
        render=read(proof);assert path.is_relative_to(source_root) and file_sha256(path)==doc['sha256']
        assert render['pages']==doc['page_count'] and render['sha256']==doc['sha256']
        assert doc['sha256'] not in {r['sha256'] for r in read(ROOT/'storage-manifest.json')['entries']}
        entries.append(ManifestEntry(doc['id'],row['relative_path'],doc['storage_key'],doc['file_size'],doc['sha256'],path))
    print(json.dumps(dict(documents=9,pages=2039,execute=a.execute)),flush=True)
    if not a.execute:return
    assert read(BASE/'scores/publication.json')['website_status']=='verified_live'
    assert read(BASE/'scores/publication.json')['browser_verified']
    assert len(read(ROOT/'data.json'))==5175
    names=['literature.json','logs.json','data.json','storage-manifest.json','site-config.json'];snapshots={n:(ROOT/n).read_bytes() for n in names};db_sha=file_sha256(ROOT/'submissions.db')
    assert not any(r.get('batch_id')==BATCH for r in read(ROOT/'logs.json'))
    load_dotenv(ROOT/'.env');target=S3Target(**vars(score_storage._configuration(force=True)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:states=list(pool.map(target.inspect,entries))
    assert not any(s.status=='different' for s in states),'Conflicting R2 object'
    backup=ROOT/'backup/literature_publications'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ');backup.mkdir(parents=True,exist_ok=False)
    for name in ['literature.json','logs.json']:(backup/name).write_bytes(snapshots[name])
    receipt=dict(batch_id=BATCH,status='uploading',documents=9,pages=2039,backup_directory=str(backup.relative_to(ROOT)),rights_confirmed=False,rights_review_status='deferred_by_user',public_pdf_verified_count=0,website_status='not_deployed',files=docs)
    save(receipt)
    def upload(pair):
        entry,state=pair
        if state.status!='verified':target.upload(entry)
        assert target.inspect(entry).status=='verified'
        digest=hashlib.sha256();size=0
        with urlopen(Request(ORIGIN+'/'+entry.storage_key,headers={'User-Agent':'MaoTongMusic-BookFolderPublication/1.0'}),timeout=60) as response:
            assert response.status==200
            for chunk in iter(lambda:response.read(1024*1024),b''):digest.update(chunk);size+=len(chunk)
        assert digest.hexdigest()==entry.sha256 and size==entry.file_size
        print('Public reference PDF verified: '+entry.public_id,flush=True);return entry.public_id
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:verified=list(pool.map(upload,zip(entries,states)))
    receipt.update(public_pdf_verified_count=len(verified),public_pdf_verified_ids=verified,status='public_pdfs_verified');save(receipt)
    assert all((ROOT/n).read_bytes()==v for n,v in snapshots.items()) and file_sha256(ROOT/'submissions.db')==db_sha
    for doc in docs:
        dest=ROOT/doc['cover'];dest.parent.mkdir(parents=True,exist_ok=True);source=OUT/'validation_root'/doc['cover'];assert not dest.exists() or dest.read_bytes()==source.read_bytes();shutil.copyfile(source,dest)
    assert not validate(catalog)
    log=dict(date=denver_now().strftime('%Y-%m-%d %H:%M'),type='add',batch_id=BATCH,count=9,msg='音乐文献库新增9份、共2039页：和声习题册、亚历山大技巧、瓦格纳研究、3份歌唱咬字节选，以及3份写作与沟通通用参考资料。节选实际页数与范围已注明，缺少依据的出版年份、机构保留未核。')
    new_lit=json_bytes(catalog);new_logs=prepend_json(snapshots['logs.json'],[log]);atomic_bytes(ROOT/'literature.json',new_lit)
    try:
        assert (ROOT/'logs.json').read_bytes()==snapshots['logs.json'];atomic_bytes(ROOT/'logs.json',new_logs)
    except Exception:
        if (ROOT/'literature.json').read_bytes()==new_lit:atomic_bytes(ROOT/'literature.json',snapshots['literature.json'])
        raise
    assert all((ROOT/n).read_bytes()==snapshots[n] for n in ['data.json','storage-manifest.json','site-config.json']) and file_sha256(ROOT/'submissions.db')==db_sha
    receipt.update(status='catalog_written_awaiting_deployment',website_status='awaiting_deployment',score_catalog_unchanged=True,submissions_unchanged=True);save(receipt)
    print(json.dumps(dict(public_pdf_verified_count=9,literature_count=14,score_count=5175)),flush=True)


if __name__=='__main__':main()
