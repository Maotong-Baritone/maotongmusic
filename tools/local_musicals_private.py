"""Build private musical-score metadata drafts, respecting the user's hold."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import sys
import uuid
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import local_musicals_trial

OUT = local_musicals_trial.OUT


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    decision = json.loads((OUT / "user_decision.json").read_text(encoding="utf-8"))
    assert decision["public_publication_on_hold"] is True
    assert decision["public_distribution_authorization_available"] is False
    protected = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                 for name in ("data.json", "logs.json", "storage-manifest.json", "submissions.db")}
    local_musicals_trial.main()
    rows = json.loads((OUT / "folder_review.json").read_text(encoding="utf-8"))
    sources = {r["file_number"]: r for r in rows}
    curated = json.loads((OUT / "private_metadata.json").read_text(encoding="utf-8"))
    trial = json.loads((OUT / "trial_plan.json").read_text(encoding="utf-8"))
    trial_by_number = {r["sample_number"]: r for r in trial["files"]}
    entries = []
    for detail in curated["entries"]:
        n = detail["n"]
        source = sources[n]
        inherited = trial_by_number.get(n, {}) if detail.get("inherit_trial") else {}
        item = {"category": "音乐剧选段", "sub_category": "", "tonality": "", "language": "英语", **inherited, **detail}
        pid = str(uuid.uuid5(uuid.NAMESPACE_URL, "maotongmusic:local-sheetmusic:sha256:" + source["sha256"]))
        folder = OUT / "previews" / f"{n:02d}"
        preview = next(p for p in (folder / "first.png", folder / "page-1.png", folder / "page-01.png", folder / "page-001.png") if p.exists())
        contacts = sorted(folder.glob("contact-*.jpg"))
        rendered = list((ROOT / "tmp/pdfs/local-musicals" / f"{n:02d}").glob("page-*.jpg"))
        assert len(rendered) == source["page_count"]
        assert len(contacts) == (source["page_count"] + 23) // 24
        pdf_rel = f"pdfs/{n:02d}.pdf"
        target = OUT / pdf_rel
        shutil.copyfile(source["source_path"], target)
        assert hashlib.sha256(target.read_bytes()).hexdigest() == source["sha256"]
        item.update({
            "public_id": pid, "source_filename": source["filename"], "source_sha256": source["sha256"],
            "source_file_size": source["file_size"], "page_count": source["page_count"],
            "local_pdf": pdf_rel, "first_page_preview": preview.relative_to(OUT).as_posix(),
            "contact_sheets": [p.relative_to(OUT).as_posix() for p in contacts],
            "rendered_pages": len(rendered), "metadata_status": "local_draft_with_recorded_uncertainties",
            "inspection_status": "all_pages_rendered_headers_and_selected_content_checked_not_note_by_note",
            "rights_status": "user_confirmed_no_public_distribution_authorization",
            "publication_status": "on_hold_not_uploaded", "rights_confirmed": False,
            "public_publication_on_hold": True,
        })
        item.pop("inherit_trial", None)
        item.setdefault("issues", [])
        item.setdefault("contents", [])
        item.setdefault("reference_url", "")
        entries.append(item)
        source.update(decision="本地资料草稿已整理，公开暂缓", proposed_title=item["title"], proposed_work=item["work"], proposed_category=item["category"])
    assert len(entries) == 26
    assert sum(r["page_count"] for r in entries) == 521
    assert len({r["source_sha256"] for r in entries}) == 26
    result = {
        "review_date": "2026-10-29", "user_decision": decision,
        "summary": {"source_files": 28, "draft_score_files": 26, "rendered_pages": 521,
                    "skip_existing": 1, "exclude_non_score": 1, "uploaded": 0, "published": 0},
        "status": "local_drafts_publication_on_hold", "metadata_scope": curated["note"],
        "protected_file_sha256_at_review": protected, "entries": entries,
    }
    dump(OUT / "draft_catalog.json", result)
    dump(OUT / "folder_review.json", rows)
    fields = [("n", "编号"), ("source_filename", "原文件名"), ("title", "拟用标题"), ("work", "所属作品"),
              ("composer", "作曲家"), ("lyricist", "作词"), ("category", "拟分类"), ("tonality", "调性"),
              ("voice_types", "编制"), ("language", "歌词语言"), ("page_count", "PDF页数"),
              ("file_scope", "文件范围"), ("description", "拟用简介"), ("issues", "待核实项"),
              ("reference_url", "参考资料"), ("source_sha256", "SHA256"), ("publication_status", "发布状态")]
    with (OUT / "音乐剧整理资料.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([label for _, label in fields])
        for item in entries:
            writer.writerow(["；".join(item.get(key, [])) if key == "issues" else item.get(key, "") for key, _ in fields])
    with (OUT / "音乐剧文件清单.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["原文件名", "PDF页数", "处理状态", "拟用标题", "所属作品", "SHA256"])
        writer.writerows([r["filename"], r["page_count"], r["decision"], r.get("proposed_title", ""), r.get("proposed_work", ""), r["sha256"]] for r in rows)
    parent = (OUT.parent / "review.html").read_text(encoding="utf-8")
    css = re.search(r"<style>(.*?)</style>", parent, re.S).group(1)
    css += ".catalog td:nth-child(1){min-width:300px}.catalog td:nth-child(2){min-width:150px}.catalog td:nth-child(3){min-width:160px}.catalog td:nth-child(4){min-width:180px}.catalog img{max-width:200px;max-height:240px;object-fit:contain}.catalog details{color:var(--ink)}.catalog .issues{min-width:500px}.catalog .source{font-size:12px;color:var(--muted)}.catalog th{position:sticky;top:0}.catalog .links{flex-wrap:wrap}.mini{font-size:12px;color:var(--muted)}"
    html_rows = []
    for item in entries:
        issues_html = "".join(f"<li>{escape(issue)}</li>" for issue in item["issues"])
        if not issues_html:
            issues_html = "<li>暂无另列的内容疑点；完整版本信息仍可后续补充。</li>"
        toc = "".join(f'<li>{escape(part["title"])}：PDF {part["pdf_page"]}' + (f'–{part["pdf_end_page"]}' if part.get("pdf_end_page") else "") + "</li>" for part in item["contents"])
        if item.get("printed_contents"):
            toc += "<li>以下为原目录印刷页码，PDF对应页尚未逐项核验：</li>"
            toc += "".join(f'<li>{escape(part["title"])}：印刷第{part["printed_page"]}页</li>' for part in item["printed_contents"])
        toc_html = f"<details><summary>文件内部定位</summary><ul>{toc}</ul></details>" if toc else ""
        contacts = "".join(f'<a href="{p}" target="_blank">缩览 {index + 1}</a>' for index, p in enumerate(item["contact_sheets"]))
        reference = f'<a href="{escape(item["reference_url"], quote=True)}" target="_blank" rel="noreferrer">作者/作品资料</a>' if item["reference_url"] else ""
        detail = f'''<details><summary>简介、范围及待核实项</summary><p><b>拟用简介：</b>{escape(item['description'])}</p><p>作词：{escape(item.get('lyricist',''))}；分类：{escape(item['category'])}；语言：{escape(item['language'])}；范围：{escape(item['file_scope'])}</p>{toc_html}<div class="issues"><ul>{issues_html}</ul></div><div class="links"><a href="{item['local_pdf']}" target="_blank">原PDF</a>{contacts}{reference}</div><p><img src="{item['first_page_preview']}" alt="首张谱面" loading="lazy"></p></details>'''
        search = " ".join(str(item.get(key, "")) for key in ("title", "work", "composer", "source_filename", "file_scope", "description", "issues")).lower()
        html_rows.append(f'''<tr data-search="{escape(search, quote=True)}"><td><b>{escape(item['title'])}</b><div class="source">{escape(item['source_filename'])}</div>{detail}</td><td>{escape(item['work'])}</td><td>{escape(item['composer'])}</td><td>{escape(item['voice_types'])}<br><span class="mini">{escape(item['tonality']) or '调性暂空待核'}</span></td><td>{item['page_count']}</td><td>本地草稿<br>公开暂缓</td></tr>''')
    audit = "".join(f"<tr><td>{escape(r['filename'])}</td><td>{r['page_count']}</td><td>{escape(r['decision'])}</td></tr>" for r in rows if r["file_number"] in (23, 28))
    html = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>音乐剧本地整理 · 公开暂缓</title><style>{css}</style></head><body><main><div class="eyebrow">猫瞳音乐 · 本地整理草稿</div><h1>音乐剧资料已初步整理</h1><span class="status">已按你的回复暂缓公开 · 上传0份 · 上线0份</span><div class="stats"><div class="stat"><strong>26</strong><span>乐谱资料草稿</span></div><div class="stat"><strong>521</strong><span>已渲染PDF页数</span></div><div class="stat"><strong>1</strong><span>与曲库相同，跳过</span></div><div class="stat"><strong>1</strong><span>分角表，排除</span></div></div><p class="intro">已记录你的回复：“目前没有，先整理并暂缓公开”。本页与原谱副本仅供本机查看，原始文件保持不变，未写入正式目录、数据库或首页动态。</p><div class="note">曲名、所属剧目、作曲家、作词、语言、编制、文件范围和页数已形成26条本地草稿。调性或版本缺乏可靠依据时留空并记录。全521页已渲染；重点查看首张谱面和必要内容页，未完成全部音符校勘，复杂文件的完整性另列待核。</div><div class="actions"><a href="音乐剧整理资料.csv">下载26条整理资料 CSV</a><a href="音乐剧文件清单.csv">下载28份处理清单</a><a href="draft_catalog.json">结构化草稿 JSON</a></div><div class="filters"><input type="search" id="search" placeholder="搜索曲名、剧目、作曲家、文件名或疑点" aria-label="搜索草稿"></div><p class="count" id="count">显示26条草稿；展开条目可看简介、文件定位、缩览与疑点。</p><div class="tablewrap catalog"><table><thead><tr><th>曲名与核对详情</th><th>所属作品</th><th>作曲家</th><th>编制 / 调性</th><th>PDF页</th><th>状态</th></tr></thead><tbody id="scores">{''.join(html_rows)}</tbody></table></div><h3>已跳过 / 排除</h3><div class="tablewrap"><table><thead><tr><th>原文件</th><th>PDF页</th><th>处理</th></tr></thead><tbody>{audit}</tbody></table></div><footer>标题按实际文件范围整理：Fun Home选段包含前后场景，Les Misérables合并文件保留分段定位，Carousel为终场再现版；Street Scene按扉页“An American Opera”及实际声乐钢琴编制拟分类。所有条目继续保持公开暂缓。</footer><script>const search=document.getElementById('search');const rows=[...document.querySelectorAll('#scores tr')];search.addEventListener('input',()=>{{const q=search.value.trim().toLocaleLowerCase();let count=0;for(const row of rows){{const show=row.dataset.search.includes(q);row.hidden=!show;if(show)count++}}document.getElementById('count').textContent=`显示 ${{count}} / 26 条草稿；展开条目查看详情。`}});</script></main></body></html>'''
    (OUT / "review.html").write_text(html, encoding="utf-8")
    continuation = """# 音乐剧本地整理断点

