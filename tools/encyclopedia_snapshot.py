"""Check the public encyclopedia artifact without editorial data or third-party packages."""

import json
from pathlib import Path


EMPTY_SNAPSHOT = {"schema_version": 1, "entries": []}
LISTING_FIELDS = {"id", "type", "title_zh", "title_en", "category_ids", "status"}
DETAIL_FIELDS = {
    "slug", "title_original", "aliases", "summary", "tags", "author", "reviewer", "created_at",
    "updated_at", "published_at", "revision", "references", "relations", "reverse_relations",
    "resources", "body_html", "toc",
}


def validate_snapshot(snapshot, category_ids):
    if (not isinstance(snapshot, dict) or snapshot.keys() != EMPTY_SNAPSHOT.keys()
            or snapshot["schema_version"] != 1 or not isinstance(snapshot["entries"], list)):
        raise ValueError("百科公开快照格式无效")
    seen = set()
    published = set()
    for entry in snapshot["entries"]:
        if not isinstance(entry, dict) or not LISTING_FIELDS <= entry.keys():
            raise ValueError("公开目录缺少必要字段")
        if (not isinstance(entry["id"], str) or entry["id"] in seen
                or not isinstance(entry["category_ids"], list)
                or not set(entry["category_ids"]) <= category_ids):
            raise ValueError("公开目录含重复 ID 或无效分类")
        seen.add(entry["id"])
        if entry["status"] == "published":
            if (entry.keys() != LISTING_FIELDS | DETAIL_FIELDS or not entry["reviewer"]
                    or not entry["published_at"] or not entry["body_html"]):
                raise ValueError("公开正文缺少审核或发布信息")
            published.add(entry["id"])
        elif (entry["status"] not in {"planned", "researching", "draft", "review"}
              or entry.keys() != LISTING_FIELDS):
            raise ValueError("待建设词条仅可导出目录字段")
    for entry in snapshot["entries"]:
        if entry["id"] in published:
            for edge in entry["relations"] + entry["reverse_relations"]:
                if edge["entry_id"] not in published:
                    raise ValueError("公开关系指向未发布词条")


def validate_public_directory(directory):
    directory = Path(directory)
    categories = json.loads((directory / "categories.json").read_text(encoding="utf-8-sig"))
    category_ids = {category["id"] for category in categories["categories"]}
    snapshot = json.loads((directory / "entries.json").read_text(encoding="utf-8-sig"))
    validate_snapshot(snapshot, category_ids)
