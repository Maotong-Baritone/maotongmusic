"""Publish only the 26 explicitly requested local musical-folder scores.

Dry-run by default. Preserves originals, existing catalog records, and submissions.
This workflow records the user's deferred rights review without claiming a license.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import copy
import hashlib
import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import score_storage as storage
from tools.publish_brahms_op116 import atomic_bytes, json_bytes, prepend_json
from tools.sync_object_storage import S3Target

STAGE = ROOT / "output/local_sheetmusic/2026-10-29/musicals"
BATCH_ID = "local-musicals-folder-twenty-six-20261029"
EXPECTED_NUMBERS = set(range(1, 29)) - {23, 28}
PUBLIC_ORIGIN = "https://scores.maotong.me"
FIELDS = ("title", "work", "category", "sub_category", "voice_types", "tonality", "language", "composer")
LOG_MESSAGE = "新增舞台声乐乐谱26份（521页），含《Chess》《Ragtime》《Suffs》《蝶》等音乐剧选段及《Street Scene》声乐钢琴谱；已区分重唱、合唱、删节与再现版本，待核信息保留备注。"


def denver_now():
    try:
        zone = ZoneInfo("America/Denver")
    except ZoneInfoNotFoundError:
        bundled_zone = Path(sys.base_prefix) / "Lib/site-packages/tzdata/zoneinfo/America/Denver"
        with bundled_zone.open("rb") as stream:
            zone = ZoneInfo.from_file(stream, key="America/Denver")
    return datetime.now(timezone.utc).astimezone(zone)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def digest(content):
    return hashlib.sha256(content).hexdigest()


def description_for(source):
    description = source["description"].rstrip("；。")
    notes = [n for n in source.get("issues", []) if not any(s in n for s in ("公开暂缓", "公开分享", "授权版"))]
    if notes:
        description += "；核对备注：" + "；".join(n.rstrip("；。") for n in notes)
    if source.get("contents"):
        parts = []
        for part in source["contents"]:
            page = str(part["pdf_page"])
            if part.get("pdf_end_page"):
                page += "–" + str(part["pdf_end_page"])
            parts.append(f'{part["title"]}：PDF{page}')
        description += "；文件定位：" + "；".join(parts)
    if source.get("printed_contents"):
        description += "；原目录（印刷页码）：" + "；".join(
            f'{part["title"]} p.{part["printed_page"]}' for part in source["printed_contents"])
    return description + "。"


def prepare():
    decision = read_json(STAGE / "user_decision.json")
    if decision.get("public_publication_on_hold") is not False or decision.get("user_authorized_publication") is not True:
        raise ValueError("Current user decision does not authorize this publication")
    authorization = read_json(STAGE / "publication_authorization.json")
    if authorization["batch_id"] != BATCH_ID or authorization["user_instruction"] != "把这些都上传，版权问题后续再考虑":
        raise ValueError("Publication authorization changed")
    drafts = read_json(STAGE / "draft_catalog.json")["entries"]
    if len(drafts) != 26 or {r["n"] for r in drafts} != EXPECTED_NUMBERS or sum(r["page_count"] for r in drafts) != 521:
        raise ValueError("Local score scope changed")
    source_hashes = {r["n"]: r["sha256"] for r in authorization["files"]}
    catalog = read_json(ROOT / "data.json")
    logs = read_json(ROOT / "logs.json")
    manifest = read_json(ROOT / "storage-manifest.json")
    existing_ids = {r["public_id"]: r for r in catalog}
    existing_hashes = {r["sha256"]: r["public_id"] for r in manifest["entries"]}
    next_id = max(int(r["id"]) for r in catalog) + len(drafts)
    date = denver_now().date().isoformat()
    plans = []
    seen_hashes = set()
    for index, source in enumerate(drafts):
        sha = source["source_sha256"]
        if source_hashes[source["n"]] != sha or sha in seen_hashes:
            raise ValueError("Authorized file fingerprint changed or duplicate appeared")
        seen_hashes.add(sha)
        pdf = (STAGE / source["local_pdf"]).resolve()
        if not pdf.is_relative_to((STAGE / "pdfs").resolve()):
            raise ValueError("Source outside local staging")
        content = pdf.read_bytes()
        if not content.startswith(b"%PDF-") or len(content) != source["source_file_size"] or digest(content) != sha:
            raise ValueError("Staged PDF changed")
        original = Path(authorization["source_root"]) / source["source_filename"]
        if digest(original.read_bytes()) != sha:
            raise ValueError("Original source PDF changed")
        if source["rendered_pages"] != source["page_count"]:
            raise ValueError("Rendering incomplete")
        if source["category"] not in ("音乐剧选段", "歌剧总谱") or source["language"] not in ("英语", "汉语"):
            raise ValueError("Metadata outside this bounded publication")
        existing = existing_ids.get(source["public_id"])
        if existing and existing.get("import_batch_id") != BATCH_ID:
            raise ValueError("Public identifier already belongs to another record")
        if not existing and sha in existing_hashes:
            raise ValueError("Content already exists in the catalog; refresh deduplication")
        filename = f'{source["category"]}/{source["public_id"]}.pdf'
        target = ROOT / "scores" / filename
        item = existing or {
            "id": next_id - index, "public_id": source["public_id"],
            **{key: source.get(key, "") for key in FIELDS},
            "voice_count": source.get("voice_count", ""),
            "description": description_for(source), "filename": filename,
            "date": date, "has_lyrics": False, "import_batch_id": BATCH_ID,
        }
        if target.exists() and (not existing or digest(target.read_bytes()) != sha):
            raise ValueError("Refusing to overwrite a conflicting local score")
        if existing and any(existing.get(k) != source.get(k, "") for k in FIELDS):
            raise ValueError("Published metadata changed; no automatic overwrite")
        plans.append({"source": pdf, "target": target, "item": copy.deepcopy(item), "sha256": sha,
                      "page_count": source["page_count"], "source_number": source["n"], "exists": bool(existing)})
    present = sum(p["exists"] for p in plans)
    if present not in (0, len(plans)):
        raise ValueError("Partial publication requires recovery")
    matching_logs = [r for r in logs if r.get("batch_id") == BATCH_ID]
    if len(matching_logs) != (1 if present else 0):
        raise ValueError("Batch log/catalog mismatch")
    return {"plans": plans, "catalog": catalog, "logs": logs, "authorization": authorization,
            "already_published": bool(present)}


def public_verify(entry):
    request = Request(PUBLIC_ORIGIN + "/" + entry.storage_key,
                      headers={"User-Agent": "MaoTongMusic-LocalImport/1.0", "Accept": "application/pdf"})
    with urlopen(request, timeout=45) as response:
        content = response.read()
        if response.status != 200 or len(content) != entry.file_size or digest(content) != entry.sha256:
            raise ValueError("Public PDF fingerprint mismatch")
    return entry.public_id


def publish():
    from dotenv import load_dotenv
    from submission_store import sync_catalog
    load_dotenv(ROOT / ".env")
    plan = prepare()
    if plan["already_published"]:
        print("The complete batch is already in the catalog; no writes made.", flush=True)
        return
    if read_json(ROOT / "site-config.json")["scoreStorage"]["baseUrl"].rstrip("/") != PUBLIC_ORIGIN:
        raise ValueError("Public storage origin changed")
    backup = ROOT / "backup/import_publications" / f"{BATCH_ID}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    backup.mkdir(parents=True, exist_ok=False)
    names = ("data.json", "logs.json", "storage-manifest.json")
    snapshots = {name: (ROOT / name).read_bytes() for name in names}
    for name, data in snapshots.items():
        (backup / name).write_bytes(data)
    for name in ("draft_catalog.json", "user_decision.json", "publication_authorization.json"):
        shutil.copyfile(STAGE / name, backup / name)
    db_path = (ROOT / os.environ.get("SUBMISSIONS_DB", "submissions.db")).resolve()
    if not db_path.is_relative_to(ROOT) or not db_path.is_file():
        raise ValueError("Expected existing workspace database")
    with sqlite3.connect(db_path) as db, sqlite3.connect(backup / "submissions.db") as db_backup:
        db.backup(db_backup)
        submission_fingerprint = digest(json.dumps(db.execute("SELECT * FROM submissions ORDER BY id").fetchall(), ensure_ascii=False).encode("utf-8"))
    entries = [storage.manifest_entry_for(p["source"], public_id=p["item"]["public_id"],
               catalog_filename=p["item"]["filename"], sha256=p["sha256"]) for p in plan["plans"]]
    target = S3Target(**vars(storage._configuration(force=True)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        states = list(pool.map(target.inspect, entries))
    if any(state.status == "different" for state in states):
        raise ValueError("Conflicting remote object; nothing overwritten")
    receipt = {"batch_id": BATCH_ID, "authorized_count": 26, "rights_review_status": "deferred_by_user",
               "rights_confirmed": False, "backup_directory": str(backup.relative_to(ROOT)),
               "storage_verified_count": 0, "public_pdf_verified_count": 0, "local_catalog_count": 0,
               "website_published_count": 0, "website_status": "uploading",
               "files": [{"public_id": e.public_id, "storage_key": e.storage_key, "sha256": e.sha256,
                          "filename": p["item"]["filename"], "id": p["item"]["id"], "title": p["item"]["title"]}
                         for p, e in zip(plan["plans"], entries)]}
    atomic_bytes(STAGE / "publication.json", json_bytes(receipt))
    print("Uploading the 26 requested PDFs and verifying R2 metadata...", flush=True)
    result = storage.publish_entries(entries, force=True, workers=4)
    if not result.enabled:
        raise ValueError("Storage publishing is not configured")
    receipt.update(storage_verified_count=len(entries), website_status="verifying_public_pdfs")
    atomic_bytes(STAGE / "publication.json", json_bytes(receipt))
    print(result.detail, flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        verified = list(pool.map(public_verify, entries))
    receipt["public_pdf_verified_count"] = len(verified)
    receipt["website_status"] = "preparing_catalog"
    atomic_bytes(STAGE / "publication.json", json_bytes(receipt))
    print(f"Verified all {len(verified)} public PDF byte fingerprints.", flush=True)
    if any((ROOT / name).read_bytes() != content for name, content in snapshots.items()):
        raise ValueError("Catalog changed during upload; refusing concurrent overwrite")
    if any(p["target"].exists() for p in plan["plans"]):
        raise ValueError("Score destination appeared during upload")
    for p, entry in zip(plan["plans"], entries):
        storage.apply_storage_metadata(p["item"], entry)
    items = [p["item"] for p in plan["plans"]]
    log = {"date": denver_now().strftime("%Y-%m-%d %H:%M"),
           "type": "add", "msg": LOG_MESSAGE, "batch_id": BATCH_ID, "count": len(items)}
    candidate_manifest = backup / "storage-manifest.candidate.json"
    candidate_manifest.write_bytes(snapshots["storage-manifest.json"])
    storage.update_manifest_entries(entries, candidate_manifest)
    outputs = {"data.json": prepend_json(snapshots["data.json"], items),
               "logs.json": prepend_json(snapshots["logs.json"], [log]),
               "storage-manifest.json": candidate_manifest.read_bytes()}
    copied, written = [], []
    try:
        for p in plan["plans"]:
            p["target"].parent.mkdir(parents=True, exist_ok=True)
            with p["source"].open("rb") as source, p["target"].open("xb") as output:
                shutil.copyfileobj(source, output)
            copied.append(p)
            if digest(p["target"].read_bytes()) != p["sha256"]:
                raise ValueError("Local PDF copy mismatch")
        for name, content in outputs.items():
            if (ROOT / name).read_bytes() != snapshots[name]:
                raise ValueError("Concurrent catalog edit")
            atomic_bytes(ROOT / name, content)
            written.append(name)
        sync_catalog(items + plan["catalog"], db_path)
        with sqlite3.connect(db_path) as db:
            after = digest(json.dumps(db.execute("SELECT * FROM submissions ORDER BY id").fetchall(), ensure_ascii=False).encode("utf-8"))
            if after != submission_fingerprint:
                raise ValueError("Original submissions changed")
            if db.execute("SELECT COUNT(*) FROM catalog_items WHERE is_current=1").fetchone()[0] != len(items) + len(plan["catalog"]):
                raise ValueError("Database mirror count mismatch")
    except Exception:
        for name in written:
            if (ROOT / name).read_bytes() != outputs[name]:
                raise RuntimeError("Concurrent edit during rollback; use the saved backup")
            atomic_bytes(ROOT / name, snapshots[name])
        sync_catalog(plan["catalog"], db_path)
        for p in copied:
            if p["target"].exists() and digest(p["target"].read_bytes()) == p["sha256"]:
                recovery = backup / "recovered_scores" / p["target"].name
                recovery.parent.mkdir(exist_ok=True)
                if recovery.exists():
                    raise RuntimeError("Recovery destination already exists")
                p["target"].rename(recovery)
        raise
    receipt.update(local_catalog_count=len(items), website_status="awaiting_deployment",
                   catalog_updated_at=datetime.now(timezone.utc).isoformat(),
                   catalog_total=len(items) + len(plan["catalog"]), homepage_log_count=1)
    atomic_bytes(STAGE / "publication.json", json_bytes(receipt))
    atomic_bytes(STAGE / "publication_items.json", json_bytes(items))
    print(json.dumps({k: receipt[k] for k in ("storage_verified_count", "public_pdf_verified_count", "local_catalog_count", "catalog_total", "website_status")}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.execute:
        publish()
    else:
        plan = prepare()
        preview = {"batch_id": BATCH_ID, "count": len(plan["plans"]), "page_count": 521,
                   "already_published": plan["already_published"], "rights_review_status": "deferred_by_user",
                   "rights_confirmed": False, "files": [{"title": p["item"]["title"], "category": p["item"]["category"],
                    "filename": p["item"]["filename"], "sha256": p["sha256"]} for p in plan["plans"]]}
        atomic_bytes(STAGE / "publication_preview.json", json_bytes(preview))
        print(json.dumps({k: v for k, v in preview.items() if k != "files"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