日期：2026-10-29。用户最新回复：“目前没有，先整理并暂缓公开”。

## 当前状态

- 音乐剧目录共28份PDF；1份生死对决与现有曲库SHA256相同而跳过，1份Workshop casting分角表排除。
- 剩余26份乐谱共521页均已渲染，完成标题、剧目、作者、语言、编制、范围与页数的初步本地草稿。
- 首批3份16页已通览；其他文件检查首张谱面及必要内容页，复杂范围与不明调性记录为待核，不代表全部音符或版本已审核。
- 实际资料见draft_catalog.json；音乐剧整理资料.csv为导出快照；review.html为本机只读预审页。
- 全部公开暂缓，上传0份、上线0份；未写公开目录、数据库、首页动态，未上传R2，未推送部署。

## 已发现的范围与版本问题

- Change It是Keyboard 1/Conductor删节标记版，含黑笔涂划和印刷页码跳跃。
- Fun Home文件含前场景、Telephone Wire、After Telephone Wire及Edges of the World标题页；PDF定位已记录。
- Red and Black文件实际含The ABC Café、The People’s Song及Rue Plumet开头；PDF定位已记录。
- You'll Never Walk Alone文件为Carousel第31曲Finale Ultimo再现版。
- Street Scene是完整两幕歌剧声乐钢琴谱候选，278页；扉页、印刷歌曲目录及正文PDF起始页已记录，中间完整性仍待逐曲复核。
- The Men Who Run the Country含替换歌词版；不是纯歌词文件。
- The March文件名写E Major，但谱内含C♯m和Dm等段落，调性暂空。

## 后续边界

继续本地核对、补齐调性及版本，不公开发布本音乐剧批次。仅在用户明确给出后续新指示及相应分享范围后再评估发布。书、剧本仍整目录排除；完全相同与曲库已有文件继续跳过。原文件不删除、不改动；不把分角表或审核输出提交公开站点。

重建本地审核页：运行tools/local_musicals_private.py；依赖user_decision.json与private_metadata.json。
"""
    (OUT / "CONTINUATION.md").write_text(continuation, encoding="utf-8")
    assert all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest for name, digest in protected.items())
    print(json.dumps(result["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
