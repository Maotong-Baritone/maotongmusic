"""Prepare a bounded three-score musical batch; no public writes or uploads."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import uuid
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/local_sheetmusic/2026-10-29/musicals"
BATCH_ID = "local-musicals-trial-three-20261029"

DETAILS = {
    1: {
        "title": "Anthem", "work": "Chess", "composer": "Benny Andersson、Björn Ulvaeus",
        "category": "音乐剧选段", "sub_category": "", "tonality": "D大调",
        "language": "英语", "voice_types": "声乐、钢琴", "voice_count": "1",
        "description": "选自音乐剧Chess，Tim Rice词。D大调声乐与钢琴谱，附和弦标记及吉他和弦图；PDF 5页。扫描保留排练手写标记及原授权水印。谱面版权署Three Knights Limited/Union Songs AB，1984；Universal Music Publishing International B.V.。",
        "inspection": "5页全部渲染并通览，首尾重点检查；题名、所属剧目、英文歌词、单声部与钢琴核对；两升号及末页D和弦终止。含手写排练标记与原持有人水印。",
        "rights_evidence": "谱面印有1984年版权、All Rights Reserved及限定持有人的授权水印，未见允许网站公开下载的授权记录。",
        "rights_status": "awaiting_public_distribution_authorization",
        "reference_url": "https://www.concordtheatricals.com/p/2172/chess",
    },
    12: {
        "title": "Lost in the Stars", "work": "Lost in the Stars", "composer": "Kurt Weill/库尔特·魏尔",
        "category": "音乐剧选段", "sub_category": "", "tonality": "G大调",
        "language": "英语", "voice_types": "声乐、钢琴", "voice_count": "1",
        "description": "选自同名音乐剧，Maxwell Anderson词。G大调声乐与钢琴谱，附和弦标记；PDF 4页，对应印刷页94–97。谱面署Hampshire House Publishing Corp.与Chappell & Co.，版权1946、续期1974。扫描留有大幅页边空白。",
        "inspection": "4页全部渲染并通览，首尾重点检查；作曲、作词、同名剧目、一升号与末页G和弦终止核对；印刷页连续94–97。单曲与同名完整剧目分别存入标题、所属作品。",
        "rights_evidence": "谱面印有1946年版权、1974年续期及All Rights Reserved，未见允许网站公开下载的授权记录。",
        "rights_status": "awaiting_public_distribution_authorization",
        "reference_url": "https://www.themorgan.org/music-manuscripts-and-printed-music/110183",
    },
    27: {
        "title": "心脏", "work": "蝶", "composer": "三宝",
        "category": "音乐剧选段", "sub_category": "", "tonality": "",
        "language": "汉语", "voice_types": "男高音、钢琴", "voice_count": "1",
        "description": "选自音乐剧《蝶》，梁山伯唱段；关山词，三宝曲。男高音与钢琴谱，汉语歌词；PDF 7页。扫描含制谱宣传标记，清晰度一般；具体出版信息未注明，调性暂空待核。",
        "inspection": "7页全部渲染并通览，首尾重点检查；首张谱面印有题名、音乐剧《蝶》梁山伯唱段、男高音、关山词、三宝曲；歌词声部与钢琴谱表核对，结尾终止存在。调性不据一降号直接推定。",
        "rights_evidence": "无出版者或公开分享许可说明；含制谱服务宣传标记，需确认来源与公开分享授权。",
        "rights_status": "awaiting_source_and_public_distribution_authorization",
        "reference_url": "",
    },
}


def main():
    rows = json.loads((OUT / "source_inventory.json").read_text(encoding="utf-8"))
    decision_path = OUT / "user_decision.json"
    user_decision = json.loads(decision_path.read_text(encoding="utf-8")) if decision_path.exists() else {}
    publication_hold = user_decision.get("public_publication_on_hold") is True
    storage_bytes = (ROOT / "storage-manifest.json").read_bytes()
    catalog_bytes = (ROOT / "data.json").read_bytes()
    storage = json.loads(storage_bytes)
    existing_hashes = {r["sha256"] for r in storage["entries"]}
    assert len(rows) == 28
    selected = []
    for row in rows:
        number = row["file_number"]
        content = Path(row["source_path"]).read_bytes()
        assert hashlib.sha256(content).hexdigest() == row["sha256"]
        if row["sha256"] in existing_hashes:
            row["decision"] = "跳过：与现有曲库完全相同"
        elif row["filename"] == "Workshop casting 5_12_25.pdf":
            row["decision"] = "排除：演出分角表，无乐谱"
        elif number in DETAILS:
            row["decision"] = "本地草稿：资料已整理，公开暂缓" if publication_hold else "首批候选：资料已整理，等待公开分享授权范围"
            pid = str(uuid.uuid5(uuid.NAMESPACE_URL, "maotongmusic:local-sheetmusic:sha256:" + row["sha256"]))
            relative_pdf = f"pdfs/{number:02d}.pdf"
            destination = OUT / relative_pdf
            destination.parent.mkdir(exist_ok=True)
            shutil.copyfile(row["source_path"], destination)
            assert hashlib.sha256(destination.read_bytes()).hexdigest() == row["sha256"]
            assert len(list((OUT / "previews" / f"{number:02d}").glob("page-*.png"))) == row["page_count"]
            item = {
                **DETAILS[number], "source_filename": row["filename"], "source_path": row["source_path"],
                "source_sha256": row["sha256"], "source_file_size": row["file_size"],
                "public_id": pid, "filename": f"音乐剧选段/{pid}.pdf", "page_count": row["page_count"],
                "import_batch_id": BATCH_ID, "local_pdf": relative_pdf, "sample_number": number,
                "has_lyrics": False, "publication_status": "not_uploaded", "rights_confirmed": False,
            }
            selected.append(item)
            if publication_hold:
                item["rights_status"] = "user_confirmed_no_public_distribution_authorization"
                item["publication_status"] = "on_hold_not_uploaded"
        else:
            row["decision"] = "本地候选：待补充资料，公开暂缓" if publication_hold else "后续候选：谱面、资料及公开分享条件待核"
    assert sum("跳过" in r["decision"] for r in rows) == 1
    assert sum("排除" in r["decision"] for r in rows) == 1
    plan = {
        "batch_id": BATCH_ID, "scope_folder": "音乐剧", "source_file_count": 28,
        "skip_existing_count": 1, "exclude_non_score_count": 1,
        "remaining_score_candidates": 26, "trial_file_count": 3, "trial_page_count": 16,
        "user_authorized_upload": True,
        "user_publication_hold": publication_hold,
        "user_decision": user_decision,
        "rights_confirmation": "user_confirmed_no_authorization" if publication_hold else "pending_user_response",
        "publication_status": "not_uploaded", "uploaded_count": 0, "published_count": 0,
        "catalog_sha256_at_preparation": hashlib.sha256(catalog_bytes).hexdigest(),
        "storage_manifest_sha256_at_preparation": hashlib.sha256(storage_bytes).hexdigest(),
        "files": selected,
    }
    (OUT / "trial_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "folder_review.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (OUT / "音乐剧文件清单.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["原文件名", "PDF页数", "处理状态", "SHA256"])
        writer.writerows([r["filename"], r["page_count"], r["decision"], r["sha256"]] for r in rows)
    if publication_hold:
        print("Publication hold recorded. Rebuild the private review with tools/local_musicals_private.py.")
        return
    parent = (OUT.parent / "review.html").read_text(encoding="utf-8")
    css = re.search(r"<style>(.*?)</style>", parent, re.S).group(1)
    cards = []
    for item in selected:
        number = item["sample_number"]
        facts = {"作曲家": item["composer"], "所属作品": item["work"], "分类": item["category"],
                 "调性": item["tonality"] or "待核实，暂空", "编制": item["voice_types"], "语言": item["language"], "页数": str(item["page_count"])}
        facts_html = "".join(f"<div><dt>{escape(k)}</dt><dd>{escape(v)}</dd></div>" for k, v in facts.items())
        ref = f'<p><a href="{escape(item["reference_url"], quote=True)}" target="_blank">作品资料参考</a></p>' if item["reference_url"] else ""
        cards.append(f'''<article class="card"><div class="cardbody"><div class="eyebrow">首批候选 · 尚未上传</div><h2>{escape(item['title'])}</h2><dl>{facts_html}</dl><div class="description"><b>拟用简介</b><p>{escape(item['description'])}</p></div><details><summary>核对依据与原文件</summary><p>{escape(item['inspection'])}</p><p>{escape(item['source_filename'])}</p>{ref}</details><div class="issues"><b>待确认的分享范围</b><p>{escape(item['rights_evidence'])}</p></div><div class="links"><a href="{item['local_pdf']}" target="_blank">查看原PDF</a><a href="previews/{number:02d}/contact.jpg" target="_blank">全部页面缩览</a></div></div><a class="preview" href="{item['local_pdf']}" target="_blank"><img src="previews/{number:02d}/page-1.png" alt="首张谱面"><span>原谱预览</span></a></article>''')
    table_rows = "".join(f"<tr><td>{escape(r['filename'])}</td><td>{r['page_count']}</td><td>{escape(r['decision'])}</td></tr>" for r in rows)
    html = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>音乐剧首批上传准备</title><style>{css}</style></head><body><main><div class="eyebrow">猫瞳音乐 · 按文件夹处理</div><h1>音乐剧首批上传准备</h1><span class="status">3份资料已整理 · 等待公开分享授权范围</span><div class="stats"><div class="stat"><strong>28</strong><span>文件夹内PDF</span></div><div class="stat"><strong>1</strong><span>与曲库相同，跳过</span></div><div class="stat"><strong>1</strong><span>分角表，排除</span></div><div class="stat"><strong>3 / 16</strong><span>首批候选 / PDF页数</span></div></div><p class="intro">按用户要求，跳过完全重复及与现有曲库完全相同的文件；书和剧本保持排除。音乐剧文件夹余下26份乐谱候选。首批三份已整理资料、渲染并检查全部16页，保持原PDF不变。</p><div class="note">你已授权开始上传。另待确认的是这些版本能否在网站公开提供PDF下载：多份商业谱的许可页限定个人使用，首批中也有授权水印或保留权利标记。目前上传0份、上线0份，正式目录、数据库、首页动态均未写入。</div><div class="actions"><a href="音乐剧文件清单.csv">下载28份文件清单</a><a href="trial_plan.json">首批结构化资料</a><a href="../review.html">返回全量预审</a></div>{''.join(cards)}<h3>文件夹处理清单</h3><div class="tablewrap"><table><thead><tr><th>文件</th><th>PDF页数</th><th>处理状态</th></tr></thead><tbody>{table_rows}</tbody></table></div><footer>文件名只作线索，后续分类以实际内容为准。Street_Scene_Score.pdf为278页长文件，已留在后续候选，尚未全量审核；它的首张谱面与具体版本需另行核对。个人分角信息不会放入公开目录。</footer></main></body></html>'''
    (OUT / "review.html").write_text(html, encoding="utf-8")
    (OUT / "CONTINUATION.md").write_text("# 音乐剧首批断点\n\n2026-10-29：用户要求按文件夹开始上传，先试音乐剧，跳过完全重复及曲库已有文件。\n\n已清点28份；生死对决与现有曲库SHA256一致，跳过；Workshop casting 5_12_25.pdf为分角表，排除。余26份乐谱候选。\n\n首批Anthem、Lost in the Stars、心脏三份共16页已全部渲染、通览，并重点核对首尾；资料见trial_plan.json。心脏调性暂空。其他23份乐谱未完成谱面审核。\n\n已通过异步问题询问公开分享授权范围，尚未收到回复。问题依据为实际Musicnotes许可页对个人使用与公开传输的区分，以及首批文件的权利标记；不需要用户重复授权上传操作。\n\n未上传R2、未写正式目录/数据库/首页动态，未推送部署。下一步先读取用户回复；如有覆盖具体文件的公开下载授权，再刷新曲库查重、核验本批指纹和元数据，备份后使用有界发布流程。不要将个人分角表、审核输出或其他开发文件提交到公开站点。\n", encoding="utf-8")
    for item in selected:
        assert hashlib.sha256((OUT / item["local_pdf"]).read_bytes()).hexdigest() == item["source_sha256"]
    assert (ROOT / "data.json").read_bytes() == catalog_bytes
    assert (ROOT / "storage-manifest.json").read_bytes() == storage_bytes
    print(json.dumps({k: plan[k] for k in ["source_file_count", "skip_existing_count", "exclude_non_score_count", "remaining_score_candidates", "trial_file_count", "trial_page_count", "uploaded_count", "published_count", "rights_confirmation"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
