"""Final bounded audit of the authorized full-score folder publication."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/local_sheetmusic/2026-10-29/full_scores'
sys.path.insert(0, str(ROOT / 'tools'))
from deploy_local_full_scores import git
from publish_local_full_scores import description_for, FIELDS


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(part)
    return h.hexdigest()


def main():
    receipts = [read(OUT / 'batches' / f'{n:02d}' / 'publication.json') for n in range(1, 7)]
    assert all(r['website_status'] == 'verified_live' for r in receipts), 'Await all batches before final audit'
    assert [r['authorized_count'] for r in receipts] == [10, 10, 10, 10, 10, 6]
    assert sum(r['public_pdf_verified_count'] for r in receipts) == 56
    assert sum(r['website_published_count'] for r in receipts) == 56
    first_backup = ROOT / receipts[0]['backup_directory']
    old = read(first_backup / 'data.json')
    catalog = read(ROOT / 'data.json')
    by_id = {r['public_id']: r for r in catalog}
    assert len(old) == 5053 and len(catalog) == 5109
    assert all(by_id[r['public_id']] == r for r in old), 'Pre-existing records changed'
    old_logs, logs = read(first_backup / 'logs.json'), read(ROOT / 'logs.json')
    assert len(logs) == len(old_logs) + 6 and logs[-len(old_logs):] == old_logs
    for r in receipts:
        found = [v for v in logs if v.get('batch_id') == r['batch_id']]
        assert len(found) == 1 and found[0]['count'] == r['authorized_count']
    inventory = read(OUT / 'source_inventory.json')
    metadata = read(OUT / 'metadata.json')['entries']
    sources = {r['n']: r for r in inventory}
    assert len(metadata) == 56 and sum(sources[r['n']]['page_count'] for r in metadata) == 16658
    for row in metadata:
        source = sources[row['n']]
        public_id = str(uuid.uuid5(uuid.NAMESPACE_URL, 'maotongmusic:local-sheetmusic:sha256:' + source['sha256']))
        actual = by_id[public_id]
        assert all(actual.get(k, '') == row.get(k, '') for k in FIELDS), f'Metadata mismatch {row["n"]}'
        assert actual['description'] == description_for(dict(row, page_count=source['page_count']))
        assert all(1 <= c['pdf_page'] <= source['page_count'] for c in row.get('contents', []))
        assert digest(ROOT / 'scores' / actual['filename']) == source['sha256']
    expected_hashes = {r['sha256'] for r in inventory}
    source_root = Path(read(OUT / 'publication_authorization.json')['source_root'])
    originals = list(source_root.rglob('*.pdf'))
    assert len(originals) == 59
    original_hashes = {str(p.resolve()): digest(p) for p in originals}
    assert set(original_hashes.values()) == expected_hashes and len(expected_hashes) == 57
    assert all(original_hashes[str(Path(r['source_path']).resolve())] == r['sha256'] for r in inventory)
    assert sources[53]['sha256'] not in {r['sha256'] for r in read(ROOT / 'storage-manifest.json')['entries']}
    def snapshot(path):
        with sqlite3.connect('file:' + path.as_posix() + '?mode=ro', uri=True) as connection:
            return connection.execute('SELECT * FROM submissions ORDER BY id').fetchall()
    original_submissions = snapshot(first_backup / 'submissions.db')
    assert original_submissions == snapshot(ROOT / 'submissions.db')
    with sqlite3.connect('file:' + (ROOT / 'submissions.db').as_posix() + '?mode=ro', uri=True) as connection:
        assert connection.execute('SELECT COUNT(*) FROM catalog_items WHERE is_current=1').fetchone()[0] == len(catalog)
    assert not git('status', '--short', '--untracked-files=no'), 'Tracked changes remain uncommitted'
    commit = git('rev-parse', 'HEAD')
    assert commit == receipts[-1]['deployment_commit']
    public_files = [p for p in (ROOT / 'dist').rglob('*') if p.is_file()]
    assert len(public_files) == 13 and not any(p.suffix.lower() == '.pdf' for p in public_files)
    assert max(p.stat().st_size for p in public_files) < 25 * 1024**2
    large = max((sources[r['n']] for r in metadata), key=lambda r: r['file_size'])
    large_id = str(uuid.uuid5(uuid.NAMESPACE_URL, 'maotongmusic:local-sheetmusic:sha256:' + large['sha256']))
    url = 'https://scores.maotong.me/' + by_id[large_id]['storage_key']
    request = Request(url, headers={'Range': 'bytes=0-1023', 'Origin': 'https://maotong.me',
                                    'User-Agent': 'MaoTongMusic-FullScoreVerification/1.0'})
    with urlopen(request, timeout=35) as response:
        assert response.status == 206 and response.read(1025).startswith(b'%PDF-')
        assert response.headers['Access-Control-Allow-Origin'] == 'https://maotong.me'
        assert response.headers['Content-Range'] == f'bytes 0-1023/{large["file_size"]}'
        range_header = response.headers['Content-Range']
    result = {'verified_at': datetime.now(timezone.utc).isoformat(), 'catalog_total': len(catalog),
              'new_scores': 56, 'new_pdf_pages': 16658, 'completed_batches': 6,
              'public_pdf_full_sha256_verified': 56, 'old_catalog_records_unchanged': len(old),
              'old_homepage_logs_unchanged': len(old_logs), 'new_homepage_logs': 6,
              'original_submissions_unchanged': len(original_submissions),
              'source_originals_hashes_unchanged': len(originals), 'duplicate_files_skipped': 2,
              'non_score_book_excluded': 1, 'public_web_files': len(public_files),
              'web_unpacked_bytes': sum(p.stat().st_size for p in public_files),
              'pdfs_in_web_deployment': 0, 'largest_pdf_bytes': large['file_size'],
              'largest_pdf_mib': round(large['file_size'] / 1024**2, 2),
              'large_pdf_range_and_cors_verified': True, 'large_pdf_content_range': range_header,
              'final_commit': commit, 'last_deployment': receipts[-1]['deployment_verification']}
    (OUT / 'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
