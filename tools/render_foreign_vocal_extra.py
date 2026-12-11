"""Render bounded additional evidence pages from this user's source folder."""
import concurrent.futures
import json
import shutil
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/local_sheetmusic/2026-10-29/foreign_vocal_books'
ROWS={r['n']:r for r in json.loads((OUT/'source_inventory.json').read_text(encoding='utf-8'))}

def render(pair):
    n,page=pair;target=OUT/'previews'/f'{n:02d}'/f'page-{page:04d}.jpg'
    assert 1<=page<=ROWS[n]['page_count']
    if not target.exists():
        r=subprocess.run([shutil.which('pdftoppm'),'-f',str(page),'-l',str(page),'-singlefile','-scale-to','1600','-jpeg','-jpegopt','quality=85',ROWS[n]['source_path'],str(target.with_suffix(''))],capture_output=True,timeout=90)
        assert r.returncode==0, f'Could not render {n}:{page}'
    return str(target)

if __name__=='__main__':
    import sys
    pairs=[tuple(map(int,arg.split(':'))) for arg in sys.argv[1:]]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(render,pairs):print(result,flush=True)
