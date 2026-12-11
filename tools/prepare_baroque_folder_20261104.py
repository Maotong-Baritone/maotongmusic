"""Read-only audit of the supplied Baroque scores; retain source bytes and evidence."""
from __future__ import annotations
import argparse
import concurrent.futures
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

sys.path.append('C:/Users/yumao/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/Lib/site-packages')
import fitz
from PIL import Image, ImageDraw
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('C:/Users/yumao/Desktop/巴洛克时期乐谱资料')
OUT = ROOT / 'output/baroque_upload/2026-11-04'
RENDER = ROOT / 'tmp/pdfs/baroque-20261104'

def read(p): return json.loads(p.read_text(encoding='utf-8'))
def save(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()

def inspect(row):
    path = Path(row['source_path'])
    with fitz.open(path) as doc:
        assert not doc.needs_pass, 'PDF requires a password'
        assert len(doc) > 0
        texts = [{'pdf_page': i+1, 'text': p.get_text()} for i,p in enumerate(doc)]
        assert not doc.embfile_count(), 'Embedded files require separate review'
        active = []; warnings = []
        for i in range(1, doc.xref_length()):
            try: obj = doc.xref_object(i)
            except Exception as e:
                warnings.append(dict(xref=i,error=str(e)));continue
            if '/JavaScript' in obj or '/Launch' in obj: active.append(i)
        assert not active, 'Active PDF actions require separate review'
        if warnings:
            other=PdfReader(path,strict=False)
            assert len(other.pages)==len(doc)
            for p in other.pages: assert p.mediabox.width > 0
        result = dict(row, page_count=len(doc), encrypted=bool(doc.is_encrypted),structural_warnings=warnings,
                      pdf_metadata=doc.metadata, outlines=doc.get_toc(),
                      sampled_text_pages=texts[:20]+texts[-2:])
        save(OUT/'evidence'/f'{row["n"]:02d}.json', result)
        save(OUT/'texts'/f'{row["n"]:02d}.json', texts)
        return result

def render(row):
    folder=RENDER/f'{row["n"]:02d}'
    proof=folder/'rendered.json'
    if proof.exists():
        prev=read(proof)
        assert prev['sha256']==row['sha256'] and prev['pages']==row['page_count']
        return prev
    folder.mkdir(parents=True, exist_ok=True)
    previews=OUT/'previews'/f'{row["n"]:02d}'
    previews.mkdir(parents=True, exist_ok=True)
    selected=set(range(min(6,row['page_count'])))|{row['page_count']-1}
    with fitz.open(row['source_path']) as doc:
        for i,page in enumerate(doc):
            pix=page.get_pixmap(matrix=fitz.Matrix(440/max(page.rect.width,page.rect.height),440/max(page.rect.width,page.rect.height)),alpha=False)
            pix.save(str(folder/f'page-{i+1:04d}.jpg'))
            if i in selected:
                scale=1400/max(page.rect.width,page.rect.height)
                page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False).save(str(previews/f'page-{i+1:04d}.jpg'))
    paths=sorted(folder.glob('page-*.jpg'))
    assert len(paths)==row['page_count']
    contacts=previews/'contacts';contacts.mkdir(exist_ok=True)
    for start in range(0,len(paths),48):
        sheet=Image.new('RGB',(6*180,8*245),'#e0e5eb');draw=ImageDraw.Draw(sheet)
        for j,p in enumerate(paths[start:start+48]):
            with Image.open(p) as im:
                im.thumbnail((174,222));x=j%6*180;y=j//6*245
                sheet.paste(im,(x+(180-im.width)//2,y+22))
                draw.text((x+4,y+3),f'#{row["n"]} PDF {start+j+1}',fill='black')
        sheet.save(contacts/f'contact-{start//48+1:02d}.jpg',quality=86)
    sheet=Image.new('RGB',(3*470,3*670),'#e0e5eb');draw=ImageDraw.Draw(sheet)
    for j,i in enumerate(sorted(selected)):
        with Image.open(previews/f'page-{i+1:04d}.jpg') as im:
            im.thumbnail((460,640));x=j%3*470;y=j//3*670
            sheet.paste(im,(x+(470-im.width)//2,y+24))
            draw.text((x+4,y+3),f'#{row["n"]} PDF {i+1}/{row["page_count"]}',fill='black')
    sheet.save(previews/'selected-contact.jpg',quality=88)
    result=dict(n=row['n'],sha256=row['sha256'],pages=len(paths),contact_sheets=(len(paths)+47)//48,
                inspection_scope='all_pages_rendered_pending_visual_review')
    save(proof,result)
    return result

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--render',action='store_true');args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    baseline=OUT/'baseline'
    if not baseline.exists():
        baseline.mkdir()
        for name in ('data.json','logs.json','storage-manifest.json','literature.json','site-config.json'):
            shutil.copyfile(ROOT/name,baseline/name)
        with sqlite3.connect(ROOT/'submissions.db') as src,sqlite3.connect(baseline/'submissions.db') as dst: src.backup(dst)
        save(baseline/'summary.json',dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),scores=len(read(ROOT/'data.json')),logs=len(read(ROOT/'logs.json'))))
    existing=defaultdict(list)
    catalog={r['public_id']:r for r in read(baseline/'data.json')}
    for item in read(baseline/'storage-manifest.json')['entries']:
        existing[item['sha256']].append(dict(public_id=item['public_id'],title=catalog.get(item['public_id'],{}).get('title',''),catalog_present=item['public_id'] in catalog))
    paths=sorted((p for p in SOURCE.rglob('*') if p.is_file()),key=lambda p:p.relative_to(SOURCE).as_posix().casefold())
    rows=[dict(n=n,source_path=str(p),relative_path=p.relative_to(SOURCE).as_posix(),file_size=p.stat().st_size,sha256=sha(p)) for n,p in enumerate(paths,1)]
    seen={};chosen=[];skipped=[]
    for row in rows:
        if Path(row['source_path']).suffix.lower()!='.pdf':skipped.append(dict(row,reason='reference_image'));continue
        if row['sha256'] in existing:skipped.append(dict(row,reason='existing_exact_hash',matches=existing[row['sha256']]));continue
        if row['sha256'] in seen:skipped.append(dict(row,reason='folder_exact_hash',kept=seen[row['sha256']]));continue
        seen[row['sha256']]=row['n'];chosen.append(row)
    audit=dict(source_root=str(SOURCE),source_files=rows,selected=chosen,skipped=skipped)
    if (OUT/'audit.json').exists():assert read(OUT/'audit.json')==audit,'Source files changed'
    save(OUT/'audit.json',audit)
    inventory=[];failures=[]
    for row in chosen:
        try:
            detail=inspect(row);inventory.append(detail)
            print(json.dumps(dict(n=row['n'],file=row['relative_path'],pages=detail['page_count'],header=' '.join(t['text'][:160] for t in detail['sampled_text_pages'][:3])[:400]),ensure_ascii=False),flush=True)
        except Exception as e:failures.append(dict(row,error=str(e)))
    save(OUT/'source_inventory.json',inventory);save(OUT/'failures.json',failures)
    print(json.dumps(dict(files=len(rows),candidates=len(inventory),pages=sum(r['page_count'] for r in inventory),skipped=[dict(n=r['n'],file=r['relative_path'],reason=r['reason']) for r in skipped],failures=failures),ensure_ascii=False),flush=True)
    if args.render:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            for result in pool.map(render,inventory):print('Rendered '+str(result['n'])+': '+str(result['pages'])+' pages',flush=True)

if __name__=='__main__':main()
