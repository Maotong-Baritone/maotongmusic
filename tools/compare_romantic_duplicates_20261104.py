"""Compare identified same-edition files without modifying source PDFs."""
import hashlib
from pathlib import Path
import fitz
from PIL import Image, ImageChops, ImageStat
from prepare_romantic_folder_20261104 import ROOT, OUT, read, save

PAIRS={8:'dd4ae6d4-b6d1-46ca-808d-d4e1a6440cc3',12:'7e7da903-3ed5-434d-beb9-439b322259e5',20:'7a5b0248-dc5e-406d-a35d-6be8c9a5adc2',22:'8fcb3e7e-445d-40a2-aa6b-5365ef8fc506'}

def render(page):
    scale=650/max(page.rect.width,page.rect.height)
    p=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY,alpha=False)
    im=Image.frombytes('L',(p.width,p.height),p.samples)
    bounds=im.point(lambda v:255 if v<180 else 0).getbbox()
    return im.crop(bounds).resize((256,384))

def compare(a,b):
    with fitz.open(a) as left,fitz.open(b) as right:
        assert len(left)==len(right)
        scores=[]
        for i in range(len(left)):
            l=render(left[i]);r=render(right[i]);diff=ImageStat.Stat(ImageChops.difference(l,r)).mean[0]/255
            scores.append(round(diff,6))
        return dict(pages=len(scores),mean_difference=round(sum(scores)/len(scores),6),maximum_difference=max(scores),page_differences=scores)

def main():
    inv={r['n']:r for r in read(OUT/'source_inventory.json')};catalog={r['public_id']:r for r in read(OUT/'baseline/data.json')};results=[]
    for n,public_id in PAIRS.items():
        row=catalog[public_id];result=dict(n=n,existing_public_id=public_id,existing_title=row['title'],existing_filename=row['filename'],**compare(inv[n]['source_path'],ROOT/'scores'/row['filename']))
        results.append(result);print({k:v for k,v in result.items() if k!='page_differences'},flush=True)
    result=dict(n=42,folder_duplicate_of=65,**compare(inv[42]['source_path'],inv[65]['source_path']));results.append(result);print({k:v for k,v in result.items() if k!='page_differences'},flush=True)
    save(OUT/'equivalence_comparison.json',results)

if __name__=='__main__':main()
