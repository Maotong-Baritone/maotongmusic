"""Inventory local scores and render a small review set, without publishing."""
from __future__ import annotations

import concurrent.futures
import csv
import hashlib
import json
import logging
import shutil
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(r"C:\Users\yumao\Desktop\Sheetmusic")
OUT = ROOT / "output/local_sheetmusic/2026-10-29"
EXCLUDED = {"书", "剧本"}
SAMPLES = [
    ("01", "钢琴谱/斯克里亚宾/Scriabin_Op.58_Album_Leaf.pdf"),
    ("02", "柏辽兹二重唱Canon libre à la quinte.pdf"),
    ("03", "Elégy boulanger.pdf"),
    ("04", "Nadia Boulanger Le couteau.pdf"),
    ("05", "艺术歌曲/迎接 D.pdf"),
    ("06", "艺术歌曲/迎接 F.pdf"),
    ("07", "合唱/外文合唱/Ave_verum_corpus_Saint-Saens.pdf"),
    ("08", "咏叹调/英美咏叹调/I am a Pirate King-《The Pirates of Penzance》Sullivan.pdf"),
]


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fingerprint(path):
    digest = hashlib.sha256()
    before = path.stat()
    with path.open("rb") as stream:
        signature = stream.read(1024)
        digest.update(signature)
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError(f"Source changed while reading: {path}")
    rel = path.relative_to(SOURCE)
    row = {
        "relative_path": rel.as_posix(), "filename": path.name,
        "folder": rel.parts[0] if len(rel.parts) > 1 else "根目录",
        "file_size": after.st_size, "sha256": digest.hexdigest(),
        "pdf_header": b"%PDF-" in signature, "page_count": None,
        "encrypted": None, "parse_error": "", "metadata_status": "未核对谱面",
    }
    try:
        reader = PdfReader(path, strict=False)
        row["encrypted"] = reader.is_encrypted
        if reader.is_encrypted and not reader.decrypt(""):
            row["parse_error"] = "需要密码；未尝试破解"
        else:
            row["page_count"] = len(reader.pages)
    except Exception as exc:
        row["parse_error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
    return row


def inventory():
    OUT.mkdir(parents=True, exist_ok=True)
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    all_files = sorted(p for p in SOURCE.rglob("*.pdf") if p.is_file())
    paths = [p for p in all_files if p.relative_to(SOURCE).parts[0] not in EXCLUDED]
    library = json.loads((ROOT / "data.json").read_text(encoding="utf-8"))
    storage = json.loads((ROOT / "storage-manifest.json").read_text(encoding="utf-8"))
    by_public_id = {str(row.get("public_id")): row for row in library}
    remote_by_hash = defaultdict(list)
    for item in storage["entries"]:
        catalog = by_public_id.get(item["public_id"], {})
        remote_by_hash[item["sha256"]].append({
            "public_id": item["public_id"], "title": catalog.get("title", ""),
            "composer": catalog.get("composer", ""), "filename": catalog.get("filename", ""),
            "catalog_present": bool(catalog),
        })
    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        for index, row in enumerate(executor.map(fingerprint, paths), 1):
            rows.append(row)
            if index % 100 == 0:
                print(f"Inventoried {index}/{len(paths)} PDFs", flush=True)
    local_by_hash = defaultdict(list)
    for row in rows:
        local_by_hash[row["sha256"]].append(row["relative_path"])
    for row in rows:
        row["identical_local_files"] = [p for p in local_by_hash[row["sha256"]] if p != row["relative_path"]]
        row["existing_catalog_matches"] = remote_by_hash.get(row["sha256"], [])
        row["disposition"] = "与现有曲库文件完全相同" if row["existing_catalog_matches"] else (
            "文件夹内存在完全相同文件" if row["identical_local_files"] else "待核对资料")
    summary = {
        "scope_files": len(rows), "scope_bytes": sum(r["file_size"] for r in rows),
        "excluded_files": len(all_files) - len(paths),
        "folders": dict(Counter(r["folder"] for r in rows)),
        "unique_content": len(local_by_hash),
        "local_duplicate_groups": sum(len(v) > 1 for v in local_by_hash.values()),
        "local_redundant_files": sum(len(v) - 1 for v in local_by_hash.values()),
        "files_matching_existing_catalog": sum(bool(r["existing_catalog_matches"]) for r in rows),
        "unique_content_matching_existing_catalog": sum(h in remote_by_hash for h in local_by_hash),
        "unique_content_not_in_existing_catalog": sum(h not in remote_by_hash for h in local_by_hash),
        "parse_problem_files": sum(bool(r["parse_error"]) for r in rows),
        "catalog_entries_at_inventory": len(library),
    }
    result = {
        "created_at": datetime.now(timezone.utc).isoformat(), "source_root": str(SOURCE),
        "excluded_folders": sorted(EXCLUDED), "publication_status": "not_published",
        "note": "仅完成文件级清点与SHA256查重；未全量核对谱面、元数据或公开分享权限。现有曲库匹配基于本地正式目录及存储清单，不代表本次核验线上文件。",
        "catalog_sha256": hashlib.sha256((ROOT / "data.json").read_bytes()).hexdigest(),
        "storage_manifest_sha256": hashlib.sha256((ROOT / "storage-manifest.json").read_bytes()).hexdigest(),
        "summary": summary, "files": rows,
    }
    save_json(OUT / "inventory.json", result)
    with (OUT / "inventory.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["相对路径", "目录", "字节数", "PDF页数", "SHA256", "初筛结果", "相同本地文件", "现有曲库匹配", "解析问题", "资料状态"])
        for r in rows:
            writer.writerow([r["relative_path"], r["folder"], r["file_size"], r["page_count"], r["sha256"], r["disposition"],
                             " | ".join(r["identical_local_files"]),
                             " | ".join(f'{m["title"]} [{m["public_id"]}]' for m in r["existing_catalog_matches"]),
                             r["parse_error"], r["metadata_status"]])
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return result


def render_samples(result):
    poppler = shutil.which("pdftoppm")
    if not poppler:
        raise RuntimeError("pdftoppm is required")
    by_path = {r["relative_path"]: r for r in result["files"]}
    samples = []
    for sample_id, relative in SAMPLES:
        row = dict(by_path[relative])
        source = SOURCE / relative
        asset = OUT / "pdfs" / f"sample-{sample_id}.pdf"
        asset.parent.mkdir(exist_ok=True)
        shutil.copyfile(source, asset)
        assert hashlib.sha256(asset.read_bytes()).hexdigest() == row["sha256"]
        pages_dir = OUT / "previews" / sample_id
        pages_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run([poppler, "-r", "90", "-png", str(asset), str(pages_dir / "page")], check=True, capture_output=True)
        page_files = sorted(pages_dir.glob("page-*.png"))
        assert len(page_files) == row["page_count"]
        contact = Image.new("RGB", (4 * 300, ((len(page_files) + 3) // 4) * 420), "#e8e8e8")
        draw = ImageDraw.Draw(contact)
        for n, path in enumerate(page_files):
            with Image.open(path) as preview:
                preview.thumbnail((286, 388))
                x, y = (n % 4) * 300, (n // 4) * 420
                contact.paste(preview, (x + 7, y + 25))
                draw.text((x + 8, y + 6), f"Sample {sample_id} | PDF {n + 1}", fill="black")
        contact.save(OUT / "previews" / f"sample-{sample_id}-contact.jpg", quality=90)
        reader = PdfReader(asset)
        texts = [{"pdf_page": n + 1, "text": page.extract_text() or ""} for n, page in enumerate(reader.pages)]
        row.update(sample_id=sample_id, local_pdf=f"pdfs/sample-{sample_id}.pdf", rendered_pages=len(page_files),
                   contact_sheet=f"previews/sample-{sample_id}-contact.jpg", text_pages=texts)
        samples.append(row)
        print(f"Sample {sample_id}: {row['page_count']} pages | {relative}", flush=True)
    save_json(OUT / "sample_evidence.json", samples)


if __name__ == "__main__":
    render_samples(inventory())
