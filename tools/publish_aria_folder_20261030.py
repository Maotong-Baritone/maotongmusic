"""Bounded publication of the reviewed aria-folder PDFs; originals stay unchanged."""
import argparse,copy,json,sys,uuid
from pathlib import Path
import publish_local_full_scores as common
ROOT=common.ROOT
BASE=ROOT/'output/local_sheetmusic/2026-10-30/aria_folder'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def freeze(number):
    rows=read(BASE/'source_inventory.json');meta=read(BASE/'metadata.json')['entries']
    assert len(rows)==len(meta)==55 and sum(r['page_count'] for r in rows)==431
    assert len({r['sha256'] for r in rows})==55 and [r['n'] for r in rows]==[r['n'] for r in meta]
    selected=rows[(number-1)*10:number*10];assert selected
    common.BASE=BASE;common.STAGE=BASE/'batches'/f'{number:02d}';common.BATCH_ID=f'aria-folder-20261030-batch{number:02d}'
    common.STAGE.mkdir(parents=True,exist_ok=True);metadata={r['n']:r for r in meta};drafts=[]
    for row in selected:
        proof=BASE/'render_checks'/f'{row["n"]:02d}.json'
        if not proof.exists():proof=ROOT/f'tmp/pdfs/aria-folder-20261030/{row["n"]:02d}/rendered.json'
        render=read(proof);assert render['sha256']==row['sha256'] and render['pages']==row['page_count']
        detail=copy.deepcopy(metadata[row['n']]);detail.update(source_path=row['source_path'],source_relative_path=row['relative_path'],source_sha256=row['sha256'],source_file_size=row['file_size'],page_count=row['page_count'],rendered_pages=render['pages'],public_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:local-sheetmusic:sha256:'+row['sha256'])),inspection_scope='all_pages_rendered_headers_endings_and_selected_contents_visually_reviewed')
        drafts.append(detail)
    frozen={'entries':drafts};path=common.STAGE/'draft_catalog.json'
    if path.exists():assert read(path)==frozen,'Frozen batch changed'
    common.atomic_bytes(path,common.json_bytes(frozen))
    authorization=dict(user_instruction='调整完就自己上传',current_user_instruction='继续上传该文件夹中的乐谱',source_root=read(BASE/'audit.json')['source_root'],batch_id=common.BATCH_ID,files=[dict(n=r['n'],sha256=r['sha256']) for r in selected],rights_review_status='deferred_by_user',rights_confirmed=False)
    common.atomic_bytes(common.STAGE/'publication_authorization.json',common.json_bytes(authorization))
    common.atomic_bytes(common.STAGE/'user_decision.json',common.json_bytes(dict(user_authorized_publication=True,public_publication_on_hold=False,user_instruction='继续上传该文件夹中的乐谱',rights_review_status='deferred_by_user',rights_confirmed=False)))
    common.LOG_MESSAGE=f'新增咏叹调文件夹乐谱第{number}批，共{len(drafts)}份、{sum(r["page_count"] for r in drafts)}页；含独唱、重唱及合唱，按实谱核对曲名、作曲家、歌剧出处、语言与编制，注明不同调性、谱版及节选范围。'
    return drafts

def main():
    p=argparse.ArgumentParser();p.add_argument('--batch',type=int,choices=range(1,7),required=True);p.add_argument('--execute',action='store_true');a=p.parse_args();drafts=freeze(a.batch)
    if a.execute:common.publish()
    else:
        plan=common.prepare();preview=dict(batch_id=common.BATCH_ID,count=len(drafts),page_count=sum(r['page_count'] for r in drafts),already_published=plan['already_published'],files=[p['item'] for p in plan['plans']]);common.atomic_bytes(common.STAGE/'publication_preview.json',common.json_bytes(preview));print(json.dumps({k:v for k,v in preview.items() if k!='files'},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
