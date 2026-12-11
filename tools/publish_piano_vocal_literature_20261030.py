"""Publish the two reference volumes after the score transactions finish."""
import argparse
import concurrent.futures
import copy
import hashlib
import shutil
import subprocess
import time
import uuid
from datetime import datetime,timezone
from pathlib import Path
from urllib.error import HTTPError,URLError
from urllib.request import Request,urlopen
from PIL import Image
from dotenv import load_dotenv
from prepare_piano_vocal_20261030 import OUT as BASE,ROOT,RENDER,SOURCE
from prepare_book_folder_20261030 import read,sha
from publish_local_full_scores import atomic_bytes,json_bytes,prepend_json
import score_storage
from tools.sync_object_storage import ManifestEntry,S3Target
from tools.validate_literature import validate
from tools.publish_local_musicals import denver_now

OUT=BASE/'literature'; BATCH='piano-vocal-20261030-literature'; ORIGIN='https://scores.maotong.me'

def prepare():
    OUT.mkdir(parents=True,exist_ok=True);inventory={r['n']:r for r in read(BASE/'source_inventory.json')}
    catalog=copy.deepcopy(read(BASE/'baseline/literature.json'));assert len(catalog['documents'])==23
    private=OUT/'validation_root'
    for doc in catalog['documents']:
        target=private/doc['cover'];target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/doc['cover'],target)
    docs=[]
    for meta in read(BASE/'metadata.json')['literature']:
        row=inventory[meta['n']];identifier=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:literature:sha256:'+row['sha256']))
        doc=copy.deepcopy(meta);doc.pop('n');doc.update(id=identifier,page_count=row['page_count'],file_size=row['file_size'],sha256=row['sha256'],storage_key=f'literature/{identifier[:2]}/{identifier}.pdf',cover=f'img/literature/{identifier}.jpg',added_at='2026-10-30',source='用户提供的PDF文件',isbn='')
        preview=BASE/'previews'/f'{row["n"]:02d}'/'page-0011.jpg'
        if not preview.exists():
            subprocess.run([shutil.which('pdftoppm'),'-f','11','-l','11','-singlefile','-scale-to','1100','-jpeg',row['source_path'],str(preview.with_suffix(''))],check=True,capture_output=True,timeout=120)
        target=private/doc['cover'];target.parent.mkdir(parents=True,exist_ok=True)
        with Image.open(preview) as image:
            image.convert('RGB').resize((int(image.width*min(420/image.width,600/image.height)),int(image.height*min(420/image.width,600/image.height)))).save(target,quality=84,optimize=True)
        docs.append(doc)
    catalog['documents']=docs+catalog['documents'];assert len(docs)==2 and not validate(catalog,private),validate(catalog,private)
    frozen=OUT/'draft_catalog.json'
    if frozen.exists():assert read(frozen)==catalog
    atomic_bytes(frozen,json_bytes(catalog))
    atomic_bytes(OUT/'authorization.json',json_bytes(dict(user_instruction='继续上传这些乐谱以及“钢琴谱”文件夹中的内容',source_root=str(SOURCE),standing_classification='8个宽方向＋细分标签',files=[dict(n=n,sha256=inventory[n]['sha256']) for n in (51,54)],rights_confirmed=False,rights_review_status='deferred_by_user')))
    return catalog,docs,inventory

def save(receipt):atomic_bytes(OUT/'publication.json',json_bytes(receipt))

