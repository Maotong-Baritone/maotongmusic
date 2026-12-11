"""Publish only the audited Baroque batch, with public Wang Guya credit."""
from __future__ import annotations
import argparse
import copy
import math
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError

import publish_local_full_scores as common
from prepare_baroque_folder_20261104 import ROOT, OUT, SOURCE, RENDER, read, save, sha

INSTRUCTION='来源不用管了，核验完批量上传并同步到网站。'
BATCH_PREFIX='baroque-wang-guya-20261104'
original_verify=common.public_verify

def retired_hashes():
    hashes=set()
    def collect(value):
        if isinstance(value,dict):
            for key,item in value.items():
                if key in ('sha256','storage_sha256') and isinstance(item,str):hashes.add(item)
                elif isinstance(item,(dict,list)):collect(item)
        elif isinstance(value,list):
            for item in value:collect(item)
    for directory in ('instrumental_delisting','instrumental_delisting_trial'):
        collect(read(ROOT/'output'/directory/'2026-11-04'/'plan.json')['entries'])
    return hashes

def public_verify(entry):
    for attempt in range(4):
        try:return original_verify(entry)
        except (URLError,TimeoutError,AssertionError):
            if attempt==3:raise
            print('Retry public verification '+entry.public_id,flush=True)
            time.sleep(2**attempt)

def freeze(number):
    metadata=read(OUT/'metadata.json')['entries']
    selected=metadata[(number-1)*10:number*10];assert selected
    inventory={r['n']:r for r in read(OUT/'source_inventory.json')}
    reviewed=read(OUT/'visual_review.json')
    assert reviewed['reviewed_file_numbers']==[m['n'] for m in metadata]
    assert reviewed['all_contact_sheets_reviewed']
    common.BASE=OUT;common.BATCH_ID=f'{BATCH_PREFIX}-batch{number:02d}'
    common.STAGE=OUT/'batches'/f'{number:02d}';common.STAGE.mkdir(parents=True,exist_ok=True)
    drafts=[]
    for meta in selected:
        row=inventory[meta['n']];proof=read(RENDER/f'{row["n"]:02d}'/'rendered.json')
        assert proof['sha256']==row['sha256'] and proof['pages']==row['page_count']
        detail=copy.deepcopy(meta)
        detail.update(source_path=row['source_path'],source_relative_path=row['relative_path'],
                      source_sha256=row['sha256'],source_file_size=row['file_size'],page_count=row['page_count'],
                      rendered_pages=proof['pages'],public_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:local-sheetmusic:sha256:'+row['sha256'])),
                      inspection_scope='all_pages_parsed_rendered_and_contact_sheets_reviewed; titles_scoring_languages_boundaries_and_anomalies_checked')
        drafts.append(detail)
    frozen=dict(entries=drafts);path=common.STAGE/'draft_catalog.json'
    if path.exists():assert read(path)==frozen,'Frozen batch changed'
    common.atomic_bytes(path,common.json_bytes(frozen))
    authorization=dict(user_instruction=INSTRUCTION,title_instruction='在上传到网站中时如果能用中文译名的就带上中文，采用中英双语的标题，类似之前的一些已有乐谱',
                       source_root=str(SOURCE),batch_id=common.BATCH_ID,submitter_name='王顾亚',rights_review_status='deferred_by_user',rights_confirmed=False,
                       files=[dict(n=r['n'],sha256=r['source_sha256']) for r in drafts])
    common.atomic_bytes(common.STAGE/'publication_authorization.json',common.json_bytes(authorization))
    common.atomic_bytes(common.STAGE/'user_decision.json',common.json_bytes(dict(user_authorized_publication=True,public_publication_on_hold=False,user_instruction=INSTRUCTION,submitter_name='王顾亚',rights_review_status='deferred_by_user',rights_confirmed=False)))
    common.LOG_MESSAGE=f'王顾亚投稿：新增巴洛克声乐乐谱第{number}批，共{len(drafts)}份、{sum(r["page_count"] for r in drafts)}页；采用原文与中文双语标题，保留总谱、声乐缩编、合唱及版本差异，暂译单独标注。'
    return drafts

