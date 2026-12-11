"""Build the local, read-only sample review. Never changes the public catalog."""
from __future__ import annotations

import hashlib
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/local_sheetmusic/2026-10-29"


def main():
    inventory = json.loads((OUT / "inventory.json").read_text(encoding="utf-8"))
    review = json.loads((OUT / "sample_review.json").read_text(encoding="utf-8"))
    evidence = json.loads((OUT / "sample_evidence.json").read_text(encoding="utf-8"))
    by_id = {item["sample_id"]: item for item in evidence}
    summary = inventory["summary"]
    assert len(inventory["files"]) == summary["scope_files"] == 801
    assert len(review["entries"]) == 7 and len(evidence) == 8
    assert sum(item["rendered_pages"] for item in evidence) == 27
    assert review["approval"] is False
    assert all(not set(Path(item["relative_path"]).parts) & {"书", "剧本"} for item in inventory["files"])
    for sample in evidence:
        asset = OUT / sample["local_pdf"]
        assert hashlib.sha256(asset.read_bytes()).hexdigest() == sample["sha256"]
    cards = []
    for entry in review["entries"]:
        source = by_id[entry["sample_id"]]
        related = [source] + [by_id[sid] for sid in entry.get("related_sample_ids", [])]
        source_names = "".join(f'<li>{escape(s["relative_path"])}</li>' for s in related)
        facts = {
            "作曲家": entry["composer"], "所属作品": entry["work"] or "—",
            "一级分类": entry["category"], "子分类": entry["sub_category"] or "—",
            "调性": entry["tonality"] or "待核实，暂空",
            "编制": entry["voice_types"],
            "歌词语言": entry["language"] or "—",
            "文件范围": f'PDF {source["page_count"]}页',
        }
        facts_html = "".join(f"<div><dt>{escape(k)}</dt><dd>{escape(v)}</dd></div>" for k, v in facts.items())
        sources_html = " · ".join(f'<a href="{escape(ref["url"], quote=True)}" target="_blank" rel="noreferrer">{escape(ref["label"])}</a>' for ref in entry["references"])
        issues_html = "".join(f"<li>{escape(issue)}</li>" for issue in entry["issues"])
        cards.append(f'''<article class="card" id="sample-{entry['sample_id']}">
<div class="cardbody"><div class="eyebrow">样例 {entry['sample_id']} · {escape(entry['decision'])}</div>
<h2>{escape(entry['title'])}</h2><dl>{facts_html}</dl>
<div class="description"><b>拟用简介</b><p>{escape(entry['description'])}</p></div>
<details><summary>原文件、版本与核对依据</summary><ul>{source_names}</ul><p>{escape(entry['version'])}</p><p>{escape(entry['evidence'])}</p><p class="sources">{sources_html}</p></details>
<div class="issues"><b>集中待核实项</b><ul>{issues_html}</ul></div>
<div class="links"><a href="{source['local_pdf']}" target="_blank">查看原 PDF</a><a href="{source['contact_sheet']}" target="_blank">全部页面缩览</a></div></div>
<a class="preview" href="{source['local_pdf']}" target="_blank"><img src="previews/{entry['sample_id']}/page-1.png" alt="样例{entry['sample_id']}的首张谱面" loading="lazy"><span>首张谱面 · 点击查看 PDF</span></a></article>''')
    duplicate_rows = []
    seen = set()
    for row in inventory["files"]:
        if row["identical_local_files"] and row["sha256"] not in seen:
            seen.add(row["sha256"])
            paths = [row["relative_path"]] + row["identical_local_files"]
            duplicate_rows.append("<tr><td>" + "<br>".join(escape(p) for p in paths) + "</td><td>文件内容完全一致；拟保留一条收录记录，原文件均保留。</td></tr>")
    folder_stats = " · ".join(f"{escape(folder)} {count}份" for folder, count in summary["folders"].items())
    payload = [{"path": r["relative_path"], "folder": r["folder"], "pages": r["page_count"],
                "size": round(r["file_size"] / 1024 / 1024, 2), "status": r["disposition"],
                "existing": bool(r["existing_catalog_matches"]), "duplicate": bool(r["identical_local_files"]),
                "matches": "；".join(m["title"] for m in r["existing_catalog_matches"])} for r in inventory["files"]]
    payload_json = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    html = '''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>本地乐谱预审 · 2026-10-29</title>
<style>
:root{color-scheme:light;--ink:#25313b;--muted:#69747b;--paper:#f5f4ef;--line:#dddeda;--accent:#755047}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.7 "Segoe UI","Microsoft YaHei",sans-serif}main{max-width:1160px;margin:auto;padding:42px 28px 80px}h1{font-size:34px;line-height:1.3;margin:10px 0 16px}h2{font-size:23px;line-height:1.4;margin:10px 0 22px}h3{font-size:22px;margin:38px 0 16px}.eyebrow{font-size:12px;color:var(--accent);letter-spacing:.08em;font-weight:650}.intro{max-width:920px;color:var(--muted)}.status{display:inline-block;padding:4px 12px;border:1px solid #bfa293;border-radius:18px;color:#755047;font-size:12px;background:#fbf1e8}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:26px 0 18px}.stat{background:white;border:1px solid var(--line);padding:18px 20px;border-radius:12px}.stat strong{font-size:29px;display:block;line-height:1.3}.stat span{font-size:13px;color:var(--muted)}.scope{font-size:13px;color:var(--muted)}a{color:#775044;text-underline-offset:3px}.actions{display:flex;gap:18px;flex-wrap:wrap;margin:22px 0 30px}.note{border-left:3px solid #b2bbaa;background:#eef0e9;padding:14px 18px;font-size:14px;margin:22px 0}.card{display:grid;grid-template-columns:minmax(0,1fr) 270px;gap:30px;background:white;border:1px solid var(--line);border-radius:14px;padding:28px;margin:24px 0;overflow:hidden}.cardbody{min-width:0}.card dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px 22px;margin:0 0 22px}.card dl div{border-bottom:1px solid #eceeea;padding-bottom:8px}dt{font-size:12px;color:var(--muted)}dd{margin:0;font-size:14px}p{margin:6px 0 12px}.description{font-size:14px}.preview img{width:100%;height:auto;border:1px solid #e7e7e3}.preview span{display:block;font-size:12px;text-align:center;color:var(--muted);margin-top:7px}.preview{text-decoration:none;align-self:start}details{font-size:13px;color:var(--muted);margin:16px 0}summary{cursor:pointer;color:var(--ink)}details ul{padding-left:20px;overflow-wrap:anywhere}.issues{font-size:13px;background:#faf3e8;padding:12px 16px;border-radius:8px}.issues ul{padding-left:18px;margin:5px 0}.links{display:flex;gap:20px;font-size:13px;margin-top:17px}.tablewrap{overflow:auto;border:1px solid var(--line);border-radius:10px;background:white}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;padding:12px 16px;border-bottom:1px solid #e5e7e2;vertical-align:top}th{background:#eeefe9;color:#5a635f;font-weight:600}td:first-child{overflow-wrap:anywhere}td small{color:var(--muted)}.filters{display:flex;gap:12px;flex-wrap:wrap;margin:15px 0}input,select{font:inherit;font-size:14px;padding:10px 12px;border:1px solid #cdd2cc;border-radius:7px;background:white;color:var(--ink)}input{flex:1;min-width:240px}select{min-width:180px}.count{color:var(--muted);font-size:13px;margin:10px 0}.catalog-list{max-height:510px;overflow:auto}footer{color:var(--muted);font-size:12px;margin-top:32px}
@media(max-width:800px){main{padding:25px 16px}.stats{grid-template-columns:repeat(2,1fr)}h1{font-size:28px}.card{grid-template-columns:1fr;padding:20px}.preview{max-width:300px}.card dl{gap:10px}.stat{padding:14px}.stat strong{font-size:25px}}
</style></head><body><main>
<div class="eyebrow">猫瞳音乐 · 本地批量导入</div><h1>先看这几份怎样整理</h1><span class="status">只读预审 · 尚未上传或上线</span>
<p class="intro">书和剧本暂不处理。本页展示8份原文件整理出的7条候选记录，先确认命名、分类和资料详略。样例已检查谱面；全量清单目前只完成文件级清点与查重。</p>
<div class="stats"><div class="stat"><strong>801</strong><span>本次范围内 PDF</span></div><div class="stat"><strong>8</strong><span>文件夹内完全重复组</span></div><div class="stat"><strong>27</strong><span>与本地现有曲库完全相同</span></div><div class="stat"><strong>766</strong><span>去重后未匹配曲库的文件内容</span></div></div>
<p class="scope">__FOLDERS__</p>
<p class="scope">范围合计6.04 GB；94份书籍及剧本排除。801份PDF均可解析页数；这不代表已经检查全部谱面或版本。</p>
<div class="actions"><a href="inventory.csv">下载完整清单 CSV</a><a href="sample_review.json">查看样例资料 JSON</a><a href="#all-files">搜索801份文件</a><a href="#duplicates">查看8组重复</a></div>
<div class="note">拟采用：原文标题与可靠作品号；调性单列；中文简短编制；一级分类与子分类各司其职；同曲不同调性保留；完全相同的PDF只拟收录一次。来源、版本或公开分享条件不明的集中列待核实项。原文件均保持不变。</div>
__CARDS__
<h3 id="duplicates">文件夹内的8组完全重复</h3><p class="scope">这里按SHA256判定文件字节完全相同；同曲不同版、不同调性仍需另作内容比较。</p><div class="tablewrap"><table><thead><tr><th>原文件</th><th>拟处理</th></tr></thead><tbody>__DUPLICATES__</tbody></table></div>
<h3 id="all-files">完整文件清单</h3><div class="filters"><input id="search" type="search" placeholder="搜索文件名、路径或现有条目" aria-label="搜索文件"><select id="filter" aria-label="筛选状态"><option value="all">全部文件</option><option value="existing">与现有曲库完全相同</option><option value="duplicate">文件夹内完全重复</option><option value="new">未匹配现有曲库</option></select></div><p class="count" id="count"></p><div class="tablewrap catalog-list"><table><thead><tr><th>相对路径</th><th>页数</th><th>MB</th><th>文件级初筛结果</th></tr></thead><tbody id="files"></tbody></table></div>
<footer>__INSPECTION__<br>查重基线：本地正式目录5,027条及storage-manifest.json。未在本轮重新核验线上对象；发布前需刷新基线并再查重。所有候选均未获发布批准，本轮未修改正式目录、数据库、首页动态或线上存储。</footer>
<script id="inventory-data" type="application/json">__PAYLOAD__</script>
<script>
const rows=JSON.parse(document.getElementById('inventory-data').textContent);
const search=document.getElementById('search'),filter=document.getElementById('filter'),body=document.getElementById('files');
function refresh(){const query=search.value.trim().toLocaleLowerCase();const mode=filter.value;const found=rows.filter(row=>(!query||(row.path+' '+row.matches).toLocaleLowerCase().includes(query))&&(mode==='all'||mode==='existing'&&row.existing||mode==='duplicate'&&row.duplicate||mode==='new'&&!row.existing));body.replaceChildren();for(const row of found){const tr=document.createElement('tr');for(const val of [row.path,row.pages??'待核',row.size,row.status+(row.matches?'：'+row.matches:'')]){const td=document.createElement('td');td.textContent=String(val);tr.appendChild(td)}body.appendChild(tr)}document.getElementById('count').textContent=`显示 ${found.length} / ${rows.length} 份文件；非样例文件的曲名、作曲家等资料尚未核对。`}
search.addEventListener('input',refresh);filter.addEventListener('change',refresh);refresh();
</script></main></body></html>'''
    html = html.replace("__FOLDERS__", folder_stats).replace("__CARDS__", "\n".join(cards)).replace("__DUPLICATES__", "\n".join(duplicate_rows)).replace("__INSPECTION__", escape(review["inspection"])).replace("__PAYLOAD__", payload_json)
    (OUT / "review.html").write_text(html, encoding="utf-8")
    md = ["# 本地乐谱批量导入：首批整理样例", "", "日期：2026-10-29。状态：只读预审，尚未上传或上线。", "", "已确认范围：处理乐谱，书和剧本暂不动；样例确认后再分批上传。", "",
          "范围801份PDF，6,039,627,557字节；排除书和剧本94份。文件夹内8组完全重复，共8份冗余；27份与本地现有曲库完全相同。去重后共有793种文件内容，其中766种未匹配现有曲库。", "",
          "801份均可解析页数；只完成文件级清点，不代表已审核全部谱面、作品或公开分享条件。", "", review["inspection"], "",
          "|拟用标题|作曲家|分类|调性|编制|语言|PDF页数|", "|---|---|---|---|---|---|---|"]
    for entry in review["entries"]:
        source = by_id[entry["sample_id"]]
        md.append("|" + "|".join([entry["title"], entry["composer"], entry["category"] + (" / " + entry["sub_category"] if entry["sub_category"] else ""), entry["tonality"] or "暂空", entry["voice_types"], entry["language"] or "—", str(source["page_count"])]) + "|")
    md += ["", "## 样例详情与待核实项", ""]
    for entry in review["entries"]:
        md += [f"### {entry['sample_id']} · {entry['title']}", "", f"拟用简介：{entry['description']}", "", f"处理：{entry['decision']}。", ""]
        md += [f"- {issue}" for issue in entry["issues"]]
        md += ["", f"核对依据：{entry['evidence']}", ""]
        md += [f"参考：[{ref['label']}]({ref['url']})" for ref in entry["references"]]
        md += [""]
    md += ["## 后续执行边界", "", "先由用户确认样例命名、分类与资料详略，再按相同规则核对其他候选。未匹配曲库的766种内容尚未通过发布审核；完全相同文件仅拟跳过重复收录，原文件不删除。公开分享条件、版本、调性等疑点集中记录，未解决的保持待核状态。", "", "本轮没有修改data.json、logs.json、storage-manifest.json或submissions.db，没有上传R2或推送部署。发布前刷新曲库基线并核对其他任务是否同时写库。", ""]
    (OUT / "整理样例与初筛结果.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps({"review_html": str(OUT / "review.html"), "proposed_entries": len(review["entries"]), "sample_files": len(evidence), "rendered_pages": 27, "publication_status": "not_published"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
