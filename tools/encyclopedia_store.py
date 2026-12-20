"""Private editorial records and immutable, explicitly approved revisions."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from .encyclopedia_markdown import render_markdown, web_url
from .encyclopedia_snapshot import validate_category_rows, validate_composer


ENTRY_TYPES = {"period", "style", "composer", "technique", "genre", "aesthetics", "work", "study"}
DRAFT_STATES = {"planned", "researching", "draft"}
STATES = DRAFT_STATES | {"review", "published", "revision"}
RELATION_LABELS = {
    "related_to": ("相关", "相关"),
    "belongs_to": ("属于", "包含"),
    "influenced": ("影响", "受其影响"),
    "developed_from": ("发展自", "发展为"),
    "uses": ("运用", "被其运用"),
    "composed": ("创作", "由其创作"),
    "exemplifies": ("代表实例", "有此代表实例"),
    "part_of": ("组成部分", "包含此部分"),
    "compared_with": ("比较与对照", "比较与对照"),
    "revives": ("复兴", "由其复兴"),
}
SYMMETRIC_RELATIONS = {"related_to", "compared_with"}
REFERENCE_TYPES = {
    "book", "chapter", "article-journal", "thesis", "entry-encyclopedia",
    "musical_score", "manuscript", "personal_communication", "webpage", "song", "motion_picture",
}
ENTRY_TEXT = ("title_zh", "title_en", "title_original", "summary", "author")
MANAGED_FIELDS = {"reviewer", "created_at", "updated_at", "published_at"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    id TEXT PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    head INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('planned','researching','draft','review','published','revision')),
    created_at TEXT NOT NULL,
    listed_revision INTEGER,
    published_revision INTEGER,
    published_at TEXT
);
CREATE TABLE IF NOT EXISTS revisions (
    entry_id TEXT NOT NULL REFERENCES entries(id),
    number INTEGER NOT NULL,
    data TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    reviewer TEXT,
    reviewed_at TEXT,
    PRIMARY KEY (entry_id, number)
);
CREATE TABLE IF NOT EXISTS bibliography (
    id TEXT PRIMARY KEY,
    data TEXT NOT NULL
);
"""


