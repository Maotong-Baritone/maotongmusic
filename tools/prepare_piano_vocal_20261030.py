"""Inspect precisely the five requested PDFs and the recursive piano folder."""
import concurrent.futures
import json
import logging
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.append('C:/Users/yumao/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/Lib/site-packages')
import prepare_book_folder_20261030 as audit

ROOT = audit.ROOT
SOURCE = Path('C:/Users/yumao/Desktop/Sheetmusic')
OUT = ROOT / 'output/local_sheetmusic/2026-10-30/piano_and_vocal_additions'
RENDER = ROOT / 'tmp/pdfs/piano-vocal-20261030'
NAMES = ['Elégy boulanger.pdf', 'Nadia Boulanger Le couteau.pdf',
         '柏辽兹二重唱Canon libre à la quinte.pdf', '二重唱 Berlioz Pleure pauvre Colette.pdf',
         '二重唱Berlioz Le montagnard exilé.pdf']

def main():
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    OUT.mkdir(parents=True, exist_ok=True)
    baseline = OUT / 'baseline'
    if not baseline.exists():
        baseline.mkdir()
        for name in ['data.json', 'logs.json', 'literature.json', 'storage-manifest.json', 'site-config.json']:
            shutil.copyfile(ROOT / name, baseline / name)
        with sqlite3.connect(ROOT / 'submissions.db') as source, sqlite3.connect(baseline / 'submissions.db') as dest:
            source.backup(dest)
        audit.save(baseline / 'summary.json', dict(commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(), scores=len(audit.read(ROOT / 'data.json')), literature=len(audit.read(ROOT / 'literature.json')['documents']), logs=len(audit.read(ROOT / 'logs.json'))))
    paths = [SOURCE / name for name in NAMES] + sorted(p for p in (SOURCE / '钢琴谱').rglob('*') if p.is_file())
    assert all(p.is_file() for p in paths)
    rows = [dict(n=n, relative_path=p.relative_to(SOURCE).as_posix(), source_path=str(p), file_size=p.stat().st_size, sha256=audit.sha(p)) for n,p in enumerate(paths, 1)]
    existing = {r['sha256']:dict(library='scores', id=r['public_id']) for r in audit.read(baseline/'storage-manifest.json')['entries']}
    existing.update({r['sha256']:dict(library='literature', id=r['id']) for r in audit.read(baseline/'literature.json')['documents']})
    groups = {}
    for r in rows: groups.setdefault(r['sha256'], []).append(r)
    selected, skipped = [], []
    for digest,group in groups.items():
        keep = min(group, key=lambda r:(len(r['relative_path']),r['relative_path']))
        if digest in existing: skipped.extend(dict(r, reason='existing_library_exact_hash', existing=existing[digest]) for r in group)
        else:
            selected.append(keep)
            skipped.extend(dict(r, reason='exact_duplicate_in_selection', kept_n=keep['n']) for r in group if r is not keep)
    selected.sort(key=lambda r:r['n'])
    frozen = dict(source_root=str(SOURCE), approved_piano_folder=str(SOURCE/'钢琴谱'), source_files=rows, selected=selected, skipped=skipped)
    if (OUT/'audit.json').exists(): assert audit.read(OUT/'audit.json') == frozen
    audit.save(OUT/'audit.json', frozen)
    print(json.dumps(dict(sources=len(rows), bytes=sum(r['file_size'] for r in rows), candidates=len(selected), skipped=[dict(n=r['n'], file=r['relative_path'], reason=r['reason']) for r in skipped]),ensure_ascii=False),flush=True)
    pdf = audit.pdf
    pdf.SOURCE, pdf.OUT, pdf.RENDER = SOURCE, OUT, RENDER
    details, failures = [], []
    for row in selected:
        try:
            evidence = OUT/'evidence'/f'{row["n"]:02d}.json'
            detail = audit.read(evidence) if evidence.exists() else pdf.inspect(row)
            assert detail['sha256'] == row['sha256']
            details.append(detail)
            print(json.dumps(dict(n=row['n'], pages=detail['page_count']),ensure_ascii=False),flush=True)
        except Exception as error: failures.append(dict(row, error=type(error).__name__, detail=str(error)))
    audit.save(OUT/'source_inventory.json', details)
    audit.save(OUT/'unreadable_sources.json', failures)
    print(json.dumps(dict(phase='inspected', files=len(details), pages=sum(r['page_count'] for r in details), failures=failures),ensure_ascii=False),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for n in pool.map(pdf.selected_previews, details): print('preview '+str(n),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        tasks = [pool.submit(pdf.render_all, row) for row in details]
        for future in concurrent.futures.as_completed(tasks): print(json.dumps(future.result()),flush=True)

if __name__ == '__main__': main()
