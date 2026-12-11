"""Publish the curated request in small recoverable score transactions."""
import argparse
import copy
import math
import time
import uuid
from urllib.error import HTTPError, URLError
import publish_local_full_scores as common
from prepare_piano_vocal_20261030 import OUT as BASE, ROOT, RENDER
from prepare_book_folder_20261030 import read

original_verify=common.public_verify
def public_verify(entry):
    for attempt in range(4):
        try:return original_verify(entry)
        except (URLError,TimeoutError,AssertionError) as error:
            if isinstance(error,HTTPError) and error.code not in (408,429,500,502,503,504):raise
            if attempt==3:raise
            print('Retrying public PDF fingerprint: '+entry.public_id,flush=True)
            time.sleep(2**attempt)
common.public_verify=public_verify

def freeze(number):
    metadata=read(BASE/'metadata.json')['entries'];inventory={r['n']:r for r in read(BASE/'source_inventory.json')}
    assert len(metadata)==205 and 130 not in {r['n'] for r in metadata}
    selected=metadata[(number-1)*10:number*10];assert selected
    common.BASE=BASE;common.STAGE=BASE/'batches'/f'{number:02d}';common.BATCH_ID=f'piano-vocal-20261030-batch{number:02d}'
    common.STAGE.mkdir(parents=True,exist_ok=True);drafts=[]
    for meta in selected:
        row=inventory[meta['n']];proof=BASE/'render_checks'/f'{row["n"]:02d}.json'
        if not proof.exists():proof=RENDER/f'{row["n"]:02d}'/'rendered.json'
        render=read(proof);assert render['sha256']==row['sha256'] and render['pages']==row['page_count']
        detail=copy.deepcopy(meta)
        detail.update(source_path=row['source_path'],source_relative_path=row['relative_path'],source_sha256=row['sha256'],source_file_size=row['file_size'],page_count=row['page_count'],rendered_pages=render['pages'],public_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:local-sheetmusic:sha256:'+row['sha256'])),inspection_scope='all_pages_rendered_selected_headers_contents_and_anomalies_visually_reviewed')
        drafts.append(detail)
    frozen=dict(entries=drafts);path=common.STAGE/'draft_catalog.json'
    if path.exists():assert read(path)==frozen,'Frozen batch metadata changed'
    common.atomic_bytes(path,common.json_bytes(frozen))
    instruction='继续上传这些乐谱以及“钢琴谱”文件夹中的内容'
    authorization=dict(user_instruction='调整完就自己上传',current_user_instruction=instruction,source_root=read(BASE/'audit.json')['source_root'],batch_id=common.BATCH_ID,files=[dict(n=r['n'],sha256=inventory[r['n']]['sha256']) for r in selected],rights_review_status='deferred_by_user',rights_confirmed=False)
    common.atomic_bytes(common.STAGE/'publication_authorization.json',common.json_bytes(authorization))
    common.atomic_bytes(common.STAGE/'user_decision.json',common.json_bytes(dict(user_authorized_publication=True,public_publication_on_hold=False,user_instruction=instruction,rights_review_status='deferred_by_user',rights_confirmed=False)))
    common.LOG_MESSAGE=f'新增钢琴与声乐资料第{number}批，共{len(drafts)}份、{sum(r["page_count"] for r in drafts)}页；按实际谱面区分钢琴、键盘、管风琴、四手联弹、双钢琴、室内乐及声乐总谱，原文与译词分开著录，旧版归属与扫描异常已注明。'
    return drafts

def main():
    p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');p.add_argument('--start',type=int,default=1);p.add_argument('--batch',type=int);a=p.parse_args()
    numbers=[a.batch] if a.batch else range(a.start,math.ceil(205/10)+1)
    for number in numbers:
        drafts=freeze(number)
        if a.execute:common.publish()
        else:
            plan=common.prepare();preview=dict(batch_id=common.BATCH_ID,count=len(drafts),pages=sum(r['page_count'] for r in drafts),already_published=plan['already_published'])
            common.atomic_bytes(common.STAGE/'publication_preview.json',common.json_bytes(preview));print(preview,flush=True)

if __name__=='__main__':main()