def main():
    p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');p.add_argument('--storage-only',action='store_true');args=p.parse_args();catalog,docs,inventory=prepare()
    assert not (args.execute and args.storage_only)
    print(dict(documents=2,pages=sum(d['page_count'] for d in docs),execute=args.execute,storage_only=args.storage_only),flush=True)
    if not (args.execute or args.storage_only):return
    if read(ROOT/'literature.json')==catalog:
        assert sum(l.get('batch_id')==BATCH for l in read(ROOT/'logs.json'))==1
        print('Already cataloged; no writes made.');return
    assert read(ROOT/'literature.json')==read(BASE/'baseline/literature.json')
    if args.execute:
        expected={r['public_id'] for folder in sorted((BASE/'batches').iterdir()) for r in read(folder/'publication.json')['files']}
        assert len(expected)==205 and expected<={r['public_id'] for r in read(ROOT/'data.json')}
    entries=[]
    for doc,n in zip(docs,(51,54)):
        row=inventory[n];source=Path(row['source_path']).resolve();proof=read(RENDER/f'{n:02d}'/'rendered.json')
        assert source.is_relative_to(SOURCE.resolve()) and sha(source)==doc['sha256']
        assert proof['sha256']==doc['sha256'] and proof['pages']==doc['page_count']
        entries.append(ManifestEntry(doc['id'],row['relative_path'],doc['storage_key'],doc['file_size'],doc['sha256'],source))
    names=['literature.json','logs.json','data.json','storage-manifest.json','site-config.json'];snapshots={n:(ROOT/n).read_bytes() for n in names};db_sha=sha(ROOT/'submissions.db')
    load_dotenv(ROOT/'.env');target=S3Target(**vars(score_storage._configuration(force=True)))
    states=[target.inspect(e) for e in entries];assert not any(s.status=='different' for s in states),'Conflicting existing object'
    backup=ROOT/'backup/literature_publications'/f'{BATCH}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}';backup.mkdir(parents=True,exist_ok=False)
    for name in ('literature.json','logs.json'):(backup/name).write_bytes(snapshots[name])
    previous=read(OUT/'publication.json') if (OUT/'publication.json').exists() else {}
    reusable=set(previous.get('public_pdf_verified_ids',[])) if previous.get('files')==docs else set()
    receipt=dict(batch_id=BATCH,status='uploading',documents=2,pages=sum(d['page_count'] for d in docs),backup_directory=str(backup.relative_to(ROOT)),rights_confirmed=False,rights_review_status='deferred_by_user',public_pdf_verified_count=0,files=docs,website_status='awaiting_website_sync');save(receipt)
    def upload(pair):
        entry,state=pair
        if state.status!='verified':target.upload(entry)
        assert target.inspect(entry).status=='verified'
        if state.status=='verified' and entry.public_id in reusable:
            print('Reused previous public byte proof; unchanged R2 metadata: '+entry.public_id,flush=True);return entry.public_id
        for attempt in range(4):
            try:
                digest=hashlib.sha256();size=0
                with urlopen(Request(ORIGIN+'/'+entry.storage_key,headers={'User-Agent':'MaoTongMusic-LiteratureImport/1.0'}),timeout=60) as response:
                    assert response.status==200
                    for block in iter(lambda:response.read(1024*1024),b''):digest.update(block);size+=len(block)
                assert digest.hexdigest()==entry.sha256 and size==entry.file_size
                break
            except (URLError,TimeoutError,AssertionError) as error:
                if isinstance(error,HTTPError) and error.code not in (408,429,500,502,503,504):raise
                if attempt==3:raise
                time.sleep(2**attempt)
        print('Reference PDF uploaded and public bytes verified: '+entry.public_id,flush=True);return entry.public_id
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:verified=list(pool.map(upload,zip(entries,states)))
    receipt.update(status='public_pdf_verified_awaiting_catalog',public_pdf_verified_count=len(verified),public_pdf_verified_ids=verified);save(receipt)
    if args.storage_only:
        print('References verified in R2; local catalogs left untouched.',flush=True);return
    assert all((ROOT/n).read_bytes()==v for n,v in snapshots.items()) and sha(ROOT/'submissions.db')==db_sha
    for doc in docs:
        dest=ROOT/doc['cover'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(OUT/'validation_root'/doc['cover'],dest)
    assert not validate(catalog)
    log=dict(date=denver_now().strftime('%Y-%m-%d %H:%M'),type='add',batch_id=BATCH,count=2,msg='音乐文献新增巴赫旧全集第44卷手稿影印与第46卷出版报告、主题目录，共501页；分别按史料与参考文献收录，保留原始PDF，封面随网站目录同步发布。')
    new_lit=json_bytes(catalog);new_logs=prepend_json(snapshots['logs.json'],[log]);atomic_bytes(ROOT/'literature.json',new_lit)
    try:
        assert (ROOT/'logs.json').read_bytes()==snapshots['logs.json'];atomic_bytes(ROOT/'logs.json',new_logs)
    except Exception:
        if (ROOT/'literature.json').read_bytes()==new_lit:atomic_bytes(ROOT/'literature.json',snapshots['literature.json'])
        raise
    assert all((ROOT/n).read_bytes()==snapshots[n] for n in ('data.json','storage-manifest.json','site-config.json')) and sha(ROOT/'submissions.db')==db_sha
    receipt.update(status='catalog_written_awaiting_website_sync',public_pdf_verified_count=len(verified),public_pdf_verified_ids=verified,submissions_unchanged=True);save(receipt)
    print(dict(public_pdf_verified_count=2,document_count=len(catalog['documents'])),flush=True)

if __name__=='__main__':main()
