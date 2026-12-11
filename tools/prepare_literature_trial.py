"""Read and render three supplied literature samples without changing their PDFs."""
import concurrent.futures
import hashlib
import json
from pathlib import Path

from prepare_full_scores import inspect, selected_previews, render_all
import prepare_full_scores as prepare

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('C:/Users/yumao/Desktop/Sheetmusic/书')
OUT = ROOT / 'output/literature_trial/2026-10-29'
prepare.SOURCE = SOURCE
prepare.OUT = OUT
prepare.RENDER = ROOT / 'tmp/pdfs/literature-trial'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    patterns = ['论瓦格纳与马勒*.pdf', 'dokumen.pub_concise-introduction-to-tonal-harmony*.pdf',
                '**/The interpretation of French song*.pdf']
    rows = []
    for n, pattern in enumerate(patterns, 1):
        matches = list(SOURCE.glob(pattern))
        assert len(matches) == 1
        p = matches[0]
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        row = inspect({'n': n, 'relative_path': p.relative_to(SOURCE).as_posix(), 'sha256': h, 'file_size': p.stat().st_size})
        rows.append(row)
        print(json.dumps({'n': n, 'pages': row['page_count'], 'MiB': round(row['file_size']/1024**2,2),
                          'first_text': [v['text'][:1700] for v in row['sampled_text_pages'][:9]]}, ensure_ascii=False), flush=True)
    (OUT / 'source_inventory.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for n in pool.map(selected_previews, rows):
            print('Selected previews ready: '+str(n), flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for evidence in pool.map(render_all, rows):
            print(json.dumps(evidence), flush=True)


if __name__ == '__main__':
    main()
