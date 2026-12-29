"""Build the public Cloudflare Pages directory.

The repository also contains local administration code, source PDFs, imports, and
backups.  Those files are deliberately excluded: public PDFs are served from R2.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

if __package__:
    from .encyclopedia_snapshot import validate_public_directory
else:
    from encyclopedia_snapshot import validate_public_directory


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist"

PUBLIC_FILES = (
    "index.html",
    "score-comment.html",
    "contact.html",
    "resources.html",
    "literature.html",
    "literature.json",
    "data.json",
    "logs.json",
    "site-config.json",
    "repertoire/index.html",
    "repertoire/repertoire.css",
    "repertoire/repertoire-core.js",
    "repertoire/repertoire.js",
    "repertoire/data/composers.json",
    "repertoire/data/works.json",
    "repertoire/data/versions.json",
    "repertoire/data/tags.json",
    "encyclopedia/index.html",
    "encyclopedia/categories.json",
    "encyclopedia/entries.json",
    "encyclopedia/works.json",
    "encyclopedia/encyclopedia.css",
    "encyclopedia/encyclopedia.js",
    "encyclopedia/entry-view.js",
    "encyclopedia/mind-map.js",
    "encyclopedia/mind-map.css",
    "encyclopedia/icons.svg",
)
PUBLIC_DIRECTORIES = ("css", "js", "img", "lyrics")
PAGES_FILE_SIZE_LIMIT = 25 * 1024 * 1024
CATALOG_PART_SIZE = 8 * 1024 * 1024


def write_catalog(source: Path, output: Path) -> None:
    """Copy data.json. Past the size limit, data.json becomes an index of smaller files with the same rows."""
    if source.stat().st_size <= PAGES_FILE_SIZE_LIMIT:
        shutil.copy2(source, output / "data.json")
        return
    records = json.loads(source.read_text(encoding="utf-8-sig"))
    parts, size = [[]], 0
    for record in records:
        line = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        length = len(line.encode("utf-8")) + 2
        if parts[-1] and size + length > CATALOG_PART_SIZE:
            parts.append([])
            size = 0
        parts[-1].append(line)
        size += length
    (output / "data").mkdir()
    names = []
    for number, lines in enumerate(parts, 1):
        name = f"data/scores-{number:03d}.json"
        (output / name).write_text("[" + ",\n".join(lines) + "]\n", encoding="utf-8", newline="\n")
        names.append(name)
    index = {"schema_version": 1, "score_count": len(records), "parts": names}
    (output / "data.json").write_text(json.dumps(index) + "\n", encoding="utf-8", newline="\n")


def read_catalog(output: Path) -> list:
    """Read a built catalogue back, whole or in parts."""
    catalog = json.loads((output / "data.json").read_text(encoding="utf-8-sig"))
    if isinstance(catalog, list):
        return catalog
    return [row for name in catalog["parts"] for row in json.loads((output / name).read_text(encoding="utf-8"))]


def build() -> None:
    for relative_path in PUBLIC_FILES:
        source = ROOT / relative_path
        if not source.is_file() or source.is_symlink():
            raise FileNotFoundError(f"Required regular public file is missing: {relative_path}")
    validate_public_directory(ROOT / "encyclopedia")

    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir()

    for relative_path in PUBLIC_FILES:
        source = ROOT / relative_path
        if not source.is_file():
            raise FileNotFoundError(f"Required public file is missing: {relative_path}")
        destination = OUTPUT / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        if relative_path == "data.json":
            write_catalog(source, OUTPUT)
        else:
            shutil.copy2(source, destination)

    for relative_path in PUBLIC_DIRECTORIES:
        source = ROOT / relative_path
        if not source.is_dir():
            raise FileNotFoundError(f"Required public directory is missing: {relative_path}")
        shutil.copytree(source, OUTPUT / relative_path)

    oversized = [
        path.relative_to(OUTPUT)
        for path in OUTPUT.rglob("*")
        if path.is_file() and path.stat().st_size > PAGES_FILE_SIZE_LIMIT
    ]
    if oversized:
        names = ", ".join(str(path) for path in oversized)
        raise RuntimeError(f"Cloudflare Pages assets exceed 25 MiB: {names}")

    file_count = sum(path.is_file() for path in OUTPUT.rglob("*"))
    print(f"Built {file_count} public files in {OUTPUT}")


if __name__ == "__main__":
    build()
