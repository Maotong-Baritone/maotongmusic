"""Inspect the known Haydn PDF container without executing or republishing attachments."""
import hashlib
from pathlib import Path
from prepare_classical_folder_20261104 import OUT, RENDER, read, save, audit
import fitz
from PIL import Image, ImageDraw

def active_actions(doc):
    return [i for i in range(1,doc.xref_length()) if any(s in doc.xref_object(i) for s in ('/JavaScript','/Launch'))]

def main():
    row=next(r for r in read(OUT/'audit.json')['source_files'] if r['n']==13)
    assert row['sha256']=='6eccee98b5d7608ac24ace881e4bbd0a7653605c12051500d572acdb2e37c1f2'
    embedded=[];page_images=[]
    with fitz.open(row['source_path']) as doc:
        assert len(doc)==44 and not doc.needs_pass and not active_actions(doc)
        for i in range(doc.embfile_count()):
            info=doc.embfile_info(i);data=doc.embfile_get(i)
            item=dict(name=info['name'],size=len(data),sha256=hashlib.sha256(data).hexdigest())
            if info['name'].lower().endswith('.mus'):
                assert data.startswith(b'ENIGMA BINARY FILE') and b'Finale(R) 2006' in data[:150]
                item.update(type='Finale_MUS_data',execution='not_executed')
            else:
                assert info['name'].lower().endswith('.pdf') and data.startswith(b'%PDF-')
                with fitz.open(stream=data,filetype='pdf') as child:
                    assert not child.needs_pass and not child.embfile_count() and not active_actions(child)
                    item.update(type='PDF_part',pages=len(child))
                    for j,page in enumerate(child):
                        pix=page.get_pixmap(matrix=fitz.Matrix(620/max(page.rect.width,page.rect.height),620/max(page.rect.width,page.rect.height)),alpha=False)
                        im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
                        page_images.append((f'Attachment {i+1} p{j+1}',im))
            embedded.append(item)
        texts=[dict(pdf_page=i+1,text=p.get_text()) for i,p in enumerate(doc)]
        result=dict(row,page_count=len(doc),encrypted=False,structural_warnings=[],pdf_metadata=doc.metadata,outlines=doc.get_toc(),sampled_text_pages=texts[:20]+texts[-2:],embedded_review=embedded)
    save(OUT/'evidence/13.json',result);save(OUT/'texts/13.json',texts)
    save(OUT/'embedded_review/manifest.json',dict(entries=embedded,pdf_pages=sum(x.get('pages',0) for x in embedded),handling='仅检查并保留原PDF容器，附件不执行、不拆出另行入库'))
    base=OUT/'embedded_review';base.mkdir(exist_ok=True)
    for start in range(0,len(page_images),24):
        sheet=Image.new('RGB',(6*220,4*330),'#e0e5eb');draw=ImageDraw.Draw(sheet)
        for k,(label,im) in enumerate(page_images[start:start+24]):
            im.thumbnail((212,300));x=k%6*220;y=k//6*330
            sheet.paste(im,(x+(220-im.width)//2,y+25));draw.text((x+3,y+3),label,fill='black')
        sheet.save(base/f'{start//24+1:02d}.jpg',quality=90)
    rows=read(OUT/'source_inventory.json');rows=[r for r in rows if r['n']!=13]+[result]
    save(OUT/'source_inventory.json',sorted(rows,key=lambda r:r['n']))
    save(OUT/'structural_review_resolved.json',dict(n=13,initial_error='Embedded files require separate review',status='reviewed_container',attachments=11,pdf_attachment_pages=len(page_images)))
    audit.render(result)
    print('Reviewed 44 main pages and',len(page_images),'embedded PDF pages; 6 MUS data files retained unexecuted')

if __name__=='__main__':main()
