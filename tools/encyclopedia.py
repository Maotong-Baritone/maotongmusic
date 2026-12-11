"""Local music encyclopedia editor. Run with python -m tools.encyclopedia."""

import argparse
import sqlite3
import sys
from pathlib import Path

from .encyclopedia_export import snapshot, write_snapshot
from .encyclopedia_store import MANAGED_FIELDS, EncyclopediaError, EncyclopediaStore, encoded, load_categories, read_json


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = Path.home() / ".maotongmusic" / "encyclopedia.sqlite3"
DEFAULT_CATEGORIES = ROOT / "encyclopedia" / "categories.json"
DEFAULT_OUTPUT = ROOT / "encyclopedia" / "entries.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description="本地音乐百科词条管理")
    parser.add_argument("--database", type=Path, default=DEFAULT_DB)
    parser.add_argument("--categories", type=Path, default=DEFAULT_CATEGORIES)
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import", help="校验并导入单个词条")
    importer.add_argument("file", type=Path)
    importer.add_argument("--body", type=Path)
    importer.add_argument("--update", action="store_true")
    importer.add_argument("--dry-run", action="store_true")
    show = commands.add_parser("show", help="查看词条当前修订")
    show.add_argument("id")
    show.add_argument("--for-update", action="store_true")
    for action in ("list", "submit", "approve", "publish"):
        editor = commands.add_parser(action)
        editor.add_argument("id")
        editor.add_argument("--revision", type=int, required=True)
        if action == "approve":
            editor.add_argument("--reviewer", required=True)
    exporter = commands.add_parser("export", help="导出已审核的静态快照")
    exporter.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    exporter.add_argument("--catalog-snapshot", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.database.resolve().is_relative_to(ROOT):
            raise EncyclopediaError("编辑数据库须位于站点目录之外")
        store = EncyclopediaStore(args.database, load_categories(args.categories))
        if args.command == "import":
            body = args.body.read_text(encoding="utf-8-sig") if args.body else None
            result = store.import_entry(read_json(args.file), update=args.update, dry_run=args.dry_run, body=body)
        elif args.command == "show":
            result = store.show(args.id)
            if args.for_update:
                result = {key: value for key, value in result.items() if key not in MANAGED_FIELDS | {"published_revision"}}
                result = {"entry": {**result, "status": "draft"}, "bibliography": []}
        elif args.command == "export":
            if args.output.resolve() == args.database.resolve():
                raise EncyclopediaError("导出路径不能是编辑数据库")
            data = snapshot(store, read_json(args.catalog_snapshot) if args.catalog_snapshot else None)
            write_snapshot(args.output, data)
            result = {"output": str(args.output), "entries": len(data["entries"])}
        else:
            updated = store.transition(args.command, args.id, args.revision, reviewer=getattr(args, "reviewer", None))
            result = {key: updated[key] for key in ("id", "status", "revision", "reviewer", "published_revision")}
        print(encoded(result), end="")
        return 0
    except (OSError, ValueError, sqlite3.Error, ImportError) as error:
        print(f"百科操作失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
