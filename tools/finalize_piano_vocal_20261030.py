"""Verify preservation, record the live publication and retire this task's renders."""
import argparse
import base64
import hashlib
import html
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from prepare_piano_vocal_20261030 import OUT as BASE,ROOT,RENDER,SOURCE,NAMES
from prepare_book_folder_20261030 import read,save,sha
sys.path.insert(0,str(ROOT))
import website_sync

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--cleanup-own-renders',action='store_true');args=parser.parse_args()
    baseline=BASE/'baseline';audit=read(BASE/'audit.json');metadata=read(BASE/'metadata.json')
    scores=read(ROOT/'data.json');literature=read(ROOT/'literature.json');logs=read(ROOT/'logs.json');manifest=read(ROOT/'storage-manifest.json')
    before_scores=read(baseline/'data.json');before_lit=read(baseline/'literature.json');before_logs=read(baseline/'logs.json')
    assert len(before_scores)==5581 and len(scores)==5786 and scores[205:]==before_scores
    assert len(literature['documents'])==25 and literature['documents'][2:]==before_lit['documents']
    assert len(logs)==221 and logs[22:]==before_logs and len(before_logs)==199
    expected=[]
    for number in range(1,22):
        path=BASE/'batches'/f'{number:02d}'/'publication.json';receipt=read(path)
        assert receipt['public_pdf_verified_count']==receipt['authorized_count']==len(receipt['files'])
        assert receipt['storage_verified_count']==receipt['authorized_count']
        expected.extend(receipt['files'])
    lit_receipt=read(BASE/'literature/publication.json');assert lit_receipt['public_pdf_verified_count']==2
    assert len(expected)==205 and {r['public_id'] for r in expected}=={r['public_id'] for r in scores[:205]}
    old_manifest={r['public_id']:r for r in read(baseline/'storage-manifest.json')['entries']};new_manifest={r['public_id']:r for r in manifest['entries']}
    assert len(new_manifest)==5787 and all(new_manifest[k]==v for k,v in old_manifest.items())
    for row in expected:assert sha(ROOT/'scores'/row['filename'])==row['sha256']
    expected_sources={r['source_path'] for r in audit['source_files']}
    now_sources={str(SOURCE/name) for name in NAMES}|{str(p) for p in (SOURCE/'钢琴谱').rglob('*') if p.is_file()}
    assert now_sources==expected_sources and len(expected_sources)==210
    assert all(Path(r['source_path']).stat().st_size==r['file_size'] and sha(Path(r['source_path']))==r['sha256'] for r in audit['source_files'])
    assert (ROOT/'site-config.json').read_bytes()==(baseline/'site-config.json').read_bytes()
    current_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    assert current_commit==read(baseline/'summary.json')['commit'],'Daily publication must not require a new Git commit'
    dbs=[sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) for p in (baseline/'submissions.db',ROOT/'submissions.db')]
    try:
        original=dbs[0].execute('SELECT * FROM submissions ORDER BY id').fetchall();assert original==dbs[1].execute('SELECT * FROM submissions ORDER BY id').fetchall() and len(original)==1
        columns='item_id,public_id,title,composer,category,filename,status,source_submission_id,is_current'
        before=dbs[0].execute('SELECT '+columns+' FROM catalog_items ORDER BY item_id').fetchall();after=dbs[1].execute('SELECT '+columns+' FROM catalog_items ORDER BY item_id').fetchall();after_map={r[0]:r for r in after}
        assert len(after)==len(before)+205 and all(after_map[r[0]]==r for r in before)
    finally:
        for db in dbs:db.close()
    success=website_sync.read_receipt(ROOT);assert success['status']=='verified_live' and success['score_count']==5786 and success['document_count']==25 and website_sync.local_status(ROOT)['synced']
    browser=read(BASE/'browser_verification.json');assert browser['score_count']==5786 and browser['document_count']==25 and browser['nadia_distinct_from_lili'] and browser['domenico_distinct_from_alessandro'] and browser['covers_loaded']
    checks=BASE/'render_checks';checks.mkdir(exist_ok=True)
    for row in read(BASE/'source_inventory.json'):
        proof=RENDER/f'{row["n"]:02d}'/'rendered.json';archive=checks/f'{row["n"]:02d}.json'
        if proof.exists():shutil.copyfile(proof,archive)
        verified=read(archive);assert verified['sha256']==row['sha256'] and verified['pages']==row['page_count']
    report=dict(status='verified_live',source_files=210,score_additions=205,literature_additions=2,skipped_exact_binary_duplicates=2,skipped_identical_decoded_pdf=1,published_pages=20352,rendered_pages_including_visual_duplicate=20375,score_pages=19851,literature_pages=501,score_total=5786,literature_total=25,logs_total=221,public_pdf_verified_count=207,source_files_unchanged=True,existing_scores_unchanged=True,existing_literature_unchanged=True,original_submission_preserved=True,website_revision=success['revision'],published_at=success['published_at'],site='https://maotong.me/maotongmusic/',git_commit_unchanged=current_commit,publication_method='R2 immutable release and current pointer; no GitHub data deployment',rights_confirmed=False,rights_review_status='deferred_by_user',anomalies=read(BASE/'page_anomalies.json'),browser_verification=browser)
    save(BASE/'publication.json',report)
    for number in range(1,22):
        path=BASE/'batches'/f'{number:02d}'/'publication.json';receipt=read(path);receipt.update(website_status='verified_live',website_revision=success['revision'],website_published_count=receipt['authorized_count'],browser_verified=True);save(path,receipt)
    lit_receipt.update(status='verified_live',website_status='verified_live',website_revision=success['revision'],browser_verified=True);save(BASE/'literature/publication.json',lit_receipt)
    source_map={r['n']:r for r in audit['source_files']};new_rows=[]
    for meta in metadata['entries']+metadata['literature']:
        row=source_map[meta['n']];new_rows.append('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in (meta['n'],row['relative_path'],meta['title'],meta.get('composer','；'.join(a['name'] for a in meta.get('authors',[]))),meta.get('category','音乐文献'),meta.get('language','／'.join(meta.get('languages',[]))),meta.get('notes','')) )+'</tr>')
    skipped=audit['skipped']+[dict(source_map[130],reason='逐页内容流与图像解码后完全相同，保留129')]
    summary='已上线：205份乐谱、2份音乐文献，共20,352页；跳过3份重复文件。曲库共5,786份乐谱、25份文献。原有条目、199条历史日志、用户投稿及210份原始文件均已保留。'
    notes='文件名Elégy boulanger实际为Nadia Boulanger的Le couteau，与另一文件完全相同；未虚构新增Élégie。双钢琴、四手联弹、管风琴及非钢琴内容按实际分类。外文说明与译配歌词不计为器乐语言或原文多语种。未署名小步舞曲、旧版归属存疑及3份扫描异常已在条目注明。'
    skip_html=''.join('<li>'+html.escape(r['relative_path'])+'：'+html.escape(r['reason'])+'</li>' for r in skipped)
    body='<!doctype html><html lang="zh"><meta charset="utf-8"><title>钢琴与声乐资料上传核验</title><style>body{font:16px system-ui;max-width:1600px;margin:32px auto;padding:0 24px;line-height:1.6}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccd2da;padding:8px;vertical-align:top}th{background:#edf4f7}td:nth-child(2){max-width:250px;overflow-wrap:anywhere}h1{font-size:26px}img{max-width:100%}</style><h1>钢琴与声乐资料上传核验</h1><p>'+summary+'</p><p>'+notes+'</p><p>通过对象存储目录快照与指针同步，未进行GitHub数据部署。全部207份公开PDF已校验完整字节SHA-256；逐页渲染不等于逐小节校勘。</p><h2>跳过的重复文件</h2><ul>'+skip_html+'</ul><h2>本次条目</h2><table><thead><tr><th>编号</th><th>原文件</th><th>条目</th><th>作曲家／文献作者</th><th>分类</th><th>原文语言</th><th>说明</th></tr></thead><tbody>'+''.join(new_rows)+'</tbody></table><p>本报告保存在本地，包含来源路径，不属于网站发布内容。</p></html>'
    (BASE/'report.html').write_text(body,encoding='utf-8')
    if args.cleanup_own_renders and RENDER.exists():
        resolved=RENDER.resolve();assert resolved==ROOT/'tmp/pdfs/piano-vocal-20261030' and resolved.is_relative_to(ROOT/'tmp/pdfs')
        shutil.rmtree(resolved);report['temporary_page_renders_removed']=True;save(BASE/'publication.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('browser_verification','anomalies')},ensure_ascii=False))

if __name__=='__main__':main()