class EncyclopediaError(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def encoded(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def read_json(path):
    def unique_object(pairs):
        item = {}
        for key, value in pairs:
            if key in item:
                raise EncyclopediaError(f"JSON 含重复字段 {key}")
            item[key] = value
        return item

    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def fields(value, allowed, label):
    if not isinstance(value, dict):
        raise EncyclopediaError(f"{label}应为对象")
    unknown = value.keys() - set(allowed)
    if unknown:
        raise EncyclopediaError(f"{label}含未知字段 {', '.join(sorted(unknown))}")
    return value


def text(value, label, *, required=False, limit=1500):
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit:
        raise EncyclopediaError(f"{label}须为有效文本，最多 {limit} 字符")
    return value.strip()


def array(value, label):
    if not isinstance(value, list):
        raise EncyclopediaError(f"{label}应为数组")
    return value


def strings(value, label):
    result = [text(item, label, required=True) for item in array(value, label)]
    if len(set(result)) != len(result):
        raise EncyclopediaError(f"{label}含重复值")
    return result


def uuid_text(value, label):
    value = text(value, label, required=True, limit=36)
    try:
        if str(UUID(value)) == value:
            return value
    except ValueError:
        pass
    raise EncyclopediaError(f"{label}须为标准 UUID")


def choice(value, choices, label):
    value = text(value, label, required=True)
    if value not in choices:
        raise EncyclopediaError(f"{label}无效 {value}")
    return value


def load_categories(path):
    value = read_json(path)
    rows = array(value.get("categories"), "分类目录")
    try:
        return validate_category_rows(rows)
    except ValueError as exc:
        raise EncyclopediaError(str(exc)) from exc


def normalize_reference(record):
    plain = ("publisher", "container-title", "volume", "issue", "page", "DOI", "URL")
    fields(record, {"id", "type", "title", "author", "editor", "issued", "year", "literature_id", *plain}, "参考文献")
    identifier = text(record.get("id"), "参考文献 ID", required=True, limit=120)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]*", identifier):
        raise EncyclopediaError(f"无效的参考文献 ID {identifier}")
    result = {"id": identifier, "type": choice(record.get("type"), REFERENCE_TYPES, "文献类型"),
              "title": text(record.get("title"), "文献标题", required=True)}
    for key in plain:
        value = text(record.get(key), key, limit=2048)
        if value:
            result[key] = value
    if "URL" in result and not web_url(result["URL"]):
        raise EncyclopediaError("参考文献 URL 须为 HTTP 或 HTTPS")
    for role in ("author", "editor"):
        people = []
        for person in array(record.get(role, []), role):
            fields(person, {"family", "given", "literal"}, role)
            name = {key: text(value, role, required=True) for key, value in person.items()}
            if not name or ("literal" in name and len(name) != 1):
                raise EncyclopediaError("CSL 姓名使用 literal 或 family/given")
            people.append(name)
        if people:
            result[role] = people
    date = record.get("issued")
    if record.get("year") is not None:
        if date is not None:
            raise EncyclopediaError("文献日期请使用 issued 或 year 其中一种")
        date = {"date-parts": [[record["year"]]]}
    if date is not None:
        fields(date, {"date-parts"}, "issued")
        parts = array(date.get("date-parts"), "date-parts")
        if not 1 <= len(parts) <= 2 or any(
            not isinstance(part, list) or not 1 <= len(part) <= 3 or any(type(n) is not int for n in part)
            for part in parts
        ):
            raise EncyclopediaError("issued.date-parts 须为 CSL 数字日期")
        result["issued"] = date
    if record.get("literature_id"):
        result["literature_id"] = uuid_text(record["literature_id"], "馆藏文献 ID")
    return result


def relation_key(relation):
    ends = (relation["source_id"], relation["target_id"])
    kind = relation["relation_type"]
    return (kind, *(sorted(ends) if kind in SYMMETRIC_RELATIONS else ends))


def normalize_entry(record, categories, entry_ids, reference_ids):
    fields(record, {"id", "slug", "type", "aliases", "category_ids", "tags", "status", "revision",
                    "references", "relations", "resources", "body", "composer", *ENTRY_TEXT, *MANAGED_FIELDS}, "词条")
    if any(record.get(key) is not None for key in MANAGED_FIELDS):
        raise EncyclopediaError("审核人和时间由管理命令记录")
    identifier = uuid_text(record.get("id"), "词条 ID")
    slug = text(record.get("slug"), "slug", required=True, limit=120)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise EncyclopediaError("slug 须为小写字母、数字和连字符")
    entry = {"id": identifier, "slug": slug, "type": choice(record.get("type"), ENTRY_TYPES, "词条类型")}
    entry.update({key: text(record.get(key), key, required=key == "title_zh") for key in ENTRY_TEXT})
    for key in ("aliases", "category_ids", "tags"):
        entry[key] = strings(record.get(key, []), key)
    missing = set(entry["category_ids"]) - categories
    if missing:
        raise EncyclopediaError(f"分类不存在 {', '.join(sorted(missing))}")
    body = record.get("body")
    if body is not None and (not isinstance(body, str) or len(body) > 200_000):
        raise EncyclopediaError("Markdown 正文须为文本，最多 200000 字符")
    entry["body"] = body or ""
    if "composer" in record:
        if entry["type"] != "composer":
            raise EncyclopediaError("只有作曲家词条可填写 composer")
        try:
            validate_composer(record["composer"], categories)
        except ValueError as exc:
            raise EncyclopediaError(str(exc)) from exc
        entry["composer"] = record["composer"]

    citations = []
    seen = set()
    for citation in array(record.get("references", []), "词条引文"):
        fields(citation, {"id", "page"}, "词条引文")
        ref = text(citation.get("id"), "引文 ID", required=True)
        page = text(citation.get("page"), "引用页码", limit=160)
        if ref not in reference_ids or (ref, page) in seen:
            raise EncyclopediaError(f"引文不存在或重复 {ref}")
        seen.add((ref, page))
        citations.append({"id": ref, "page": page})
    entry["references"] = citations

    relations = []
    seen = set()
    for relation in array(record.get("relations", []), "词条关系"):
        fields(relation, {"source_id", "target_id", "relation_type", "description", "reference_ids"}, "词条关系")
        target = uuid_text(relation.get("target_id"), "目标词条 ID")
        kind = choice(relation.get("relation_type"), RELATION_LABELS, "关系类型")
        refs = strings(relation.get("reference_ids", []), "关系引文 ID")
        if relation.get("source_id", identifier) != identifier or target == identifier or target not in entry_ids:
            raise EncyclopediaError(f"关系来源错误、自关联或目标不存在 {target}")
        if set(refs) - reference_ids:
            raise EncyclopediaError("关系使用了不存在的参考文献")
        value = {"source_id": identifier, "target_id": target, "relation_type": kind,
                 "description": text(relation.get("description"), "关系说明"), "reference_ids": refs}
        key = relation_key(value)
        if key in seen:
            raise EncyclopediaError("词条内有重复关系")
        seen.add(key)
        relations.append(value)
    entry["relations"] = relations

    resources = []
    seen = set()
    for resource in array(record.get("resources", []), "相关资源"):
        fields(resource, {"type", "target_id", "title", "url"}, "相关资源")
        kind = choice(resource.get("type"), {"score", "literature", "external"}, "资源类型")
        title = text(resource.get("title"), "资源名称", required=True)
        if kind == "external":
            target = text(resource.get("url"), "资源 URL", required=True, limit=2048)
            if resource.get("target_id") or not web_url(target):
                raise EncyclopediaError("外部资源须提供有效的 HTTP 或 HTTPS URL")
            value = {"type": kind, "title": title, "url": target}
        else:
            target = uuid_text(resource.get("target_id"), "馆藏资源 ID")
            if resource.get("url"):
                raise EncyclopediaError("馆藏资源通过 ID 著录")
            value = {"type": kind, "title": title, "target_id": target}
        if (kind, target) in seen:
            raise EncyclopediaError("含重复资源")
        seen.add((kind, target))
        resources.append(value)
    entry["resources"] = resources
    return entry


class EncyclopediaStore:
    def __init__(self, path, categories):
        self.path = Path(path).resolve()
        self.categories = categories

    @contextmanager
    def database(self, write=False):
        exists = self.path.exists()
        if write:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.path)
        elif exists:
            connection = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)
        else:
            connection = sqlite3.connect(":memory:")
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            if write or not exists:
                connection.executescript(SCHEMA)
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            if write:
                connection.commit()
        finally:
            connection.close()

    def import_entry(self, bundle, *, update=False, dry_run=False, body=None):
        fields(bundle, {"entry", "bibliography"}, "导入包")
        source = bundle.get("entry")
        if not isinstance(source, dict):
            raise EncyclopediaError("导入包须含 entry 对象")
        if body is not None:
            if source.get("body"):
                raise EncyclopediaError("请通过 entry.body 或 --body 提供一份正文")
            source = {**source, "body": body}
        identifier = uuid_text(source.get("id"), "词条 ID")
        desired = source.get("status", "draft" if update else "planned")
        choice(desired, DRAFT_STATES, "导入建设状态")
        expected = source.get("revision")
        with self.database(write=not dry_run) as db:
            entries = {row["id"]: row for row in db.execute("SELECT * FROM entries")}
            old = entries.get(identifier)
            if old and not update:
                raise EncyclopediaError("词条 ID 已存在，更新须明确指定 --update")
            if update and (not old or type(expected) is not int or expected != old["head"]):
                raise EncyclopediaError("词条不存在或 revision 已过期，请用 show 查阅最新版本")
            if not update and expected is not None:
                raise EncyclopediaError("新词条的 revision 由系统分配")
            stored = {row["id"]: row["data"] for row in db.execute("SELECT * FROM bibliography")}
            additions = {}
            for raw in array(bundle.get("bibliography", []), "参考文献表"):
                reference = normalize_reference(raw)
                key, data = reference["id"], encoded(reference)
                if key in additions:
                    raise EncyclopediaError(f"导入包中有重复文献 ID {key}")
                if key in stored and stored[key] != data:
                    raise EncyclopediaError(f"文献 ID 已被另一条记录使用 {key}")
                additions[key] = data
            entry = normalize_entry(source, self.categories, set(entries), stored.keys() | additions.keys())
            if entry.get("composer") or old:
                key = entry.get("composer", {}).get("key")
                for row in db.execute("""SELECT e.id, json_extract(r.data, '$.composer.key') AS person
                                         FROM entries e JOIN revisions r ON r.entry_id=e.id AND r.number=e.head
                                         WHERE e.id=? OR json_extract(r.data, '$.composer.key')=?""", (identifier, key)):
                    if row["person"] and ((row["id"] == identifier) != (row["person"] == key)):
                        raise EncyclopediaError("作曲家索引键已使用或被修改")
            if any(row["id"] != identifier and row["slug"] == entry["slug"] for row in entries.values()):
                raise EncyclopediaError("slug 已被其他词条使用")
            self.check_duplicate_relations(db, entry)
            status = "revision" if old and old["published_revision"] else desired
            number = old["head"] + 1 if old else 1
            timestamp = now()
            if not dry_run:
                for key, data in additions.items():
                    if key not in stored:
                        db.execute("INSERT INTO bibliography VALUES (?, ?)", (key, data))
                if old:
                    db.execute("UPDATE entries SET slug=?, head=?, status=? WHERE id=?",
                               (entry["slug"], number, status, identifier))
                else:
                    db.execute("INSERT INTO entries(id, slug, head, status, created_at) VALUES (?, ?, ?, ?, ?)",
                               (identifier, entry["slug"], number, status, timestamp))
                db.execute("INSERT INTO revisions(entry_id, number, data, updated_at) VALUES (?, ?, ?, ?)",
                           (identifier, number, encoded(entry), timestamp))
            return {"id": identifier, "revision": number, "status": status, "dry_run": dry_run}

    def check_duplicate_relations(self, db, entry, *, published=False):
        keys = {relation_key(relation) for relation in entry["relations"]}
        if not keys:
            return
        selector = "published_revision" if published else "head"
        for row in db.execute(f"""SELECT r.data FROM entries e JOIN revisions r
                               ON e.id=r.entry_id AND e.{selector}=r.number WHERE e.id<>?""", (entry["id"],)):
            if keys.intersection(relation_key(edge) for edge in json.loads(row["data"])["relations"]):
                raise EncyclopediaError("其他词条已记录相同关系，对称关系只录一侧")

    def record(self, db, identifier, number=None):
        row = db.execute("SELECT * FROM entries WHERE id=?", (uuid_text(identifier, "词条 ID"),)).fetchone()
        if row is None:
            raise EncyclopediaError("词条不存在")
        version = db.execute("SELECT * FROM revisions WHERE entry_id=? AND number=?",
                             (identifier, row["head"] if number is None else number)).fetchone()
        if version is None:
            raise EncyclopediaError("修订不存在")
        return row, version, json.loads(version["data"])

    def describe(self, db, identifier):
        row, version, entry = self.record(db, identifier)
        return {**entry, "status": row["status"], "revision": row["head"], "reviewer": version["reviewer"],
                "created_at": row["created_at"], "updated_at": version["updated_at"],
                "published_at": row["published_at"], "published_revision": row["published_revision"]}

    def show(self, identifier):
        with self.database() as db:
            return self.describe(db, identifier)

    def transition(self, action, identifier, revision, *, reviewer=None):
        with self.database(write=True) as db:
            row, version, entry = self.record(db, identifier)
            if type(revision) is not int or revision != row["head"]:
                raise EncyclopediaError("修订已变更，请核对最新 revision")
            if not entry["category_ids"] or not set(entry["category_ids"]) <= self.categories:
                raise EncyclopediaError("进入目录或审核前须指定有效分类")
            if action == "list":
                db.execute("UPDATE entries SET listed_revision=? WHERE id=?", (revision, identifier))
            elif action == "submit":
                if row["status"] not in DRAFT_STATES | {"revision"} or not entry["body"]:
                    raise EncyclopediaError("仅可将有正文的草稿或修订送审")
                html, _ = render_markdown(entry["body"])
                if not html.strip():
                    raise EncyclopediaError("Markdown 须包含可显示的正文")
                db.execute("UPDATE entries SET status='review' WHERE id=?", (identifier,))
            elif action == "approve":
                if row["status"] != "review":
                    raise EncyclopediaError("词条须先送审")
                reviewer = text(reviewer, "审核人", required=True, limit=160)
                db.execute("UPDATE revisions SET reviewer=?, reviewed_at=? WHERE entry_id=? AND number=?",
                           (reviewer, now(), identifier, revision))
            elif action == "publish":
                if row["status"] != "review" or not version["reviewed_at"] or not version["reviewer"]:
                    raise EncyclopediaError("该修订须先通过审核")
                self.check_duplicate_relations(db, entry, published=True)
                db.execute("""UPDATE entries SET status='published', published_revision=?, published_at=?
                              WHERE id=?""", (revision, now(), identifier))
            else:
                raise EncyclopediaError(f"未知操作 {action}")
            return self.describe(db, identifier)