def prepare():
    drafts=read(common.STAGE/'draft_catalog.json')['entries']
    authorization=read(common.STAGE/'publication_authorization.json')
    assert authorization['user_instruction']==INSTRUCTION and authorization['batch_id']==common.BATCH_ID
    assert authorization['submitter_name']=='王顾亚' and 1<=len(drafts)<=10
    authorized={r['n']:r['sha256'] for r in authorization['files']}
    assert set(authorized)=={r['n'] for r in drafts}
    catalog=read(ROOT/'data.json');logs=read(ROOT/'logs.json');manifest=read(ROOT/'storage-manifest.json')
    by_id={r['public_id']:r for r in catalog};hashes={r['sha256'] for r in manifest['entries']};retired=retired_hashes()
    next_id=max(int(r['id']) for r in catalog)+len(drafts);plans=[]
    for index,source in enumerate(drafts):
        original=Path(source['source_path']).resolve()
        assert original.is_relative_to(SOURCE.resolve())
        assert sha(original)==authorized[source['n']]==source['source_sha256']
        assert source['source_sha256'] not in retired,'Intentionally delisted content must remain delisted'
        assert original.stat().st_size==source['source_file_size']
        with original.open('rb') as stream:assert stream.read(5)==b'%PDF-'
        assert source['rendered_pages']==source['page_count']
        assert source['category'] in common.ALLOWED_CATEGORIES and source['language'] in common.CANONICAL_LANGUAGES
        assert source['title'] and source['composer'] and source['voice_types']
        existing=by_id.get(source['public_id'])
        if existing:assert existing.get('import_batch_id')==common.BATCH_ID and existing.get('submitter_name')=='王顾亚'
        else:assert source['source_sha256'] not in hashes,'Already present PDF; refresh deduplication'
        filename=f'{source["category"]}/{source["public_id"]}.pdf'
        item=existing or dict(id=next_id-index,public_id=source['public_id'],**{key:source.get(key,'') for key in common.FIELDS},
                            voice_count=source.get('voice_count',''),description=common.description_for(source),filename=filename,
                            date=common.denver_now().date().isoformat(),has_lyrics=False,import_batch_id=common.BATCH_ID,
                            submitter_name='王顾亚',bilingual_title=source['bilingual_title'])
        target=(ROOT/'scores'/filename).resolve();assert target.is_relative_to((ROOT/'scores').resolve())
        if target.exists():assert existing and sha(target)==source['source_sha256']
        plans.append(dict(source=original,target=target,item=copy.deepcopy(item),sha256=source['source_sha256'],page_count=source['page_count'],exists=bool(existing)))
    present=sum(p['exists'] for p in plans)
    assert present in (0,len(plans)),'Partial batch requires recovery'
    assert len([r for r in logs if r.get('batch_id')==common.BATCH_ID])==(1 if present else 0)
    return dict(plans=plans,catalog=catalog,logs=logs,authorization=authorization,already_published=bool(present))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--execute',action='store_true');parser.add_argument('--batch',type=int);args=parser.parse_args()
    common.prepare=prepare;common.public_verify=public_verify
    metadata=read(OUT/'metadata.json')['entries'];numbers=[args.batch] if args.batch else range(1,math.ceil(len(metadata)/10)+1)
    for number in numbers:
        drafts=freeze(number);plan=prepare()
        preview=dict(batch_id=common.BATCH_ID,count=len(drafts),pages=sum(r['page_count'] for r in drafts),already_published=plan['already_published'],files=[p['item'] for p in plan['plans']])
        save(common.STAGE/'publication_preview.json',preview)
        print({k:v for k,v in preview.items() if k!='files'},flush=True)
        if args.execute:common.publish()

if __name__=='__main__':main()
