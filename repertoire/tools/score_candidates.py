"""Print compact score-library candidates for repertoire curation.

Reads the local data.json and prints only matching rows, so the full catalogue never has to be
pasted into a conversation. Local maintenance helper; not a public page resource.

Examples:
    python repertoire/tools/score_candidates.py --id 204bd0c3-c7b1-5187-8ff6-4216adeaeb04
    python repertoire/tools/score_candidates.py --composer Mozart --title Veilchen
"""

import argparse
import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIELDS = ("public_id", "title", "composer", "work", "category", "language", "voice_types", "tonality")


def norm(value):
    text = unicodedata.normalize("NFKD", str(value or "")).lower().replace("ß", "ss")
    return "".join(ch for ch in text if ch.isalnum())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--id", action="append", default=[], help="public_id, repeatable")
    parser.add_argument("--composer", help="substring of the composer credit")
    parser.add_argument("--title", help="substring of title, work or catalogue number")
    parser.add_argument("--catalog", default=str(ROOT / "data.json"), help="catalogue JSON (default: data.json)")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args(argv)
    if not (args.id or args.composer or args.title):
        parser.error("give --id, --composer or --title")
    rows = json.loads(Path(args.catalog).read_text(encoding="utf-8-sig"))
    counts = {}
    for row in rows:
        counts[row.get("public_id")] = counts.get(row.get("public_id"), 0) + 1
    hits = []
    for row in rows:
        if args.id and row.get("public_id") not in args.id:
            continue
        if args.composer and norm(args.composer) not in norm(row.get("composer")):
            continue
        if args.title:
            title = row.get("bilingual_title") or {}
            text = " ".join(str(v) for v in (row.get("title"), row.get("work"), title.get("original_title"),
                                             title.get("catalog_number"), *title.get("aliases_original", [])))
            if norm(args.title) not in norm(text):
                continue
        hits.append(row)
    for row in hits[: args.limit]:
        out = {key: row.get(key, "") for key in FIELDS}
        out["catalog_number"] = (row.get("bilingual_title") or {}).get("catalog_number", "")
        out["duplicates"] = counts[row.get("public_id")] - 1
        print(json.dumps(out, ensure_ascii=False))
    print(f"# {len(hits)} match(es), {min(len(hits), args.limit)} shown", file=sys.stderr)
    for wanted in args.id:
        if counts.get(wanted, 0) == 0:
            print(f"# not in catalogue: {wanted}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
