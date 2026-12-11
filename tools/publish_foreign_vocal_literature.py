"""Append only the two reviewed lyric-reference books from the vocal folder."""
import argparse
import concurrent.futures
import copy
import hashlib
import json
import shutil
import subprocess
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

BASE=ROOT/'output/local_sheetmusic/2026-10-29/foreign_vocal_books'
OUT=BASE/'literature'
ORIGIN='https://scores.maotong.me'
BATCH='foreign-vocal-literature-20261029'
PERSON_IDS={'李维渤':'li-weibo','赵庆闰':'zhao-qingrun'}
RELATED={24:[('johann-sebastian-bach','Johann Sebastian Bach/巴赫'),('ludwig-van-beethoven','Ludwig van Beethoven/贝多芬'),
 ('johannes-brahms','Johannes Brahms/勃拉姆斯'),('gustav-mahler','Gustav Mahler/马勒'),('felix-mendelssohn','Felix Mendelssohn/门德尔松'),
 ('wolfgang-amadeus-mozart','Wolfgang Amadeus Mozart/莫扎特'),('franz-schubert','Franz Schubert/舒伯特'),('robert-schumann','Robert Schumann/舒曼'),
 ('richard-strauss','Richard Strauss/理查·施特劳斯'),('hugo-wolf','Hugo Wolf/沃尔夫')],
 46:[('hector-berlioz','Hector Berlioz/柏辽兹'),('claude-debussy','Claude Debussy/德彪西'),('gabriel-faure','Gabriel Fauré/福雷'),
 ('henri-duparc','Henri Duparc/杜帕克'),('charles-gounod','Charles Gounod/古诺'),('reynaldo-hahn','Reynaldo Hahn/哈恩'),
 ('franz-liszt','Franz Liszt/李斯特'),('jules-massenet','Jules Massenet/马斯奈'),('francis-poulenc','Francis Poulenc/普朗克'),('maurice-ravel','Maurice Ravel/拉威尔')]}


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def save(receipt):atomic_bytes(OUT/'publication.json',json_bytes(receipt))


