"""Publish one frozen, explicitly authorized batch from the supplied full scores."""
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
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import score_storage as storage
from tools.publish_brahms_op116 import atomic_bytes, json_bytes, prepend_json
from tools.publish_local_musicals import denver_now, read_json, digest
from tools.sync_object_storage import S3Target
from validate_library import ALLOWED_CATEGORIES, CANONICAL_LANGUAGES, LANGUAGE_OPTIONAL_CATEGORIES

BASE = ROOT / 'output/local_sheetmusic/2026-10-29/full_scores'
PUBLIC_ORIGIN = 'https://scores.maotong.me'
STAGE = None
BATCH_ID = None
LOG_MESSAGE = None
FIELDS = ('title', 'work', 'category', 'sub_category', 'voice_types', 'tonality', 'language', 'composer')


def freeze(number):
    global STAGE, BATCH_ID, LOG_MESSAGE
    inventory = read_json(BASE / 'source_inventory.json')
    assert len(inventory) == 57 and len({r['sha256'] for r in inventory}) == 57
    eligible = [r for r in inventory if r['n'] != 53]
    assert len(eligible) == 56
    selected = eligible[(number - 1) * 10:number * 10]
    assert selected
    BATCH_ID = f'local-full-scores-20261029-batch{number:02d}'
    STAGE = BASE / 'batches' / f'{number:02d}'
    STAGE.mkdir(parents=True, exist_ok=True)
    authorization = read_json(BASE / 'publication_authorization.json')
    assert authorization['user_instruction'] == '调整完就自己上传'
    approved = {r['n']: r['sha256'] for r in authorization['files']}
    metadata = {r['n']: r for r in read_json(BASE / 'metadata.json')['entries']}
    drafts = []
    for row in selected:
        assert approved[row['n']] == row['sha256']
        detail = copy.deepcopy(metadata[row['n']])
        render = read_json(ROOT / f'tmp/pdfs/full-scores/{row["n"]:02d}/rendered.json')
        assert render['sha256'] == row['sha256'] and render['pages'] == row['page_count']
        detail.update(source_path=row['source_path'], source_relative_path=row['relative_path'],
                      source_sha256=row['sha256'], source_file_size=row['file_size'],
                      page_count=row['page_count'], rendered_pages=render['pages'],
                      public_id=str(uuid.uuid5(uuid.NAMESPACE_URL, 'maotongmusic:local-sheetmusic:sha256:' + row['sha256'])),
                      inspection_scope='all_pages_rendered_selected_headers_boundaries_and_noted_anomalies_visually_reviewed')
        for key in ('work', 'sub_category', 'tonality', 'voice_count'):
            detail.setdefault(key, '')
        drafts.append(detail)
    frozen = {'entries': drafts}
    frozen_path = STAGE / 'draft_catalog.json'
    if frozen_path.exists() and read_json(frozen_path) != frozen:
        raise ValueError('Frozen batch changed; review before replacing it')
    atomic_bytes(frozen_path, json_bytes(frozen))
    batch_auth = dict(authorization, batch_id=BATCH_ID, files=[{'n': r['n'], 'sha256': r['sha256']} for r in selected])
    atomic_bytes(STAGE / 'publication_authorization.json', json_bytes(batch_auth))
    atomic_bytes(STAGE / 'user_decision.json', json_bytes({'user_authorized_publication': True,
                 'public_publication_on_hold': False, 'user_instruction': '调整完就自己上传',
                 'rights_review_status': 'deferred_by_user', 'rights_confirmed': False}))
    titles = '、'.join(r['title'] for r in drafts[:4])
    LOG_MESSAGE = f'新增本地总谱与舞台乐谱{len(drafts)}份（{sum(r["page_count"] for r in drafts)}页），含{titles}等；已区分实际编制、语言及文件范围，按原PDF收录。'
    return drafts


def description_for(source):
    parts = [source['edition'].rstrip('；。'), f'PDF共{source["page_count"]}页', source['notes'].rstrip('；。')]
    if source.get('contents'):
        parts.append('文件定位：' + '；'.join(f'{r["title"]}：PDF{r["pdf_page"]}' for r in source['contents']))
    return '；'.join(p for p in parts if p) + '。'


