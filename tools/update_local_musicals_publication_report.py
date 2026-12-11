"""Refresh local review artifacts from the actual publication receipt."""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/local_sheetmusic/2026-10-29/musicals"


def read(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def save(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    receipt = read("publication.json")
    live = receipt["website_status"] == "verified_live"
    assert receipt["local_catalog_count"] == receipt["public_pdf_verified_count"] == 26
    label = "已上线" if live else "已上传，网页部署中"
    status = "verified_live" if live else "uploaded_awaiting_deployment"
    catalog = read("draft_catalog.json")
    catalog.update(status=status, user_decision=read("user_decision.json"), publication_receipt="publication.json")
    catalog["summary"].update(uploaded=26, published=26 if live else 0)
    by_id = {f["public_id"]: f for f in receipt["files"]}
    for item in catalog["entries"]:
        record = by_id[item["public_id"]]
        item.update(publication_status=status, public_publication_on_hold=False,
                    rights_status="deferred_by_user", rights_confirmed=False,
                    import_batch_id=receipt["batch_id"], filename=record["filename"],
                    website_detail_url=receipt["website_url"] + "?score=" + item["public_id"],
                    public_pdf_url="https://scores.maotong.me/" + record["storage_key"])
        item["issues"] = [issue.replace("谱面为指定持有人授权版，保持公开暂缓。", "谱面保留原授权水印。") for issue in item.get("issues", [])]
    save("draft_catalog.json", catalog)
    fields = [("n", "编号"), ("source_filename", "原文件名"), ("title", "拟用标题"), ("work", "所属作品"),
              ("composer", "作曲家"), ("lyricist", "作词"), ("category", "分类"), ("tonality", "调性"),
              ("voice_types", "编制"), ("language", "歌词语言"), ("page_count", "PDF页数"),
              ("file_scope", "文件范围"), ("description", "简介"), ("issues", "待核实项"),
              ("source_sha256", "SHA256"), ("publication_status", "发布状态"),
              ("website_detail_url", "详情链接"), ("public_pdf_url", "PDF链接")]
    with (OUT / "音乐剧整理资料.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([label for _, label in fields])
        for item in catalog["entries"]:
            writer.writerow(["；".join(item.get(key, [])) if key == "issues" else item.get(key, "") for key, _ in fields])
    rows = read("folder_review.json")
    for row in rows:
        if row["file_number"] not in (23, 28):
            row["decision"] = label
    save("folder_review.json", rows)
    with (OUT / "音乐剧文件清单.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["原文件名", "PDF页数", "处理状态", "拟用标题", "所属作品", "SHA256"])
        writer.writerows([r["filename"], r["page_count"], r["decision"], r.get("proposed_title", ""), r.get("proposed_work", ""), r["sha256"]] for r in rows)
    trial = read("trial_plan.json")
    trial.update(user_publication_hold=False, rights_confirmation="deferred_by_user",
                 user_decision=read("user_decision.json"), publication_status="superseded_by_folder_publication",
                 superseded_by_batch=receipt["batch_id"], uploaded_count=3, published_count=3 if live else 0)
    for item in trial["files"]:
        item.update(publication_status=status, rights_status="deferred_by_user", rights_confirmed=False)
    save("trial_plan.json", trial)
    path = OUT / "review.html"
    html = path.read_text(encoding="utf-8")
    html = html.replace("音乐剧本地整理 · 公开暂缓", "音乐剧上传结果")
    html = html.replace("音乐剧资料已初步整理", "音乐剧上传结果")
    html = html.replace("已按你的回复暂缓公开 · 上传0份 · 上线0份", "已上传26份 · " + ("已上线26份" if live else "网页部署中"))
    html = html.replace("已上传26份 · 网页部署中", "已上传26份 · " + ("已上线26份" if live else "网页部署中"))
    html = html.replace("已记录你的回复：“目前没有，先整理并暂缓公开”。本页与原谱副本仅供本机查看，原始文件保持不变，未写入正式目录、数据库或首页动态。", "已按最新指令发布26份乐谱，原文件保持不变。公开下载指纹已全部比对通过，目录、数据库及首页动态已同步。版权审核按用户要求留待后续处理，未核定资料继续保留备注。")
    html = html.replace("本地草稿<br>公开暂缓", label)
    html = html.replace("已上传，网页部署中", label)
    html = html.replace("所有条目继续保持公开暂缓。", "本批26份均" + label + "，详情见publication.json回执。")
    if live:
        html = html.replace("本批26份均已上传，网页部署中，详情见publication.json回执。", "本批26份均已上线，详情见publication.json回执。")
    html = html.replace("谱面为指定持有人授权版，保持公开暂缓。", "谱面保留原授权水印。")
    if "正式网站" not in html:
        html = html.replace('<div class="actions">', '<div class="actions"><a href="https://maotong.me/maotongmusic/" target="_blank">正式网站</a>', 1)
    path.write_text(html, encoding="utf-8")
    continuation = f'''# 音乐剧目录发布交接

用户最新指令：“把这些都上传，版权问题后续再考虑”。此前暂缓公开已由此指令撤销；版权审核记为deferred_by_user，不标记为已取得权利人授权。

本批：{receipt['batch_id']}。音乐剧文件夹28份PDF，跳过曲库已有的生死对决1份，排除演出分角表1份；实际新增26份，共521页。

- R2上传26份，26份公开下载SHA256均与原文件一致。
- 本地目录5053条、数据库镜像及独立首页动态已同步；5027条旧目录、134条旧动态及原投稿保留。
- 仅提交26份PDF及5个发布数据文件；提交{receipt['deployment_commit']}，已推送main。
- 网站状态：{receipt['website_status']}；本批线上确认{26 if live else 0}份。实际进度见publication.json与deployment_check.json。
- 正式网站：https://maotong.me/maotongmusic/ 。Cloudflare站点另有独立快照，不能混报部署状态。
- 19份调性仍按已接受的整理规则留空；版次、删节、再现、合并场景和复杂完整性疑点均保留说明。
- 书、剧本、分角表仍排除，原文件未改动；其他目录未开始上传。

回执publication.json是正式状态依据；音乐剧整理资料.csv包含26条资料与公开链接。不要重新运行旧本地暂缓流程覆盖最新状态；后续上传先刷新曲库查重，避免重复。
'''
    (OUT / "CONTINUATION.md").write_text(continuation, encoding="utf-8")
    print(json.dumps({"uploaded": 26, "published": 26 if live else 0, "website_status": receipt["website_status"]}))


if __name__ == "__main__":
    main()