def prepare():
    OUT.mkdir(parents=True,exist_ok=True)
    inventory={r['n']:r for r in read(BASE/'source_inventory.json')}
    metadata=read(BASE/'metadata.json')['literature'];assert [r['n'] for r in metadata]==[24,46]
    baseline=OUT/'baseline_literature.json'
    if not baseline.exists():
        old=read(ROOT/'literature.json');assert len(old['documents'])==3
        atomic_bytes(baseline,json_bytes(old))
    catalog=read(baseline);original=copy.deepcopy(catalog['documents']);docs=[]
    # Use the same canonical directory as the score page, including its aliases.
    from tests.test_composer_navigation import PRELUDE
    script=PRELUDE+'\ncatalog.push(...JSON.parse(fs.readFileSync('+json.dumps(str(BASE/'metadata.json'))+',\"utf8\")).entries);evaluate(\"initComposerDirectory(musicData)\");console.log(evaluate(\"JSON.stringify([...composerDirectory.keys()])\"));'
    result=subprocess.run(['node','-e',script],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
    names=set(json.loads(result.stdout))
    private=OUT/'validation_root'
    for doc in original:
        target=private/doc['cover'];target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/doc['cover'],target)
    for m in metadata:
        row=inventory[m['n']];id=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:literature:sha256:'+row['sha256']))
        authors=[dict(id=PERSON_IDS[name],name=name,role='编译') for name in m['authors']]
        doc=dict(title=m['title'],original_title='',work_id='german-art-song-word-for-word' if m['n']==24 else 'french-art-song-word-for-word',
                 authors=authors,translators=[dict(p,role='歌词逐词译释') for p in authors],is_translation=False,
                 publisher=m['publisher'],year=m['year'],edition=m['edition'],isbn=m['isbn'],
                 subjects=['language','performance','reference'],tags=['艺术歌曲','歌词翻译','逐词译词','声乐教学','德语' if m['n']==24 else '法语'],
                 purpose='歌词译释参考书',languages=m['languages'],text_status='扫描版（无可检索正文文本）',
                 related_composers=[dict(id=k,name=v,has_scores=k in names) for k,v in RELATED[m['n']]],
                 summary='以外文原词、逐词词义和中文整句译文对照，帮助理解艺术歌曲的歌词。',
                 notes=m['notes']+'本书为中文编译的歌词参考集，并非某一本外文专著的全书译本。',contents=m['contents'],
                 id=id,document_type='book',page_count=row['page_count'],file_size=row['file_size'],sha256=row['sha256'],
                 storage_key=f'literature/{id[:2]}/{id}.pdf',cover=f'img/literature/{id}.jpg',
                 added_at='2026-10-29',source='用户提供的PDF文件')
        if m.get('source_url'):doc['bibliography_sources']=[dict(title='中央音乐学院出版社书目',url=m['source_url'])]
        target=private/doc['cover'];target.parent.mkdir(parents=True,exist_ok=True)
        im=Image.open(BASE/f'previews/{m["n"]:02d}/page-0001.jpg').convert('RGB');im.thumbnail((420,600));im.save(target,quality=84,optimize=True)
        docs.append(doc)
    catalog['documents']=docs+original
    errors=validate(catalog,root=private);assert not errors,errors
    frozen=OUT/'draft_catalog.json'
    if frozen.exists():assert read(frozen)==catalog,'Frozen literature changed'
    atomic_bytes(frozen,json_bytes(catalog))
    atomic_bytes(OUT/'authorization.json',json_bytes(dict(user_instruction='太对了，继续上传乐谱，上传这些内容',
        standing_literature_classification='8个宽方向＋细分标签（推荐）',source_root=read(BASE/'audit.json')['source_root'],
        files=[dict(n=m['n'],sha256=inventory[m['n']]['sha256']) for m in metadata],rights_confirmed=False,rights_review_status='deferred_by_user')))
    return catalog,docs,inventory


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--execute',action='store_true');args=parser.parse_args()
    catalog,docs,inventory=prepare();existing=read(ROOT/'literature.json')['documents']
    old=read(OUT/'baseline_literature.json')['documents']
    if existing==catalog['documents']:
        assert sum(r.get('batch_id')==BATCH for r in read(ROOT/'logs.json'))==1
        print('Both references are already cataloged; no writes made.');return
    assert existing==old
    entries=[]
    source_root=Path(read(BASE/'audit.json')['source_root']).resolve()
    for doc,n in zip(docs,[24,46]):
        row=inventory[n];path=Path(row['source_path']).resolve();render=read(ROOT/f'tmp/pdfs/foreign-vocal-books/{n:02d}/rendered.json')
        assert path.is_relative_to(source_root) and file_sha256(path)==doc['sha256']
        assert render['pages']==doc['page_count'] and render['sha256']==doc['sha256']
        assert doc['sha256'] not in {r['sha256'] for r in read(ROOT/'storage-manifest.json')['entries']}
        entries.append(ManifestEntry(doc['id'],row['relative_path'],doc['storage_key'],doc['file_size'],doc['sha256'],path))
    print(json.dumps(dict(books=2,pages=501,execute=args.execute)),flush=True)
    if not args.execute:return
    assert len(read(ROOT/'data.json'))==5158,'Finish the score batches first'
    snapshots={name:(ROOT/name).read_bytes() for name in ['literature.json','logs.json','data.json','storage-manifest.json','site-config.json']}
    db_sha=file_sha256(ROOT/'submissions.db');assert not any(r.get('batch_id')==BATCH for r in read(ROOT/'logs.json'))
    load_dotenv(ROOT/'.env');target=S3Target(**vars(score_storage._configuration(force=True)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:states=list(pool.map(target.inspect,entries))
    assert not any(s.status=='different' for s in states),'Conflicting R2 object'
    backup=ROOT/'backup/literature_publications'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ');backup.mkdir(parents=True,exist_ok=False)
    for name in ['literature.json','logs.json']:(backup/name).write_bytes(snapshots[name])
    receipt=dict(batch_id=BATCH,status='uploading',books=2,pages=501,backup_directory=str(backup.relative_to(ROOT)),
                 rights_confirmed=False,rights_review_status='deferred_by_user',public_pdf_verified_count=0,website_status='not_deployed',files=docs)
    save(receipt)
    def upload(pair):
        entry,state=pair
        if state.status!='verified':target.upload(entry)
        assert target.inspect(entry).status=='verified'
        h=hashlib.sha256();size=0
        with urlopen(Request(ORIGIN+'/'+entry.storage_key,headers={'User-Agent':'MaoTongMusic-LyricReferencePublication/1.0'}),timeout=60) as response:
            assert response.status==200
            for chunk in iter(lambda:response.read(1024*1024),b''):h.update(chunk);size+=len(chunk)
        assert h.hexdigest()==entry.sha256 and size==entry.file_size
        print('Public reference PDF verified: '+entry.public_id,flush=True)
        return entry.public_id
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:verified=list(pool.map(upload,zip(entries,states)))
    receipt.update(public_pdf_verified_count=len(verified),status='public_pdfs_verified');save(receipt)
    assert all((ROOT/name).read_bytes()==value for name,value in snapshots.items()) and file_sha256(ROOT/'submissions.db')==db_sha
    for doc in docs:
        dest=ROOT/doc['cover'];dest.parent.mkdir(parents=True,exist_ok=True);source=OUT/'validation_root'/doc['cover']
        assert not dest.exists() or dest.read_bytes()==source.read_bytes()
        shutil.copyfile(source,dest)
    assert not validate(catalog)
    log=dict(date=denver_now().strftime('%Y-%m-%d %H:%M'),type='add',batch_id=BATCH,count=2,
             msg='音乐文献库新增《德国艺术歌曲字对字译词》《法国艺术歌曲字对字译词》2本、共501页，归入语言、歌词与译释等方向；编译者、歌词译者、相关作曲家及PDF目录分别著录。')
    new_lit=json_bytes(catalog);new_logs=prepend_json(snapshots['logs.json'],[log])
    atomic_bytes(ROOT/'literature.json',new_lit)
    try:
        assert (ROOT/'logs.json').read_bytes()==snapshots['logs.json']
        atomic_bytes(ROOT/'logs.json',new_logs)
    except Exception:
        if (ROOT/'literature.json').read_bytes()==new_lit:atomic_bytes(ROOT/'literature.json',snapshots['literature.json'])
        raise
    assert all((ROOT/name).read_bytes()==snapshots[name] for name in ['data.json','storage-manifest.json','site-config.json'])
    assert file_sha256(ROOT/'submissions.db')==db_sha
    receipt.update(status='catalog_written_awaiting_deployment',website_status='awaiting_deployment',score_catalog_unchanged=True,submissions_unchanged=True)
    save(receipt);print(json.dumps(dict(public_pdf_verified_count=2,literature_count=5,score_count=5158)),flush=True)


if __name__=='__main__':main()
