"""Audit and render the explicitly supplied foreign vocal-book folder."""
import concurrent.futures
import hashlib
import json
from pathlib import Path

import prepare_full_scores as prepare

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path('C:/Users/yumao/Desktop/Sheetmusic/书/外国声乐作品书籍')
OUT=ROOT/'output/local_sheetmusic/2026-10-29/foreign_vocal_books'
prepare.SOURCE=SOURCE
prepare.OUT=OUT
prepare.RENDER=ROOT/'tmp/pdfs/foreign-vocal-books'


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    paths=sorted(SOURCE.rglob('*.pdf'),key=lambda p:p.relative_to(SOURCE).as_posix().casefold())
    manifest=read(ROOT/'storage-manifest.json')['entries']
    existing={r['sha256']:dict(library='scores',public_id=r['public_id']) for r in manifest}
    existing.update({r['sha256']:dict(library='literature',public_id=r['id']) for r in read(ROOT/'literature.json')['documents']})
    rows=[]
    for n,path in enumerate(paths,1):
        rows.append(dict(n=n,relative_path=path.relative_to(SOURCE).as_posix(),file_size=path.stat().st_size,sha256=digest(path),source_path=str(path)))
    groups={}
    for row in rows:groups.setdefault(row['sha256'],[]).append(row)
    selected=[];skipped=[]
    for sha,group in groups.items():
        keep=min(group,key=lambda r:(len(r['relative_path']),r['relative_path']))
        if sha in existing:
            skipped.extend(dict(r,reason='existing_library_exact_hash',existing=existing[sha]) for r in group)
        else:
            selected.append(keep)
            skipped.extend(dict(r,reason='exact_duplicate_in_folder',kept=keep['relative_path']) for r in group if r is not keep)
    selected.sort(key=lambda r:r['n'])
    (OUT/'audit.json').write_text(json.dumps(dict(source_root=str(SOURCE),source_files=rows,selected=selected,skipped=skipped),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'source_files':len(rows),'unique_hashes':len(groups),'new_candidates':len(selected),'skipped':len(skipped),
                     'skips':[dict(n=r['n'],path=r['relative_path'],reason=r['reason']) for r in skipped],
                     'over_100_mib':[dict(n=r['n'],path=r['relative_path'],MiB=round(r['file_size']/1024**2,2)) for r in selected if r['file_size']>100*1024**2]},ensure_ascii=False),flush=True)
    inspected=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(prepare.inspect,selected):
            inspected.append(row)
            print(json.dumps({'n':row['n'],'pages':row['page_count'],'path':row['relative_path'],'header':' '.join(t['text'][:200] for t in row['sampled_text_pages'][:6])[:1000]},ensure_ascii=False),flush=True)
    (OUT/'source_inventory.json').write_text(json.dumps(inspected,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for n in pool.map(prepare.selected_previews,inspected):print('Selected previews ready: '+str(n),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(prepare.render_all,inspected):print(json.dumps(result),flush=True)


if __name__=='__main__':main()
