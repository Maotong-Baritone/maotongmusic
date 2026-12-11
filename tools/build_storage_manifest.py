"""Build a deterministic, provider-neutral upload manifest for score PDFs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import uuid
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_FILE = ROOT / "data.json"
DEFAULT_SCORES_DIR = ROOT / "scores"
DEFAULT_OUTPUT_FILE = ROOT / "storage-manifest.json"
HASH_CHUNK_SIZE = 1024 * 1024


class ManifestError(ValueError):
    """Raised when the catalog cannot be represented by a safe manifest."""


def load_catalog(path: Path) -> list[dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(f"无法读取目录 {path}: {exc}") from exc
    if not isinstance(data, list):
        raise ManifestError("data.json 的顶层必须是数组")
    return data


def normalize_relative_path(value: object, *, label: str) -> PurePosixPath:
    raw = str(value or "").replace("\\", "/")
    path = PurePosixPath(raw)
    if not raw or path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise ManifestError(f"{label} 不是安全的相对路径: {raw!r}")
    return path


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(HASH_CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def storage_key_for(public_id: str, object_prefix: str, *, revision: str | None = None) -> str:
    canonical_id = str(uuid.UUID(public_id))
    prefix = normalize_relative_path(object_prefix, label="对象前缀").as_posix()
    if revision is not None and not re.fullmatch(r"[0-9a-f]{64}", revision):
        raise ManifestError("PDF 版本必须使用完整的 SHA-256")
    name = canonical_id if revision is None else f"{canonical_id}-{revision}"
    return f"{prefix}/{canonical_id[:2]}/{name}.pdf"


def valid_storage_key(key, public_id, object_prefix, sha256):
    """Accept the original UUID key or a revision key tied to the PDF bytes."""
    return (key == storage_key_for(public_id, object_prefix) or
            sha256 is not None and key == storage_key_for(public_id, object_prefix, revision=sha256))


def manifest_records(path: Path) -> dict:
    try:
        manifest = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    if not isinstance(manifest, dict) or not isinstance(manifest.get("entries"), list):
        return {}
    records = {}
    for row in manifest["entries"]:
        identifier = row.get("public_id") if isinstance(row, dict) else None
        if not isinstance(identifier, str) or identifier in records:
            return {}
        records[identifier] = row
    return records


def matching_manifest_record(item: dict, records: dict, object_prefix: str = "scores") -> dict | None:
    identifier = str(item.get("public_id", ""))
    record = records.get(identifier)
    if record is None:
        return None
    size = record.get("file_size")
    sha256 = record.get("sha256")
    if type(size) is not int or size < 5 or not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        return None
    try:
        if not valid_storage_key(record.get("storage_key"), identifier, object_prefix, sha256):
            return None
    except ValueError:
        return None
    for field, key in (("storage_key", "storage_key"), ("storage_sha256", "sha256"), ("storage_size", "file_size")):
        if item.get(field, record[key]) != record[key]:
            return None
    return record


def build_manifest(
    catalog: list[dict[str, Any]],
    scores_dir: Path,
    *,
    object_prefix: str = "scores",
    archived_records: dict | None = None,
) -> dict[str, Any]:
    scores_root = scores_dir.resolve()
    entries: list[dict[str, Any]] = []
    seen_public_ids: set[str] = set()
    seen_storage_keys: set[str] = set()

    for index, item in enumerate(catalog, start=1):
        if not isinstance(item, dict):
            raise ManifestError(f"记录 #{index} 不是对象")

        public_id = str(item.get("public_id", ""))
        try:
            canonical_id = str(uuid.UUID(public_id))
        except (ValueError, AttributeError) as exc:
            raise ManifestError(f"记录 #{index} 的 public_id 不是有效 UUID: {public_id!r}") from exc
        if canonical_id in seen_public_ids:
            raise ManifestError(f"public_id 重复: {canonical_id}")
        seen_public_ids.add(canonical_id)

        filename = normalize_relative_path(item.get("filename"), label=f"记录 #{index} 的 filename")
        if filename.suffix.lower() != ".pdf":
            raise ManifestError(f"记录 #{index} 引用的文件不是 PDF: {filename.as_posix()}")

        source = scores_root.joinpath(*filename.parts).resolve()
        try:
            source.relative_to(scores_root)
        except ValueError as exc:
            raise ManifestError(f"记录 #{index} 的文件路径越出 scores 目录") from exc
        if source.is_file():
            file_size, sha256 = source.stat().st_size, file_sha256(source)
            storage_key = storage_key_for(canonical_id, object_prefix)
            declared_key = item.get("storage_key")
            if declared_key and declared_key != storage_key_for(canonical_id, "scores"):
                if declared_key == storage_key_for(canonical_id, "scores", revision=sha256):
                    storage_key = storage_key_for(canonical_id, object_prefix, revision=sha256)
                else:
                    storage_key = declared_key
        else:
            archived = matching_manifest_record(item, archived_records or {}, object_prefix)
            if source.exists() or not archived:
                raise ManifestError(f"记录 #{index} 引用的文件不存在: {filename.as_posix()}")
            file_size, sha256 = archived["file_size"], archived["sha256"]
            storage_key = archived["storage_key"]

        if not valid_storage_key(storage_key, canonical_id, object_prefix, sha256):
            raise ManifestError(f"记录 #{index} 的对象键与文件摘要不一致，请重新同步该乐谱")
        if storage_key in seen_storage_keys:
            raise ManifestError(f"对象键重复: {storage_key}")
        seen_storage_keys.add(storage_key)

        entries.append(
            {
                "public_id": canonical_id,
                "source_path": f"scores/{filename.as_posix()}",
                "storage_key": storage_key,
                "file_size": file_size,
                "sha256": sha256,
            }
        )

    entries.sort(key=lambda entry: entry["storage_key"])
    content_counts = Counter(entry["sha256"] for entry in entries)
    return {
        "schema_version": 1,
        "key_strategy": "public_id_sharded",
        "object_prefix": normalize_relative_path(object_prefix, label="对象前缀").as_posix(),
        "entry_count": len(entries),
        "unique_content_count": len(content_counts),
        "duplicate_content_groups": sum(count > 1 for count in content_counts.values()),
        "duplicate_file_count": sum(count - 1 for count in content_counts.values()),
        "total_size": sum(entry["file_size"] for entry in entries),
        "entries": entries,
    }


def manifest_text(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"


def write_manifest(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_name = handle.name
            handle.write(manifest_text(manifest))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, path)
    finally:
        if temporary_name:
            Path(temporary_name).unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="扫描本地 PDF 并生成对象存储迁移清单")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_FILE, help="目录 JSON 路径")
    parser.add_argument("--scores-dir", type=Path, default=DEFAULT_SCORES_DIR, help="本地 PDF 根目录")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_FILE, help="清单输出路径")
    parser.add_argument("--object-prefix", default="scores", help="对象存储中的键前缀")
    parser.add_argument("--check", action="store_true", help="只检查现有清单是否为最新，不写文件")
    args = parser.parse_args()

    try:
        manifest = build_manifest(
            load_catalog(args.data),
            args.scores_dir,
            object_prefix=args.object_prefix,
            archived_records=manifest_records(args.output),
        )
    except (ManifestError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    expected = manifest_text(manifest)
    if args.check:
        try:
            current = args.output.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"错误：无法读取现有清单 {args.output}: {exc}", file=sys.stderr)
            return 1
        if current != expected:
            print(f"错误：{args.output.name} 已过期，请重新生成。", file=sys.stderr)
            return 1
        action = "检查通过"
    else:
        write_manifest(args.output, manifest)
        action = f"已写入 {args.output}"

    total_gib = manifest["total_size"] / (1024 ** 3)
    print(f"{action}：{manifest['entry_count']} 个文件，共 {total_gib:.2f} GiB。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
