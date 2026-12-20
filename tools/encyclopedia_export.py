"""Export the approved view of the encyclopedia to a static JSON asset."""

import json
import os
import re
import tempfile
from pathlib import Path

from .encyclopedia_markdown import render_markdown
from .encyclopedia_snapshot import EMPTY_SNAPSHOT, LISTING_FIELDS, validate_snapshot
from .encyclopedia_store import RELATION_LABELS, EncyclopediaError, encoded


def catalog_urls(catalog):
    if catalog is None:
        return {}
    if (not isinstance(catalog, dict) or not isinstance(catalog.get("scores"), list)
            or not isinstance(catalog.get("literature"), dict)
            or not isinstance(catalog["literature"].get("documents"), list)):
        raise EncyclopediaError("目录快照须包含 scores 和 literature.documents")
    urls = {}
    for kind, rows, key, route in (
        ("score", catalog["scores"], "public_id", "../index.html?score={}"),
        ("literature", catalog["literature"]["documents"], "id", "../literature.html?document={}#literatureResults"),
    ):
        for row in rows:
            if not isinstance(row, dict):
                raise EncyclopediaError("目录快照含无效记录")
            identifier = row.get(key)
            if isinstance(identifier, str) and re.fullmatch(r"[0-9a-f-]{36}", identifier):
                urls[kind, identifier] = route.format(identifier)
    return urls


def snapshot(store, catalog=None):
    urls = catalog_urls(catalog)
    source_revisions = {}
    entries = {}
    with store.database() as db:
        for row in db.execute("SELECT * FROM entries ORDER BY id"):
            approved = row["published_revision"]
            number = approved or row["listed_revision"]
            if number is None:
                continue
            identifier = row["id"]
            _, version, source = store.record(db, identifier, number)
            entry = {key: source[key] for key in LISTING_FIELDS - {"status"}}
            entries[identifier] = entry
            entry["status"] = "published" if approved else row["status"]
            if approved is None:
                continue
            if not version["reviewed_at"] or not version["reviewer"]:
                raise EncyclopediaError("已发布修订缺少审核记录")
            source_revisions[identifier] = source
            if "composer" in source:
                entry["composer"] = source["composer"]
            html, toc = render_markdown(source["body"])
            entry.update({key: source[key] for key in ("slug", "title_original", "aliases", "summary", "tags", "author")})
            entry.update({
                "body_html": html, "toc": toc, "reviewer": version["reviewer"], "revision": number,
                "created_at": row["created_at"], "updated_at": version["updated_at"], "published_at": row["published_at"],
                "relations": [], "reverse_relations": [],
                "resources": [resource_view(resource, urls) for resource in source["resources"]],
            })
        bibliography = {row["id"]: json.loads(row["data"]) for row in db.execute("SELECT * FROM bibliography")}

    for identifier, source in source_revisions.items():
        for edge in source["relations"]:
            target = edge["target_id"]
            if target not in source_revisions:
                continue
            kind = edge["relation_type"]
            shared = {key: edge[key] for key in ("relation_type", "description", "reference_ids")}
            forward, reverse = RELATION_LABELS[kind]
            entries[identifier]["relations"].append({
                **shared, "entry_id": target, "title_zh": entries[target]["title_zh"], "label": forward,
            })
            entries[target]["reverse_relations"].append({
                **shared, "entry_id": identifier, "title_zh": entries[identifier]["title_zh"], "label": reverse,
            })

    for identifier, source in source_revisions.items():
        entry = entries[identifier]
        citations = {(item["id"], item["page"]): None for item in source["references"]}
        explicit = {ref for ref, _ in citations}
        for edge in entry["relations"] + entry["reverse_relations"]:
            for ref in edge["reference_ids"]:
                if ref not in explicit:
                    citations[ref, ""] = None
        entry["references"] = []
        for ref, page in citations:
            record = {**bibliography[ref], "locator": page}
            url = urls.get(("literature", record.pop("literature_id", None)))
            if url:
                record["catalog_url"] = url
            entry["references"].append(record)

    result = {**EMPTY_SNAPSHOT, "entries": list(entries.values())}
    validate_snapshot(result, store.categories)
    return result


def resource_view(resource, urls):
    result = {key: resource[key] for key in ("type", "title")}
    url = resource.get("url") or urls.get((resource["type"], resource.get("target_id")))
    if url:
        result["url"] = url
    return result


def write_snapshot(path, data):
    path = Path(path)
    payload = encoded(data).encode("utf-8")
    if len(payload) > 25 * 1024 * 1024:
        raise EncyclopediaError("百科公开快照超过 Pages 的单文件大小限制")
    filename = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
            filename = output.name
            output.write(payload)
        os.replace(filename, path)
    finally:
        if filename:
            Path(filename).unlink(missing_ok=True)