def prepare():
    drafts = read_json(STAGE / 'draft_catalog.json')['entries']
    authorization = read_json(STAGE / 'publication_authorization.json')
    assert authorization['user_instruction'] == '调整完就自己上传' and authorization['batch_id'] == BATCH_ID
    assert {r['n'] for r in drafts} == {r['n'] for r in authorization['files']}
    assert 1 <= len(drafts) <= 10
    authorized = {r['n']: r['sha256'] for r in authorization['files']}
    catalog = read_json(ROOT / 'data.json')
    logs = read_json(ROOT / 'logs.json')
    manifest = read_json(ROOT / 'storage-manifest.json')
    by_id = {r['public_id']: r for r in catalog}
    hashes = {r['sha256'] for r in manifest['entries']}
    next_id = max(int(r['id']) for r in catalog) + len(drafts)
    plans = []
    for index, source in enumerate(drafts):
        original = Path(source['source_path']).resolve()
        assert original.is_relative_to(Path(authorization['source_root']).resolve())
        assert authorized[source['n']] == source['source_sha256']
        content = original.read_bytes()
        assert content.startswith(b'%PDF-') and len(content) == source['source_file_size']
        assert digest(content) == source['source_sha256']
        assert source['rendered_pages'] == source['page_count']
        assert source['category'] in ALLOWED_CATEGORIES
        assert source['language'] in CANONICAL_LANGUAGES or (not source['language'] and source['category'] in LANGUAGE_OPTIONAL_CATEGORIES)
        assert source['title'] and source['composer'] and source['voice_types']
        existing = by_id.get(source['public_id'])
        if existing:
            assert existing.get('import_batch_id') == BATCH_ID
        else:
            assert source['source_sha256'] not in hashes, 'Already present content; refresh deduplication'
        filename = f'{source["category"]}/{source["public_id"]}.pdf'
        item = existing or {'id': next_id - index, 'public_id': source['public_id'],
              **{key: source.get(key, '') for key in FIELDS}, 'voice_count': source.get('voice_count', ''),
              'description': description_for(source), 'filename': filename, 'date': denver_now().date().isoformat(),
              'has_lyrics': False, 'import_batch_id': BATCH_ID}
        target = (ROOT / 'scores' / filename).resolve()
        assert target.is_relative_to((ROOT / 'scores').resolve())
        if target.exists():
            assert existing and digest(target.read_bytes()) == source['source_sha256']
        plans.append({'source': original, 'target': target, 'item': copy.deepcopy(item),
                      'sha256': source['source_sha256'], 'page_count': source['page_count'], 'exists': bool(existing)})
    present = sum(p['exists'] for p in plans)
    assert present in (0, len(plans)), 'Partial publication requires recovery'
    assert len([r for r in logs if r.get('batch_id') == BATCH_ID]) == (1 if present else 0)
    return {'plans': plans, 'catalog': catalog, 'logs': logs, 'authorization': authorization, 'already_published': bool(present)}


def public_verify(entry):
    request = Request(PUBLIC_ORIGIN + '/' + entry.storage_key, headers={'User-Agent': 'MaoTongMusic-LocalImport/1.0'})
    hasher = hashlib.sha256()
    size = 0
    with urlopen(request, timeout=60) as response:
        assert response.status == 200
        for chunk in iter(lambda: response.read(1024 * 1024), b''):
            hasher.update(chunk)
            size += len(chunk)
    assert size == entry.file_size and hasher.hexdigest() == entry.sha256
    return entry.public_id


# The transaction below reuses the validated musical import procedure, with a bounded batch size.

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
    receipt = {"batch_id": BATCH_ID, "authorized_count": len(entries), "rights_review_status": "deferred_by_user",
               "rights_confirmed": False, "backup_directory": str(backup.relative_to(ROOT)),
               "storage_verified_count": 0, "public_pdf_verified_count": 0, "local_catalog_count": 0,
               "website_published_count": 0, "website_status": "uploading",
               "files": [{"public_id": e.public_id, "storage_key": e.storage_key, "sha256": e.sha256,
                          "filename": p["item"]["filename"], "id": p["item"]["id"], "title": p["item"]["title"]}
                         for p, e in zip(plan["plans"], entries)]}
    atomic_bytes(STAGE / "publication.json", json_bytes(receipt))
    print(f"Uploading {len(entries)} requested PDFs and verifying R2 metadata...", flush=True)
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
    parser.add_argument('--batch', type=int, choices=range(1, 7), required=True)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    drafts = freeze(args.batch)
    if args.execute:
        publish()
    else:
        plan = prepare()
        preview = {'batch_id': BATCH_ID, 'count': len(drafts), 'page_count': sum(r['page_count'] for r in drafts),
                   'already_published': plan['already_published'], 'files': [p['item'] for p in plan['plans']]}
        atomic_bytes(STAGE / 'publication_preview.json', json_bytes(preview))
        print(json.dumps({k:v for k,v in preview.items() if k != 'files'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
