"""Read-only size/hash audit; does not upload or modify score files."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('C:/Users/yumao/Desktop/Sheetmusic/总谱')
OUT = ROOT / 'output/local_sheetmusic/2026-10-29/full_scores'
LIMIT = 25 * 1024 * 1024


def inspect(path: Path) -> dict:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return {
        'relative_path': path.relative_to(SOURCE).as_posix(),
        'file_size': path.stat().st_size,
        'size_mib': round(path.stat().st_size / 1024**2, 2),
        'sha256': digest.hexdigest(),
        'exceeds_pages_limit': path.stat().st_size > LIMIT,
    }


def main() -> None:
    manifest = json.loads((ROOT / 'storage-manifest.json').read_text(encoding='utf-8'))
    catalog = json.loads((ROOT / 'data.json').read_text(encoding='utf-8'))
    by_id = {r['public_id']: r for r in catalog}
    by_hash = defaultdict(list)
    for entry in manifest['entries']:
        by_hash[entry['sha256']].append(entry)
    paths = sorted(SOURCE.rglob('*.pdf'))
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(inspect, paths))
    groups = defaultdict(list)
    for r in records:
        groups[r['sha256']].append(r['relative_path'])
        r['existing_matches'] = [
            {'public_id': e['public_id'], 'title': by_id.get(e['public_id'], {}).get('title'),
             'storage_key': e['storage_key']}
            for e in by_hash.get(r['sha256'], [])
        ]
    oversized = [r for r in records if r['exceeds_pages_limit']]
    duplicates = [v for v in groups.values() if len(v) > 1]
    unmatched = [rs for sha, rs in groups.items() if sha not in by_hash]
    dist = [{'path': p.relative_to(ROOT / 'dist').as_posix(), 'file_size': p.stat().st_size}
            for p in (ROOT / 'dist').rglob('*') if p.is_file()]
    large_existing = sorted([e for e in manifest['entries'] if e['file_size'] > LIMIT],
                            key=lambda e: e['file_size'], reverse=True)
    sample_existing = [dict(e, title=by_id.get(e['public_id'], {}).get('title'))
                       for e in large_existing[:3]]
    report = {
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'scope': 'read_only_research_no_upload',
        'source_root': str(SOURCE),
        'limits': {'pages_asset_bytes': LIMIT, 'github_browser_upload_bytes': LIMIT,
                   'github_regular_git_file_bytes': 100 * 1024**2},
        'summary': {
            'file_count': len(records), 'total_bytes': sum(r['file_size'] for r in records),
            'over_25_mib': len(oversized), 'over_25_decimal_mb': sum(r['file_size'] > 25000000 for r in records),
            'maximum_size_bytes': max(r['file_size'] for r in records),
            'maximum_size_mib': max(r['size_mib'] for r in records),
            'duplicate_groups': len(duplicates), 'duplicate_file_count': sum(len(v) - 1 for v in duplicates),
            'unique_file_count': len(groups),
            'already_in_library_file_count': sum(bool(r['existing_matches']) for r in records),
            'unique_unmatched_file_count': len(unmatched),
            'unique_unmatched_over_25_mib': sum(next(r for r in records if r['relative_path'] == rs[0])['exceeds_pages_limit'] for rs in unmatched),
        },
        'pages_output': {'directory': 'dist', 'files': len(dist),
                         'pdf_count': sum(r['path'].lower().endswith('.pdf') for r in dist),
                         'oversized_assets': [r for r in dist if r['file_size'] > LIMIT],
                         'largest_asset': max(dist, key=lambda r: r['file_size']),
                         'total_bytes': sum(r['file_size'] for r in dist)},
        'existing_catalog': {'entry_count': len(manifest['entries']),
                             'over_25_mib': len(large_existing),
                             'pdf_total_bytes': manifest['total_size'],
                             'large_samples': sample_existing},
        'duplicate_groups': duplicates,
        'files': records,
        'sources': [
            'https://developers.cloudflare.com/pages/platform/limits/',
            'https://developers.cloudflare.com/r2/platform/limits/',
            'https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github',
            'https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits',
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'deployment_research.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('summary', 'pages_output', 'existing_catalog', 'duplicate_groups')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
