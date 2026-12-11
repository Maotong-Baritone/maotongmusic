"""Verify the published musical batch on the established public website."""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "output/local_sheetmusic/2026-10-29/musicals"
SITE = "https://maotong.me/maotongmusic/"
API = "https://api.github.com/repos/Maotong-Baritone/maotongmusic/"


def fetch_json(url):
    request = Request(url, headers={"User-Agent": "MaoTongMusic-PublicationVerification/1.0", "Accept": "application/json", "Cache-Control": "no-cache"})
    with urlopen(request, timeout=35) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--finalize", action="store_true")
    args = parser.parse_args()
    receipt = json.loads((STAGE / "publication.json").read_text(encoding="utf-8"))
    commit = receipt["deployment_commit"]
    local_catalog = json.loads((ROOT / "data.json").read_text(encoding="utf-8"))
    local_logs = json.loads((ROOT / "logs.json").read_text(encoding="utf-8"))
    bust = "?batch=" + commit[:12]
    tasks = {
        "catalog": SITE + "data.json" + bust,
        "logs": SITE + "logs.json" + bust,
        "runs": API + "actions/runs?head_sha=" + commit + "&per_page=5",
        "deployments": API + "deployments?sha=" + commit + "&per_page=5",
        "secondary_catalog": "https://maotongmusic.pages.dev/data.json" + bust,
    }
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(fetch_json, url): name for name, url in tasks.items()}
        for future, name in futures.items():
            try:
                results[name] = future.result()
            except Exception as exc:
                results[name] = {"fetch_error": type(exc).__name__}
    catalog_match = results["catalog"] == local_catalog
    log_match = results["logs"] == local_logs
    runs = results["runs"].get("workflow_runs", [])
    workflows = [{k: r.get(k) for k in ("id", "name", "status", "conclusion", "html_url")} for r in runs]
    deployment_rows = results["deployments"] if isinstance(results["deployments"], list) else []
    deployments = []
    for row in deployment_rows:
        states = fetch_json(row["statuses_url"])
        deployments.append({"id": row["id"], "environment": row["environment"], "sha": row["sha"],
                            "state": states[0]["state"] if states else None,
                            "environment_url": states[0].get("environment_url") if states else None})
    snapshot = {"checked_at": datetime.now(timezone.utc).isoformat(), "deployment_commit": commit,
                "catalog_matches": catalog_match, "homepage_logs_match": log_match,
                "online_catalog_count": len(results["catalog"]) if isinstance(results["catalog"], list) else None,
                "online_batch_count": sum(r.get("import_batch_id") == receipt["batch_id"] for r in results["catalog"]) if isinstance(results["catalog"], list) else 0,
                "secondary_catalog_matches": results["secondary_catalog"] == local_catalog,
                "secondary_catalog_count": len(results["secondary_catalog"]) if isinstance(results["secondary_catalog"], list) else None,
                "workflows": workflows, "deployments": deployments}
    (STAGE / "deployment_check.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.finalize:
        if not catalog_match or not log_match or snapshot["online_batch_count"] != 26:
            raise RuntimeError("Public website is not yet identical to the reviewed catalog")
        if not any(d["state"] == "success" and d["sha"] == commit for d in deployments):
            raise RuntimeError("Successful deployment for the intended commit not yet confirmed")
        receipt.update(website_status="verified_live", website_published_count=26,
                       website_verified_at=snapshot["checked_at"], deployment_verification=snapshot)
        (STAGE / "publication.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(snapshot, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
