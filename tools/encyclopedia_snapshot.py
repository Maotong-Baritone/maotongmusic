"""Check the public encyclopedia artifact without editorial data or third-party packages."""

import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit


EMPTY_SNAPSHOT = {"schema_version": 1, "entries": []}
LISTING_FIELDS = {"id", "type", "title_zh", "title_en", "category_ids", "status"}
DETAIL_FIELDS = {
    "slug", "title_original", "aliases", "summary", "tags", "author", "reviewer", "created_at",
    "updated_at", "published_at", "revision", "references", "relations", "reverse_relations",
    "resources", "body_html", "toc",
}


def validate_composer(profile, categories):
    """Only these editorial fields may travel with an approved composer revision."""
    ids = set()

    def check(ok):
        if not ok:
            raise ValueError("作曲家资料、目录标识、状态或关联无效")

    def record(item, required, optional=()):
        check(isinstance(item, dict) and set(required) <= item.keys() <= set(required) | set(optional))

    def string(value):
        check(isinstance(value, str) and 0 < len(value.strip()) <= 2000)

    def key(value):
        string(value)
        check(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", value))
        check(value not in ids)
        ids.add(value)

    def series(value):
        check(isinstance(value, list))
        return value

    def dates(row):
        for field in years:
            value = row.get(field)
            check(value is None or (type(value) is int and 0 < value < 10000))

    record(profile, ["key", "facts", "timeline", "people", "collections"], ["repertoire_id"])
    if "repertoire_id" in profile:
        string(profile["repertoire_id"])
        check(re.fullmatch(r"composer-\d+", profile["repertoire_id"]))
    key(profile["key"])
    for field in ("facts", "timeline"):
        for pair in series(profile[field]):
            check(isinstance(pair, list) and len(pair) == 2)
            for value in pair:
                string(value)
    for person in series(profile["people"]):
        record(person, ["key", "name_zh", "name_original", "relationship"], ["catalog"])
        key(person["key"])
        for field in ("name_zh", "name_original", "relationship"):
            string(person[field])
        check(type(person.get("catalog", False)) is bool)
    def repertoire_link(row):
        if "repertoire_id" in row:
            string(row["repertoire_id"])
            check(re.fullmatch(r"rep-\d+", row["repertoire_id"]))

    years = {"composition_year", "publication_year", "premiere_year", "imprint_year"}
    for book in series(profile["collections"]):
        record(book, ["id", "title_zh", "title_original", "note", "sections"], years | {"repertoire_id"})
        key(book["id"])
        repertoire_link(book)
        dates(book)
        for field in ("title_zh", "title_original", "note"):
            string(book[field])
        for section in series(book["sections"]):
            record(section, ["id", "label", "works"], ["links"])
            key(section["id"])
            string(section["label"])
            for work in series(section["works"]):
                record(work, ["id", "title_original", "title_zh", "status", "translation_status"],
                       years | {"number", "note", "aliases", "category_ids", "tags", "score_ids", "related_ids", "repertoire_id"})
                key(work["id"])
                repertoire_link(work)
                dates(work)
                string(work["title_original"])
                if work["title_zh"] is not None:
                    string(work["title_zh"])
                check(work["status"] in ("extant", "partial", "lost", "uncertain", "misattributed",
                                          "excluded", "manuscript", "arrangement", "example"))
                check(work["translation_status"] in ("reference", "legacy", "provisional", "pending"))
                for field in ("number", "note"):
                    if field in work:
                        string(work[field])
                for field in ("aliases", "tags", "category_ids", "score_ids", "related_ids"):
                    for value in series(work.get(field, [])):
                        string(value)
                check(set(work.get("category_ids", [])) <= categories)
                for value in work.get("score_ids", []):
                    check(re.fullmatch(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", value))
    works = {w["id"] for b in profile["collections"] for s in b["sections"] for w in s["works"]}
    people = {p["key"] for p in profile["people"]}
    for book in profile["collections"]:
        for section in book["sections"]:
            links = series(section.get("links", []))
            check(all(isinstance(link, str) and link in works for link in links))
            check(len(set(links)) == len(links))
            for work in section["works"]:
                targets = set(work.get("related_ids", []))
                check(work["id"] not in targets and targets <= works | people)


def validate_category_sources(sources, identifier):
    if not isinstance(sources, list) or not sources:
        raise ValueError(f"分类依据必须是非空列表 {identifier}")
    for source in sources:
        if not isinstance(source, dict) or source.keys() != {"citation", "url"}:
            raise ValueError(f"分类依据缺少引文或链接 {identifier}")
        citation, url = source["citation"], source["url"]
        if not isinstance(citation, str) or not citation.strip():
            raise ValueError(f"分类依据引文为空 {identifier}")
        if (not isinstance(url, str) or not url.startswith("https://")
                or any(character.isspace() or character == "\\" for character in url)):
            raise ValueError(f"分类依据必须使用有效的 HTTPS 链接 {identifier}")
        try:
            parsed = urlsplit(url)
        except ValueError as error:
            raise ValueError(f"分类依据必须使用有效的 HTTPS 链接 {identifier}") from error
        if not parsed.hostname or parsed.username is not None or parsed.password is not None:
            raise ValueError(f"分类依据必须使用有效的 HTTPS 链接 {identifier}")


def validate_category_rows(rows):
    """Return canonical category IDs and validate the browsing tree."""
    index = {}
    for row in rows:
        identifier = row.get("id") if isinstance(row, dict) else None
        if not isinstance(identifier, str) or not identifier.strip() or identifier in index:
            raise ValueError("分类目录有无效或重复 ID")
        index[identifier] = row

    categories = {identifier for identifier, row in index.items() if "target_id" not in row}
    children = defaultdict(set)
    references = set()
    for identifier, row in index.items():
        parent = row.get("parent_id")
        if parent is not None and (not isinstance(parent, str) or parent not in categories):
            raise ValueError(f"分类父级不存在或为引用入口 {identifier}")
        if "sources" in row:
            validate_category_sources(row["sources"], identifier)
        if identifier in categories:
            children[parent].add(identifier)
            continue

        target = row["target_id"]
        if parent is None or not isinstance(target, str) or target not in categories:
            raise ValueError(f"引用必须指向实际分类 {identifier}")
        if row.keys() - {"id", "parent_id", "target_id", "sort_order", "name_zh", "name_en", "description", "sources"}:
            raise ValueError(f"引用只能包含导航字段 {identifier}")
        if type(row.get("sort_order")) is not int or row["sort_order"] < 1:
            raise ValueError(f"引用排序无效 {identifier}")
        for field in ("name_zh", "name_en", "description"):
            if field in row and (not isinstance(row[field], str) or not row[field].strip()):
                raise ValueError(f"引用显示字段无效 {identifier}")
        if (parent, target) in references or index[target].get("parent_id") == parent:
            raise ValueError(f"同一目录存在重复引用 {identifier}")
        references.add((parent, target))
        children[parent].add(target)

    visiting = set()
    visited = set()

    def visit(identifier):
        if identifier in visiting:
            raise ValueError(f"分类或引用产生循环 {identifier}")
        if identifier in visited:
            return
        visiting.add(identifier)
        for child in children.get(identifier, ()):
            visit(child)
        visiting.remove(identifier)
        visited.add(identifier)

    for identifier in categories:
        visit(identifier)
    return categories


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
            extra = set()
            if entry["type"] == "composer" and "composer" in entry:
                validate_composer(entry["composer"], category_ids)
                extra.add("composer")
            if (entry.keys() != LISTING_FIELDS | DETAIL_FIELDS | extra or not entry["reviewer"]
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


def validate_work_index(data):
    """Validate public work identities and explicit score links, never editorial content."""
    if (not isinstance(data, dict) or data.keys() != {"schema_version", "works"}
            or data["schema_version"] != 1 or not isinstance(data["works"], list)):
        raise ValueError("作品索引格式无效")
    fields = {"id", "composer_id", "title_zh", "title_original", "aliases", "kind", "sources", "scores"}
    allowed = fields | {"catalog_number", "premiere_year", "parent_id", "sequence"}
    roles = {"opera": ("complete", "excerpt"), "song-cycle": ("complete", "excerpt"), "song": ("standalone",)}
    index = {}
    positions = set()
    standalone_ids = set()
    for work in data["works"]:
        if not isinstance(work, dict) or not fields <= work.keys() <= allowed:
            raise ValueError("作品索引只能包含公开身份及关联字段")
        key = work["id"]
        if not isinstance(key, str) or not re.fullmatch(r"work-[0-9]+", key) or key in index:
            raise ValueError("无效或重复的作品 ID")
        index[key] = work
        if (not isinstance(work["aliases"], list)
                or not all(isinstance(s, str) and s.strip() for s in [
                    work["composer_id"], work["title_zh"], work["title_original"], *work["aliases"],
                    work.get("catalog_number", "-"), work["kind"]])
                or work["kind"] not in roles or type(work.get("premiere_year", 0)) is not int):
            raise ValueError(f"作品身份字段无效 {key}")
        validate_category_sources(work["sources"], key)
        if not isinstance(work["scores"], list):
            raise ValueError(f"乐谱关联格式无效 {key}")
        seen = set()
        for score in work["scores"]:
            if (not isinstance(score, dict)
                    or not {"public_id", "role"} <= score.keys() <= {"public_id", "role", "edition_note"}
                    or score["role"] not in roles[work["kind"]]
                    or not isinstance(score["public_id"], str)
                    or not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", score["public_id"])
                    or score["public_id"] in seen):
                raise ValueError(f"乐谱关联无效或重复 {key}")
            seen.add(score["public_id"])
            if "edition_note" in score:
                note = score["edition_note"]
                if not isinstance(note, str) or not note.strip():
                    raise ValueError(f"谱件版本说明无效 {key}")
            if score["role"] == "standalone":
                if score["public_id"] in standalone_ids:
                    raise ValueError(f"单曲谱重复关联至不同作品 {key}")
                standalone_ids.add(score["public_id"])

    for key, work in index.items():
        if "parent_id" not in work and "sequence" not in work:
            continue
        parent_id, position = work.get("parent_id"), work.get("sequence")
        parent = index.get(parent_id) if isinstance(parent_id, str) else None
        # The pilot supports songs within cycles only. This also excludes cycles in the links.
        if (not parent or parent["kind"] != "song-cycle" or work["kind"] != "song"
                or parent["composer_id"] != work["composer_id"] or type(position) is not int
                or position < 1 or (parent_id, position) in positions):
            raise ValueError(f"套曲父级或曲序无效 {key}")
        positions.add((parent_id, position))


def validate_public_directory(directory):
    directory = Path(directory)
    categories = json.loads((directory / "categories.json").read_text(encoding="utf-8-sig"))
    category_ids = validate_category_rows(categories["categories"])
    snapshot = json.loads((directory / "entries.json").read_text(encoding="utf-8-sig"))
    validate_snapshot(snapshot, category_ids)
    validate_work_index(json.loads((directory / "works.json").read_text(encoding="utf-8-sig")))
