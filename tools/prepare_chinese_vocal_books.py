"""Read-only audit of the user-selected Chinese vocal scorebooks."""
import json
import concurrent.futures
import shutil
import sqlite3
import subprocess
from pathlib import Path

import prepare_foreign_vocal_books as audit

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path('C:/Users/yumao/Desktop/Sheetmusic/书/中国声乐作品书籍')
OUT=ROOT/'output/local_sheetmusic/2026-10-29/chinese_vocal_books'
RENDER=ROOT/'tmp/pdfs/chinese-vocal-books'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    baseline=OUT/'baseline'
    if not baseline.exists():
        baseline.mkdir()
        names=['data.json','logs.json','storage-manifest.json','literature.json','site-config.json']
        for name in names:shutil.copyfile(ROOT/name,baseline/name)
        with sqlite3.connect(ROOT/'submissions.db') as source,sqlite3.connect(baseline/'submissions.db') as target:source.backup(target)
        info=dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                  scores=len(audit.read(ROOT/'data.json')),literature=len(audit.read(ROOT/'literature.json')['documents']),
                  logs=len(audit.read(ROOT/'logs.json')))
        (baseline/'summary.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    audit.SOURCE=SOURCE;audit.OUT=OUT
    audit.prepare.SOURCE=SOURCE;audit.prepare.OUT=OUT;audit.prepare.RENDER=RENDER
    # Cache successful inspection separately so a malformed source cannot stop
    # the remaining requested books from being reviewed.
    audit_path=OUT/'audit.json'
    if not audit_path.exists():
        audit.main()
        return
    selected=audit.read(audit_path)['selected'];rows=[];failures=[]
    for row in selected:
        cached=OUT/'evidence'/f'{row["n"]:02d}.json'
        try:
            detail=audit.read(cached) if cached.exists() else audit.prepare.inspect(row)
            assert detail['sha256']==row['sha256']
            rows.append(detail)
        except Exception as exc:
            failures.append(dict(row,error=type(exc).__name__,detail=str(exc),status='held_unreadable_source'))
    for name,value in [('source_inventory.json',rows),('unreadable_sources.json',failures)]:
        (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(readable=len(rows),held=len(failures),total_pages=sum(r['page_count'] for r in rows))),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for n in pool.map(audit.prepare.selected_previews,rows):print('Selected previews ready: '+str(n),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(audit.prepare.render_all,rows):print(json.dumps(result),flush=True)


if __name__=='__main__':main()
