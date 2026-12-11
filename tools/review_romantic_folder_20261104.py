"""Generate compact bibliographic and whole-document inspection sheets."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw
import fitz
from prepare_romantic_folder_20261104 import OUT, RENDER, read, save

def headers():
    rows=read(OUT/'source_inventory.json');base=OUT/'header_review';base.mkdir(exist_ok=True)
    for start in range(0,len(rows),6):
        target=base/f'{start//6+1:02d}.jpg'
        if target.exists():continue
        sheet=Image.new('RGB',(3*440,6*640),'#e0e5eb');draw=ImageDraw.Draw(sheet)
        for k,row in enumerate(rows[start:start+6]):
            with fitz.open(row['source_path']) as doc:
                for j,page_index in enumerate([0,min(1,len(doc)-1),len(doc)-1]):
                    page=doc[page_index];scale=850/max(page.rect.width,page.rect.height)
                    pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False)
                    im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples);im.thumbnail((432,610))
                    x=j*440;y=k*640;sheet.paste(im,(x+(440-im.width)//2,y+25))
                    draw.text((x+4,y+3),f'#{row["n"]:02d} PDF {page_index+1}/{len(doc)}',fill='black')
        sheet.save(target,quality=91)
        print('Header sheet '+target.name,flush=True)

def contacts():
    rows=read(OUT/'source_inventory.json');base=OUT/'global_contacts';base.mkdir(exist_ok=True)
    pages=[dict(n=r['n'],page=i+1,path=str(RENDER/f'{r["n"]:02d}'/f'page-{i+1:04d}.jpg')) for r in rows for i in range(r['page_count'])]
    index=[]
    for start in range(0,len(pages),100):
        target=base/f'{start//100+1:02d}.jpg';index.append(dict(sheet=target.name,pages=[{k:r[k] for k in ('n','page')} for r in pages[start:start+100]]))
        if target.exists():continue
        sheet=Image.new('RGB',(10*126,10*178),'#e0e5eb');draw=ImageDraw.Draw(sheet)
        for k,row in enumerate(pages[start:start+100]):
            with Image.open(row['path']) as original:
                im=original.copy();im.thumbnail((120,158));x=k%10*126;y=k//10*178
                sheet.paste(im,(x+(126-im.width)//2,y+20));draw.text((x+3,y+2),f'{row["n"]:02d}/{row["page"]}',fill='black')
        sheet.save(target,quality=88)
    save(base/'index.json',index);print('Contact sheets',len(index),'pages',len(pages),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--headers',action='store_true');args=parser.parse_args()
    headers() if args.headers else contacts()
