"""Publish reviewed art-song PDFs in bounded transactions, then deploy together."""
import argparse,copy,json,sys,time,uuid
from pathlib import Path
from urllib.error import HTTPError,URLError
import publish_local_full_scores as common
ROOT=common.ROOT
BASE=ROOT/'output/local_sheetmusic/2026-10-30/art_song_folder'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
original_verify=common.public_verify
def public_verify(entry):
    for attempt in range(4):
        try:return original_verify(entry)
        except (URLError,TimeoutError,AssertionError) as error:
            if isinstance(error,HTTPError) and error.code not in (408,429,500,502,503,504):raise
            if attempt==3:raise
            print('Retrying complete public byte verification: '+entry.public_id,flush=True)
            time.sleep(2**attempt)
common.public_verify=public_verify
def freeze(number):
    rows=[r for r in read(BASE/'source_inventory.json') if r['n']!=324];meta=read(BASE/'metadata.json')['entries']
    assert len(rows)==len(meta)==352 and sum(r['page_count'] for r in rows)==2519
    assert [r['n'] for r in rows]==[r['n'] for r in meta]
    selected=rows[(number-1)*10:number*10];assert selected
    common.BASE=BASE;common.STAGE=BASE/'batches'/f'{number:02d}';common.BATCH_ID=f'art-song-folder-20261030-batch{number:02d}'
    common.STAGE.mkdir(parents=True,exist_ok=True);metadata={r['n']:r for r in meta};drafts=[]
    for row in selected:
        proof=BASE/'render_checks'/f'{row["n"]:02d}.json'
        if not proof.exists():proof=ROOT/f'tmp/pdfs/art-song-folder-20261030/{row["n"]:02d}/rendered.json'
        render=read(proof);assert render['sha256']==row['sha256'] and render['pages']==row['page_count']
        detail=copy.deepcopy(metadata[row['n']]);detail.update(source_path=row['source_path'],source_relative_path=row['relative_path'],source_sha256=row['sha256'],source_file_size=row['file_size'],page_count=row['page_count'],rendered_pages=render['pages'],public_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:local-sheetmusic:sha256:'+row['sha256'])),inspection_scope='all_pages_rendered_headers_selected_contents_and_noted_anomalies_visually_reviewed')
        drafts.append(detail)
    frozen={'entries':drafts};path=common.STAGE/'draft_catalog.json'
    if path.exists():assert read(path)==frozen,'Frozen batch changed'
    common.atomic_bytes(path,common.json_bytes(frozen))
    authorization=dict(user_instruction='调整完就自己上传',current_user_instruction='继续上传该文件夹中的内容',source_root=read(BASE/'audit.json')['source_root'],batch_id=common.BATCH_ID,files=[dict(n=r['n'],sha256=r['sha256']) for r in selected],rights_review_status='deferred_by_user',rights_confirmed=False)
    common.atomic_bytes(common.STAGE/'publication_authorization.json',common.json_bytes(authorization))
    common.atomic_bytes(common.STAGE/'user_decision.json',common.json_bytes(dict(user_authorized_publication=True,public_publication_on_hold=False,user_instruction='继续上传该文件夹中的内容',rights_review_status='deferred_by_user',rights_confirmed=False)))
    common.LOG_MESSAGE=f'新增艺术歌曲文件夹乐谱第{number}批，共{len(drafts)}份、{sum(r["page_count"] for r in drafts)}页；按实际内容区分歌曲、套曲、歌剧选段及器乐改编，核对作曲家署名与作品原文语言，附译词不计为多语种。'
    return drafts
def main():
    p=argparse.ArgumentParser();p.add_argument('--batch',type=int,choices=range(1,37));p.add_argument('--all',action='store_true');p.add_argument('--start',type=int,default=1);p.add_argument('--execute',action='store_true');a=p.parse_args();assert bool(a.batch)!=bool(a.all)
    for number in (range(a.start,37) if a.all else [a.batch]):
        drafts=freeze(number)
        if a.execute:common.publish()
        else:
            plan=common.prepare();preview=dict(batch_id=common.BATCH_ID,count=len(drafts),page_count=sum(r['page_count'] for r in drafts),already_published=plan['already_published'],files=[p['item'] for p in plan['plans']]);common.atomic_bytes(common.STAGE/'publication_preview.json',common.json_bytes(preview));print(json.dumps({k:v for k,v in preview.items() if k!='files'},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
