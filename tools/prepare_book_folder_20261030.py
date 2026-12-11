"""Audit only the current user-selected book folder; preserve all source bytes."""
import concurrent.futures
import hashlib
import json
import shutil
import sqlite3
import subprocess
from pathlib import Path

import prepare_full_scores as pdf

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path('C:/Users/yumao/Desktop/Sheetmusic/书')
OUT=ROOT/'output/local_sheetmusic/2026-10-30/book_folder'
RENDER=ROOT/'tmp/pdfs/book-folder-20261030'


def read(p):return json.loads(p.read_text(encoding='utf-8'))
def save(p,d):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    baseline=OUT/'baseline'
    if not baseline.exists():
        baseline.mkdir()
        for name in ['data.json','logs.json','literature.json','storage-manifest.json','site-config.json']:shutil.copyfile(ROOT/name,baseline/name)
        with sqlite3.connect(ROOT/'submissions.db') as source,sqlite3.connect(baseline/'submissions.db') as dest:source.backup(dest)
        save(baseline/'summary.json',dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),scores=len(read(ROOT/'data.json')),literature=len(read(ROOT/'literature.json')['documents']),logs=len(read(ROOT/'logs.json'))))
    paths=sorted((p for p in SOURCE.rglob('*') if p.is_file()),key=lambda p:p.relative_to(SOURCE).as_posix().casefold())
    existing={r['sha256']:dict(library='scores',id=r['public_id']) for r in read(ROOT/'storage-manifest.json')['entries']}
    existing.update({r['sha256']:dict(library='literature',id=r['id']) for r in read(ROOT/'literature.json')['documents']})
    all_rows=[dict(n=n,relative_path=p.relative_to(SOURCE).as_posix(),source_path=str(p),file_size=p.stat().st_size,sha256=sha(p)) for n,p in enumerate(paths,1)]
    groups={}
    for r in all_rows:groups.setdefault(r['sha256'],[]).append(r)
    selected=[];skipped=[]
    for digest,group in groups.items():
        keep=min(group,key=lambda r:(len(r['relative_path']),r['relative_path']))
        if digest in existing:skipped.extend(dict(r,reason='existing_library_exact_hash',existing=existing[digest]) for r in group)
        else:
            selected.append(keep);skipped.extend(dict(r,reason='exact_duplicate_in_folder',kept=keep['relative_path']) for r in group if r is not keep)
    selected.sort(key=lambda r:r['n'])
    audit=dict(source_root=str(SOURCE),source_files=all_rows,selected=selected,skipped=skipped)
    frozen=OUT/'audit.json'
    if frozen.exists():assert read(frozen)==audit,'Source inventory changed; retain the earlier audit'
    save(frozen,audit);print(json.dumps(dict(source_files=len(all_rows),new_candidates=len(selected),skips=[dict(n=r['n'],file=r['relative_path'],reason=r['reason']) for r in skipped]),ensure_ascii=False),flush=True)
    pdf.SOURCE=SOURCE;pdf.OUT=OUT;pdf.RENDER=RENDER
    rows=[];failures=[]
    for r in selected:
        if Path(r['source_path']).suffix.lower()!='.pdf':failures.append(dict(r,error='Unsupported file type'));continue
        try:
            cached=OUT/'evidence'/f'{r["n"]:02d}.json'
            detail=read(cached) if cached.exists() else pdf.inspect(r)
            assert detail['sha256']==r['sha256'];rows.append(detail)
            print(json.dumps(dict(n=r['n'],file=r['relative_path'],pages=detail['page_count'],header=' '.join(t['text'][:240] for t in detail['sampled_text_pages'][:7])[:1300]),ensure_ascii=False),flush=True)
        except Exception as e:failures.append(dict(r,error=type(e).__name__,detail=str(e)))
    save(OUT/'source_inventory.json',rows);save(OUT/'unreadable_sources.json',failures)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for n in pool.map(pdf.selected_previews,rows):print('Selected previews ready: '+str(n),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(pdf.render_all,rows):print(json.dumps(result),flush=True)


if __name__=='__main__':main()
