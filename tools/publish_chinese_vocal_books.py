"""Publish only the reviewed, readable Chinese vocal scorebooks."""
import argparse
import copy
import html
import json
import uuid
from pathlib import Path

import publish_local_full_scores as publisher

ROOT=publisher.ROOT
BASE=ROOT/'output/local_sheetmusic/2026-10-29/chinese_vocal_books'
BATCHES=[[15,14,1,2,3,4,5,6,7],[8,10,9,13,11]]


def read(path):return json.loads(path.read_text(encoding='utf-8'))


def freeze(number):
    metadata={r['n']:r for r in read(BASE/'metadata.json')['entries']}
    inventory={r['n']:r for r in read(BASE/'source_inventory.json')}
    assert set(metadata)==set(inventory)=={n for batch in BATCHES for n in batch}
    assert len(read(BASE/'audit.json')['source_files'])==15
    assert [r['n'] for r in read(BASE/'unreadable_sources.json')]==[12]
    drafts=[]
    for n in BATCHES[number-1]:
        row=inventory[n];detail=copy.deepcopy(metadata[n])
        proof=BASE/'render_checks'/f'{n:02d}.json'
        if not proof.exists():proof=ROOT/f'tmp/pdfs/chinese-vocal-books/{n:02d}/rendered.json'
        rendered=read(proof)
        assert rendered['pages']==row['page_count'] and rendered['sha256']==row['sha256']
        detail.update(source_path=row['source_path'],source_relative_path=row['relative_path'],
            source_sha256=row['sha256'],source_file_size=row['file_size'],page_count=row['page_count'],
            rendered_pages=rendered['pages'],public_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:local-sheetmusic:sha256:'+row['sha256'])),
            inspection_scope='all_pages_rendered_selected_covers_title_contents_imprints_boundaries_and_anomalies_visually_reviewed')
        for key in ('work','sub_category','tonality','voice_count'):detail.setdefault(key,'')
        drafts.append(detail)
    publisher.BASE=BASE;publisher.STAGE=BASE/'batches'/f'{number:02d}';publisher.STAGE.mkdir(parents=True,exist_ok=True)
    publisher.BATCH_ID=f'chinese-vocal-books-20261029-batch{number:02d}'
    scope='中国声乐经典教材7册，以及黄自、陆在易作品集各1册' if number==1 else '声乐曲选集中国作品第一至第五卷'
    publisher.LOG_MESSAGE=f'新增中国声乐谱集{len(drafts)}份、共{sum(r["page_count"] for r in drafts)}页（第{number}/2批）：{scope}。已区分声部、卷次、版本与歌词语言；第六卷源文件损坏，暂未收录。'
    authorization=dict(user_instruction='调整完就自己上传',current_user_instruction='继续上传该文件夹中的乐谱',
        source_root=read(BASE/'audit.json')['source_root'],batch_id=publisher.BATCH_ID,
        rights_confirmed=False,rights_review_status='deferred_by_user',files=[dict(n=r['n'],sha256=r['source_sha256']) for r in drafts])
    frozen=publisher.STAGE/'draft_catalog.json'
    if frozen.exists():assert read(frozen)==dict(entries=drafts),'Frozen batch changed'
    publisher.atomic_bytes(frozen,publisher.json_bytes(dict(entries=drafts)))
    publisher.atomic_bytes(publisher.STAGE/'publication_authorization.json',publisher.json_bytes(authorization))
    publisher.atomic_bytes(publisher.STAGE/'user_decision.json',publisher.json_bytes(dict(user_authorized_publication=True,public_publication_on_hold=False,rights_confirmed=False,rights_review_status='deferred_by_user')))
    return drafts


def report():
    inventory={r['n']:r for r in read(BASE/'source_inventory.json')};rows=[]
    for item in read(BASE/'metadata.json')['entries']:
        r=inventory[item['n']]
        cells=[item['n'],item['title'],item['composer'],item['voice_types'],item['language'],r['page_count'],item['edition'],item['notes']]
        rows.append('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in cells)+'</tr>')
    page='<!doctype html><meta charset="utf-8"><title>中国声乐谱集整理</title><style>body{font:15px/1.6 sans-serif;padding:24px}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:8px;vertical-align:top}td:nth-child(2){min-width:240px}td:last-child{min-width:330px}</style><h1>中国声乐谱集整理</h1><p>源目录15份PDF，未发现哈希重复；14份可读乐谱共2957页。第六卷缺少PDF尾部结构，且末尾45150783字节为空数据，暂不发布。原PDF保持不变。</p><p>完成全页渲染，并目视核验封面、题名、目录、出版资料、首尾及疑点页，不等于逐字校对全书。</p><table><tr>'+''.join('<th>'+v+'</th>' for v in ['编号','标题','作曲家','编制','语言','PDF页数','版本','范围说明'])+'</tr>'+''.join(rows)+'</table><h2>待补件</h2><p>声乐曲选集 中国作品 六.pdf；详情见<a href="damaged-source-12.json">损坏检查记录</a>。</p>'
    (BASE/'review.html').write_text(page,encoding='utf-8')


def main():
    p=argparse.ArgumentParser();p.add_argument('--batch',type=int,choices=(1,2),required=True);p.add_argument('--execute',action='store_true');args=p.parse_args()
    if args.execute and args.batch==2:
        prior=read(BASE/'batches/01/publication.json')
        assert prior['website_status']=='verified_live' and prior.get('browser_verification')
    report();drafts=freeze(args.batch)
    if args.execute:publisher.publish()
    else:
        plan=publisher.prepare();preview=dict(batch_id=publisher.BATCH_ID,count=len(drafts),pages=sum(r['page_count'] for r in drafts),already_published=plan['already_published'],files=[p['item'] for p in plan['plans']])
        publisher.atomic_bytes(publisher.STAGE/'publication_preview.json',publisher.json_bytes(preview))
        print(json.dumps({k:v for k,v in preview.items() if k!='files'},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
