"""Publish a bounded, reviewed batch from the requested foreign vocal folder."""
import argparse
import copy
import html
import json
import uuid
from pathlib import Path

import publish_local_full_scores as publisher

ROOT=publisher.ROOT
BASE=ROOT/'output/local_sheetmusic/2026-10-29/foreign_vocal_books'
ORDER=[55]+[n for n in range(1,55) if n not in (14,24,29,45,46,53)]
assert len(ORDER)==49


def read(path):return json.loads(path.read_text(encoding='utf-8'))


def freeze(number):
    metadata={r['n']:r for r in read(BASE/'metadata.json')['entries']}
    inventory={r['n']:r for r in read(BASE/'source_inventory.json')}
    assert set(metadata)==set(ORDER) and len(inventory)==52
    assert len(read(BASE/'audit.json')['source_files'])==55
    selected=ORDER[(number-1)*10:number*10]
    assert selected
    drafts=[]
    for n in selected:
        row=inventory[n]; detail=copy.deepcopy(metadata[n])
        rendered=read(ROOT/f'tmp/pdfs/foreign-vocal-books/{n:02d}/rendered.json')
        assert rendered['pages']==row['page_count'] and rendered['sha256']==row['sha256']
        detail.update(source_path=row['source_path'],source_relative_path=row['relative_path'],
                      source_sha256=row['sha256'],source_file_size=row['file_size'],page_count=row['page_count'],
                      rendered_pages=rendered['pages'],public_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:local-sheetmusic:sha256:'+row['sha256'])),
                      inspection_scope='all_pages_rendered_selected_title_contents_boundaries_and_anomalies_visually_reviewed')
        for key in ('work','sub_category','tonality','voice_count'):detail.setdefault(key,'')
        drafts.append(detail)
    publisher.BASE=BASE
    publisher.STAGE=BASE/'batches'/f'{number:02d}'
    publisher.STAGE.mkdir(parents=True,exist_ok=True)
    publisher.BATCH_ID=f'foreign-vocal-books-20261029-batch{number:02d}'
    publisher.LOG_MESSAGE=f'新增外国声乐谱集{len(drafts)}份、共{sum(r["page_count"] for r in drafts)}页（第{number}/5批），含'+ '、'.join(r['title'] for r in drafts[:3])+'等；区分声部与选编版本，节选、缺页及PDF目录位置在详情注明。'
    authorization=dict(user_instruction='调整完就自己上传',current_user_instruction='太对了，继续上传乐谱，上传这些内容',
                       additional_user_instruction='我刚才又往里放了一个新的，美国男中音咏叹调的书，请你也加上',
                       source_root=read(BASE/'audit.json')['source_root'],batch_id=publisher.BATCH_ID,
                       rights_confirmed=False,rights_review_status='deferred_by_user',files=[dict(n=r['n'],sha256=r['source_sha256']) for r in drafts])
    frozen=publisher.STAGE/'draft_catalog.json'
    if frozen.exists():assert read(frozen)==dict(entries=drafts),'Frozen batch changed'
    publisher.atomic_bytes(frozen,publisher.json_bytes(dict(entries=drafts)))
    publisher.atomic_bytes(publisher.STAGE/'publication_authorization.json',publisher.json_bytes(authorization))
    publisher.atomic_bytes(publisher.STAGE/'user_decision.json',publisher.json_bytes(dict(user_authorized_publication=True,public_publication_on_hold=False,rights_confirmed=False,rights_review_status='deferred_by_user')))
    return drafts


def report():
    metadata=read(BASE/'metadata.json'); inv={r['n']:r for r in read(BASE/'source_inventory.json')}
    audit=read(BASE/'audit.json');rows=[]
    for item in metadata['entries']+metadata['literature']:
        row=inv[item['n']]; fields=[item['n'],'乐谱' if 'composer' in item else '文献',item['title'],item.get('composer','、'.join(item.get('authors',[]))),item.get('voice_types',''),item.get('language','、'.join(item.get('languages',[]))),row['page_count'],item['edition'],item['notes']]
        rows.append('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in fields)+'</tr>')
    skips=audit['skipped']+metadata['additional_skips']
    page='<!doctype html><meta charset="utf-8"><title>外国声乐文件审核</title><style>body{font:15px/1.6 sans-serif;padding:24px}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:8px;vertical-align:top}td:nth-child(3){min-width:230px}td:last-child{min-width:330px}</style><h1>外国声乐文件审核</h1><p>来源55份PDF，新增49份乐谱、2本文献；跳过3份完全重复／已收录及1份同版重复扫描。全页渲染，视觉检查封面、题名、目录、首尾与已注明疑点；不声称逐字读完全部页面。</p><table><tr>'+''.join('<th>'+v+'</th>' for v in ['编号','去向','标题','作曲家／编译者','声部','语言','PDF页数','版本','说明'])+'</tr>'+''.join(rows)+'</table><h2>跳过记录</h2><pre>'+html.escape(json.dumps(skips,ensure_ascii=False,indent=2))+'</pre>'
    (BASE/'review.html').write_text(page,encoding='utf-8')
    (BASE/'CONTINUATION.md').write_text('''# 本批断点

源目录：C:/Users/yumao/Desktop/Sheetmusic/书/外国声乐作品书籍。
用户授权继续上传并追加美国男中低音选集。55份PDF，3份哈希重复／已收录；
第53份与42份同版扫描，275页逐页匹配，另两页仅扫描元数据，选择较清晰42份。
49份乐谱9613页，按10/10/10/10/9发布；第55份美国选集在首批。
第24、46份为歌词译释参考书，2本501页，最后单独追加文献目录，不混入乐谱。
基线：5109乐谱、3本文献、143条动态；预期：5158乐谱、5本文献、149条动态。
原PDF不改字节，版权状态按用户要求延期审核，不据此宣称已有许可。
单份157MiB舒曼谱集UUID 2ba98d71-a3f3-56c0-9a9d-6c8c07254d99只入本地与R2，
不入Git；精确忽略路径与恢复方法见根目录README_大型乐谱备份.md。
各批先调用tools/publish_foreign_vocal_books.py作预览，再--execute上传，
部署并验证verified_live后才开始下一批。以batches/NN/publication.json为准。
不要重跑固定首批文献或旧总谱脚本；本批辅助脚本和本目录均为私有审核资料。
''',encoding='utf-8')


def main():
    p=argparse.ArgumentParser();p.add_argument('--batch',type=int,choices=range(1,6),required=True);p.add_argument('--execute',action='store_true');args=p.parse_args()
    report();drafts=freeze(args.batch)
    if args.execute:publisher.publish()
    else:
        plan=publisher.prepare();preview=dict(batch_id=publisher.BATCH_ID,count=len(drafts),pages=sum(r['page_count'] for r in drafts),already_published=plan['already_published'],files=[p['item'] for p in plan['plans']])
        publisher.atomic_bytes(publisher.STAGE/'publication_preview.json',publisher.json_bytes(preview))
        print(json.dumps({k:v for k,v in preview.items() if k!='files'},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
