"""Publish exactly the three reviewed scorebooks in the current book folder."""
import argparse
import copy
import json
import uuid
from pathlib import Path
import publish_local_full_scores as publisher

ROOT=publisher.ROOT
BASE=ROOT/'output/local_sheetmusic/2026-10-30/book_folder'
STAGE=BASE/'scores'
BATCH='book-folder-20261030-scores'


def read(p):return json.loads(p.read_text(encoding='utf-8'))
def freeze():
    rows={r['n']:r for r in read(BASE/'source_inventory.json')}
    metadata=read(BASE/'metadata.json')['scores'];assert [m['n'] for m in metadata]==[2,3,14]
    assert len(read(BASE/'audit.json')['source_files'])==14 and not read(BASE/'unreadable_sources.json')
    STAGE.mkdir(exist_ok=True);drafts=[]
    for m in metadata:
        row=rows[m['n']];proof=BASE/'render_checks'/f'{row["n"]:02d}.json'
        if not proof.exists():proof=ROOT/f'tmp/pdfs/book-folder-20261030/{row["n"]:02d}/rendered.json'
        rendered=read(proof);assert rendered['pages']==row['page_count'] and rendered['sha256']==row['sha256']
        item=copy.deepcopy(m);item.update(source_path=row['source_path'],source_relative_path=row['relative_path'],source_sha256=row['sha256'],source_file_size=row['file_size'],page_count=row['page_count'],rendered_pages=rendered['pages'],public_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:local-sheetmusic:sha256:'+row['sha256'])),inspection_scope='all_pages_rendered_selected_titles_contents_imprints_boundaries_and_anomalies_visually_reviewed')
        for key in ['work','sub_category','tonality','voice_count']:item.setdefault(key,'')
        drafts.append(item)
    frozen=STAGE/'draft_catalog.json'
    if frozen.exists():assert read(frozen)==dict(entries=drafts)
    publisher.atomic_bytes(frozen,publisher.json_bytes(dict(entries=drafts)))
    publisher.atomic_bytes(STAGE/'publication_authorization.json',publisher.json_bytes(dict(user_instruction='调整完就自己上传',current_user_instruction='继续上传该文件夹中的内容',source_root=read(BASE/'audit.json')['source_root'],batch_id=BATCH,files=[dict(n=d['n'],sha256=d['source_sha256']) for d in drafts],rights_confirmed=False,rights_review_status='deferred_by_user')))
    publisher.atomic_bytes(STAGE/'user_decision.json',publisher.json_bytes(dict(user_authorized_publication=True,public_publication_on_hold=False,rights_confirmed=False,rights_review_status='deferred_by_user')))
    publisher.BASE=BASE;publisher.STAGE=STAGE;publisher.BATCH_ID=BATCH
    publisher.LOG_MESSAGE='新增乐谱3份，共723页：Solfège des solfèges第6A、6B卷与第7A、7B、8A、8B卷视唱合订分谱，以及《声乐曲集：男中、低音（上册）》；视唱册未含钢琴伴奏，卷首PDF位置和实际编制已注明。'
    return drafts


def main():
    p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');a=p.parse_args();drafts=freeze()
    if a.execute:publisher.publish()
    else:
        plan=publisher.prepare();preview=dict(batch_id=BATCH,count=len(drafts),pages=sum(d['page_count'] for d in drafts),already_published=plan['already_published'],files=[p['item'] for p in plan['plans']]);publisher.atomic_bytes(STAGE/'publication_preview.json',publisher.json_bytes(preview));print(json.dumps({k:v for k,v in preview.items() if k!='files'},ensure_ascii=False))


if __name__=='__main__':main()
