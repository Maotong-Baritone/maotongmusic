"""Write the local review and continuation report from actual publication receipts."""
from __future__ import annotations

import json
import uuid
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/local_sheetmusic/2026-10-29/full_scores'


def main():
    inventory = json.loads((OUT / 'source_inventory.json').read_text(encoding='utf-8'))
    metadata = json.loads((OUT / 'metadata.json').read_text(encoding='utf-8'))
    sources = {r['n']: r for r in inventory}
    research = json.loads((OUT / 'deployment_research.json').read_text(encoding='utf-8'))
    canonical_paths = {r['relative_path'] for r in inventory}
    duplicates = [{'kept': next(p for p in group if p in canonical_paths),
                   'skipped': next(p for p in group if p not in canonical_paths)}
                  for group in research['duplicate_groups']]
    receipts = []
    for p in sorted((OUT / 'batches').glob('*/publication.json')):
        receipts.append(json.loads(p.read_text(encoding='utf-8')))
    by_id = {r['public_id']: (receipt, r) for receipt in receipts for r in receipt['files']}
    entries = []
    for row in metadata['entries']:
        source = sources[row['n']]
        public_id = str(uuid.uuid5(uuid.NAMESPACE_URL, 'maotongmusic:local-sheetmusic:sha256:' + source['sha256']))
        receipt = by_id.get(public_id, (None, None))[0]
        status = '资料已整理，待上传'
        if receipt:
            status = '已上线' if receipt['website_status'] == 'verified_live' else '已上传，等待网页核验'
        entries.append(dict(row, source_relative_path=source['relative_path'], sha256=source['sha256'],
                            file_size=source['file_size'], page_count=source['page_count'], public_id=public_id,
                            publication_status=status, public_url='https://maotong.me/maotongmusic/?score=' + public_id,
                            pdf_url='https://scores.maotong.me/scores/' + public_id[:2] + '/' + public_id + '.pdf'))
    summary = {'source_files': 59, 'exact_duplicate_files_skipped': 2, 'non_score_books_excluded': 1,
               'eligible_scores': len(entries), 'eligible_pdf_pages': sum(r['page_count'] for r in entries),
               'uploaded_and_public_hash_verified': sum(r['public_pdf_verified_count'] for r in receipts),
               'website_published': sum(r.get('website_published_count', 0) for r in receipts if r['website_status'] == 'verified_live'),
               'completed_batches': sum(r['website_status'] == 'verified_live' for r in receipts),
               'total_batches': 6, 'rights_review_status': 'deferred_by_user'}
    result = {'summary': summary, 'entries': entries, 'duplicates': duplicates, 'excluded': metadata['excluded'],
              'batch_receipts': [str(p.relative_to(OUT)).replace('\\', '/') for p in sorted((OUT / 'batches').glob('*/publication.json'))]}
    (OUT / 'review_catalog.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    cards = ''
    for title, value in [('乐谱文件', summary['eligible_scores']), ('PDF页数', summary['eligible_pdf_pages']),
                         ('下载哈希已核对', summary['uploaded_and_public_hash_verified']), ('网页已上线', summary['website_published'])]:
        cards += f'<div class="stat"><strong>{value:,}</strong><span>{title}</span></div>'
    table = []
    for r in entries:
        contents = '；'.join(f'{x["title"]}：PDF{x["pdf_page"]}' for x in r.get('contents', []))
        href = f'<a href="{r["public_url"]}" target="_blank">网站详情</a> · <a href="{r["pdf_url"]}" target="_blank">PDF下载</a>' if r['public_id'] in by_id else ''
        table.append(f'<tr><td>{r["n"]:02d}</td><td><b>{escape(r["title"])}</b><p>{escape(r["source_relative_path"])}</p><div>{href}</div></td>'
                     f'<td>{escape(r["composer"])}<br>{escape(r["category"])}<br>{escape(r["voice_types"])}<br>{escape(r["language"] or "无歌词")}</td>'
                     f'<td>{r["page_count"]}页<br>{r["file_size"]/1024**2:.2f} MiB<br>{escape(r["publication_status"])}</td>'
                     f'<td>{escape(r["edition"])}<p>{escape(r["notes"])}</p><details><summary>PDF定位</summary>{escape(contents or "已保留原文件页序，尚未建立分曲索引。")}</details>'
                     f'<p><a href="previews/{r["n"]:02d}/overview.jpg" target="_blank">封面及首尾缩览</a> · <a href="evidence/{r["n"]:02d}.json" target="_blank">原谱核对记录</a></p></td></tr>')
    omissions = ''.join(f'<li>跳过完全重复副本：{escape(r["skipped"])}；保留：{escape(r["kept"])}</li>' for r in duplicates)
    omissions += ''.join(f'<li>排除非乐谱书：{escape(sources[r["n"]]["relative_path"])}；{escape(r["reason"])}</li>' for r in metadata['excluded'])
    html = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>总谱整理与上传记录</title>
<style>body{{margin:0;background:#f4f7fa;color:#173047;font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif}}main{{max-width:1600px;margin:auto;padding:36px 24px}}h1{{font-size:34px}}.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}}.stat{{background:white;border-radius:14px;padding:20px}}strong{{display:block;font-size:32px;color:#168d83}}span{{color:#607688}}.note{{margin:22px 0;padding:18px;background:#e5f3f0;border-radius:12px}}table{{width:100%;border-collapse:collapse;background:white}}th,td{{text-align:left;vertical-align:top;padding:14px;border-bottom:1px solid #dde6ee}}th{{background:#e4ecf3}}td:nth-child(2){{min-width:270px}}td:last-child{{min-width:370px}}p{{color:#5c6c79;margin:8px 0}}a{{color:#087b79}}.wrap{{overflow:auto}}details{{margin-top:8px}}@media(max-width:650px){{.stats{{grid-template-columns:repeat(2,1fr)}}}}</style>
<style>th:first-child,td:first-child{{min-width:2em;white-space:nowrap}}td:nth-child(3){{min-width:140px}}td:nth-child(4){{min-width:110px}}</style>
<main><p>猫瞳音乐 · 本地总谱文件夹</p><h1>总谱整理与上传记录</h1><div class="stats">{cards}</div>
<div class="note">原文件59份：跳过2份完全重复副本；排除1份误放的《丑角／乡村骑士》赏析与剧本书。合格乐谱56份、16,658页。原PDF字节保留；调性不确定时留空，出版、编制与文件范围按谱面记录。版权复核按用户要求留待后续，不据此宣称取得公开许可。</div>
<details><summary>查看跳过与排除记录（3份）</summary><ul>{omissions}</ul></details>
<p>“已上传”和“网页已上线”分别按上传回执与成功部署核验记录计算。每批完成后刷新此页可看到进度。</p>
<p><a href="https://maotong.me/maotongmusic/" target="_blank">打开正式曲库</a> · <a href="review_catalog.json">结构化整理清单</a></p>
<div class="wrap"><table><thead><tr><th>编号</th><th>标题及原文件</th><th>作曲家／分类／编制</th><th>大小与状态</th><th>版本、范围及定位</th></tr></thead><tbody>{''.join(table)}</tbody></table></div></main></html>'''
    (OUT / 'review.html').write_text(html, encoding='utf-8')
    continuation = '# 总谱上传断点\n\n用户已明确要求“调整完就自己上传”，继续本文件夹的合格乐谱无需逐批再次询问。原始目录：C:/Users/yumao/Desktop/Sheetmusic/总谱。\n\n'
    continuation += json.dumps(summary, ensure_ascii=False, indent=2) + '\n\n'
    continuation += '57份唯一文件已全部渲染16,810页，56份乐谱已人工检查封面、首尾及相关异常页；其中152页的第53号文件实际为赏析与剧本书，排除。仅查看过选定谱页与相关缩览，未宣称逐音校对。\n\n'
    continuation += '资料主清单metadata.json；source_inventory.json和evidence保存源文件指纹、页数、原书签及抽样文本；previews保存缩览。每批冻结稿在batches/NN/draft_catalog.json，实际发布状态必须以publication.json为准。\n\n'
    continuation += '六批分别10、10、10、10、10、6份。发布脚本tools/publish_local_full_scores.py --batch N，默认只预演，--execute上传R2并校验公开下载SHA后写目录。tools/deploy_local_full_scores.py --batch N验证目录、构建dist、精确提交本批文件并等待正式网站核验。上一批verified_live之后再写下一批。不要重复上传已完整发布的批次。\n\n'
    if summary['completed_batches'] == 6:
        continuation += '六批全部完成正式网站核验，本文件夹合格乐谱已处理完毕；不要再次运行上传。完成依据见verification.json、pipeline_status.json及六份批次回执。后续只在用户有新要求时继续。\n\n'
    else:
        continuation += '自动顺序执行器tools/run_full_score_batches.py正在处理第2–6批；读pipeline_status.json并确认进程是否仍在运行，避免同时启动第二个写库过程。若失败，先核对当前批次回执与Git，再针对当前阶段恢复，不能盲目重跑全量。\n\n'
    continuation += 'GitHub Pages已改为只部署dist；PDF仍在R2。所有原始文件保持原样。不得公开审核输出、数据库、凭据或无关开发文件。版权复核沿用用户延后决定；未知信息保留备注。\n'
    (OUT / 'CONTINUATION.md').write_text(continuation, encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
