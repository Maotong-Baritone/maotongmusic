"""Inspect supplied full scores, preserve originals, and render review evidence."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import logging
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/local_sheetmusic/2026-10-29/full_scores'
SOURCE = Path('C:/Users/yumao/Desktop/Sheetmusic/总谱')
RENDER = ROOT / 'tmp/pdfs/full-scores'


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def inspect(row):
    path = SOURCE / row['relative_path']
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    if h.hexdigest() != row['sha256'] or path.stat().st_size != row['file_size']:
        raise ValueError('Source file changed: ' + row['relative_path'])
    reader = PdfReader(path)
    if reader.is_encrypted and not reader.decrypt(''):
        raise ValueError('Password required: ' + row['relative_path'])
    count = len(reader.pages)
    sample = sorted(set(range(min(20, count))) | {max(0, count - 1), max(0, count - 2), count // 4, count // 2, count * 3 // 4})
    texts = []
    for i in sample:
        try:
            text = reader.pages[i].extract_text() or ''
        except Exception as exc:
            text = '[text extraction error: ' + type(exc).__name__ + ']'
        texts.append({'pdf_page': i + 1, 'text': text})
    outlines = []
    def visit(items, depth=0):
        for item in items:
            if isinstance(item, list):
                visit(item, depth + 1)
            else:
                try:
                    index = reader.get_destination_page_number(item)
                    if index is not None:
                        outlines.append({'title': str(item.title), 'pdf_page': index + 1, 'depth': depth})
                except Exception:
                    pass
    try:
        visit(reader.outline)
    except Exception:
        pass
    row = dict(row, page_count=count, source_path=str(path),
               pdf_metadata={str(k): str(v) for k, v in (reader.metadata or {}).items()},
               outlines=outlines, sampled_text_pages=texts)
    dump(OUT / 'evidence' / f'{row["n"]:02d}.json', row)
    return row


def selected_previews(row):
    n = row['n']
    folder = OUT / 'previews' / f'{n:02d}'
    folder.mkdir(parents=True, exist_ok=True)
    pages = sorted(set(range(1, min(row['page_count'], 9) + 1)) | {row['page_count'], max(1, row['page_count'] - 1)})
    for page in pages:
        target = folder / f'page-{page:04d}.jpg'
        if target.exists():
            continue
        result = subprocess.run([shutil.which('pdftoppm'), '-f', str(page), '-l', str(page), '-singlefile',
                                 '-scale-to', '1100', '-jpeg', '-jpegopt', 'quality=80',
                                 row['source_path'], str(target.with_suffix(''))], capture_output=True, timeout=100)
        if result.returncode:
            raise RuntimeError(f'Preview failed: {n}, PDF {page}')
    cell_w, cell_h = 390, 560
    sheet = Image.new('RGB', (cell_w * 3, cell_h * 4), '#e4e8ec')
    draw = ImageDraw.Draw(sheet)
    for idx, page in enumerate(pages):
        with Image.open(folder / f'page-{page:04d}.jpg') as img:
            img.thumbnail((cell_w - 12, cell_h - 32))
            x, y = idx % 3 * cell_w, idx // 3 * cell_h
            sheet.paste(img, (x + (cell_w - img.width) // 2, y + 25))
            draw.text((x + 8, y + 5), f'#{n:02d} PDF {page} / {row["page_count"]}', fill='#000')
    sheet.save(folder / 'selected-contact.jpg', quality=88)
    return n


def render_all(row):
    folder = RENDER / f'{row["n"]:02d}'
    folder.mkdir(parents=True, exist_ok=True)
    completed = folder / 'rendered.json'
    if completed.exists():
        old = json.loads(completed.read_text(encoding='utf-8'))
        if old['sha256'] == row['sha256'] and old['pages'] == row['page_count']:
            return old
    result = subprocess.run([shutil.which('pdftoppm'), '-scale-to', '420', '-jpeg', '-jpegopt', 'quality=48',
                             row['source_path'], str(folder / 'page')], capture_output=True, timeout=1800)
    if result.returncode:
        raise RuntimeError(f'Full rendering failed: {row["n"]}')
    images = sorted(folder.glob('page-*.jpg'))
    if len(images) != row['page_count']:
        raise RuntimeError(f'Incomplete rendering: {row["n"]}')
    contacts = OUT / 'previews' / f'{row["n"]:02d}' / 'contacts'
    contacts.mkdir(parents=True, exist_ok=True)
    for start in range(0, len(images), 64):
        sheet = Image.new('RGB', (8 * 114, 8 * 176), '#dce1e7')
        draw = ImageDraw.Draw(sheet)
        for offset, path in enumerate(images[start:start + 64]):
            with Image.open(path) as img:
                img.thumbnail((110, 155))
                x, y = offset % 8 * 114, offset // 8 * 176
                sheet.paste(img, (x + (114 - img.width) // 2, y + 18))
                draw.text((x + 3, y + 2), str(start + offset + 1), fill='#000')
        sheet.save(contacts / f'contact-{start // 64 + 1:02d}.jpg', quality=76)
    evidence = {'n': row['n'], 'sha256': row['sha256'], 'pages': len(images),
                'contact_sheets': (len(images) + 63) // 64,
                'inspection_scope': 'all_pages_rendered_selected_pages_visually_reviewed'}
    dump(completed, evidence)
    return evidence


def main():
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    parser = argparse.ArgumentParser()
    parser.add_argument('--render-all', action='store_true')
    parser.add_argument('--previews', action='store_true')
    args = parser.parse_args()
    if args.render_all or args.previews:
        rows = json.loads((OUT / 'source_inventory.json').read_text(encoding='utf-8'))
        work = render_all if args.render_all else selected_previews
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            pending = {pool.submit(work, r): r for r in rows}
            for f in concurrent.futures.as_completed(pending):
                result = f.result()
                print(json.dumps({'completed': result}, ensure_ascii=False), flush=True)
        return
    audit = json.loads((OUT / 'deployment_research.json').read_text(encoding='utf-8'))
    groups = {}
    for n, row in enumerate(audit['files'], 1):
        groups.setdefault(row['sha256'], []).append(dict(row, n=n))
    chosen = [min(group, key=lambda r: ('(1)' in r['relative_path'], len(r['relative_path']))) for group in groups.values()]
    chosen.sort(key=lambda r: r['n'])
    assert len(chosen) == 57
    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(inspect, chosen):
            rows.append(row)
            header = ' '.join(p['text'][:180].replace('\n', ' ') for p in row['sampled_text_pages'][:4])
            print(json.dumps({'n': row['n'], 'file': row['relative_path'], 'pages': row['page_count'],
                              'outline_count': len(row['outlines']), 'header': header[:600]}, ensure_ascii=False), flush=True)
    dump(OUT / 'source_inventory.json', rows)
    dump(OUT / 'publication_authorization.json', {'user_instruction': '调整完就自己上传',
         'source_root': str(SOURCE), 'file_count': 57, 'skip_exact_duplicates': True,
         'rights_review_status': 'deferred_by_user',
         'files': [{'n': r['n'], 'relative_path': r['relative_path'], 'sha256': r['sha256']} for r in rows]})
    print(json.dumps({'unique_files': len(rows), 'total_pages': sum(r['page_count'] for r in rows)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
