"""Verify this publication and preservation of earlier catalog and source files."""
import argparse
import html
import json
import math
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from prepare_choral_folder_20261031 import OUT as BASE,ROOT,RENDER,SOURCE
from prepare_book_folder_20261030 import read,save,sha
sys.path.insert(0,str(ROOT))
import website_sync

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--cleanup-own-renders',action='store_true');args=parser.parse_args()
    baseline=BASE/'baseline';audit=read(BASE/'audit.json');metadata=read(BASE/'metadata.json')['entries'];count=len(metadata)
    scores=read(ROOT/'data.json');literature=read(ROOT/'literature.json');logs=read(ROOT/'logs.json');manifest=read(ROOT/'storage-manifest.json')
    old_scores=read(baseline/'data.json');old_lit=read(baseline/'literature.json');old_logs=read(baseline/'logs.json')
    batches=math.ceil(count/10)
    assert count==83 and len(old_scores)==5786 and len(scores)==5869 and scores[count:]==old_scores
    assert literature==old_lit and len(literature['documents'])==25
    assert len(old_logs)==221 and len(logs)==230 and logs[batches:]==old_logs
    expected=[]
    for number in range(1,batches+1):
        receipt=read(BASE/'batches'/f'{number:02d}'/'publication.json')
        assert receipt['public_pdf_verified_count']==receipt['storage_verified_count']==receipt['authorized_count']==len(receipt['files'])
        expected.extend(receipt['files'])
    assert len(expected)==count and {r['public_id'] for r in expected}=={r['public_id'] for r in scores[:count]}
    before_manifest={r['public_id']:r for r in read(baseline/'storage-manifest.json')['entries']};now_manifest={r['public_id']:r for r in manifest['entries']}
    assert len(now_manifest)==len(before_manifest)+count==5870 and all(now_manifest[k]==v for k,v in before_manifest.items())
    for row in expected:assert sha(ROOT/'scores'/row['filename'])==row['sha256']
    expected_sources={r['source_path'] for r in audit['source_files']};now_sources={str(p) for p in SOURCE.rglob('*') if p.is_file()}
    assert expected_sources==now_sources and len(expected_sources)==87
    assert all(Path(r['source_path']).stat().st_size==r['file_size'] and sha(Path(r['source_path']))==r['sha256'] for r in audit['source_files'])
    assert (ROOT/'site-config.json').read_bytes()==(baseline/'site-config.json').read_bytes()
    current_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();assert current_commit==read(baseline/'summary.json')['commit']
    dbs=[sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) for p in (baseline/'submissions.db',ROOT/'submissions.db')]
    try:
        original=dbs[0].execute('SELECT * FROM submissions ORDER BY id').fetchall();assert len(original)==1 and original==dbs[1].execute('SELECT * FROM submissions ORDER BY id').fetchall()
        columns='item_id,public_id,title,composer,category,filename,status,source_submission_id,is_current'
        before=dbs[0].execute('SELECT '+columns+' FROM catalog_items ORDER BY item_id').fetchall();after=dbs[1].execute('SELECT '+columns+' FROM catalog_items ORDER BY item_id').fetchall();after_map={r[0]:r for r in after}
        assert len(after)==len(before)+count and all(after_map[r[0]]==r for r in before)
    finally:
        for db in dbs:db.close()
    success=website_sync.read_receipt(ROOT);assert success['status']=='verified_live' and success['score_count']==5869 and success['document_count']==25 and website_sync.local_status(ROOT)['synced']
    browser=read(BASE/'browser_verification.json');assert browser['score_count']==5869 and browser['document_count']==25 and browser['new_language_filters_verified'] and browser['composer_navigation_verified'] and browser['score_download_link_verified']
    checks=BASE/'render_checks';checks.mkdir(exist_ok=True)
    for row in read(BASE/'source_inventory.json'):
        proof=RENDER/f'{row["n"]:02d}'/'rendered.json';archive=checks/f'{row["n"]:02d}.json'
        if proof.exists():shutil.copyfile(proof,archive)
        verified=read(archive);assert verified['sha256']==row['sha256'] and verified['pages']==row['page_count']
    report=dict(status='verified_live',source_files=87,score_additions=count,literature_additions=0,skipped_exact_duplicates=4,published_pages=865,published_bytes=843213100,score_total=5869,literature_total=25,logs_total=230,public_pdf_verified_count=count,source_files_unchanged=True,existing_scores_unchanged=True,existing_literature_unchanged=True,original_submission_preserved=True,website_revision=success['revision'],published_at=success['published_at'],site='https://maotong.me/maotongmusic/',git_commit_unchanged=current_commit,publication_method='R2 immutable release and current pointer; no GitHub data deployment',rights_confirmed=False,rights_review_status='deferred_by_user',anomalies=read(BASE/'page_anomalies.json'),browser_verification=browser)
    save(BASE/'publication.json',report)
    for number in range(1,batches+1):
        path=BASE/'batches'/f'{number:02d}'/'publication.json';receipt=read(path);receipt.update(website_status='verified_live',website_revision=success['revision'],website_published_count=receipt['authorized_count'],browser_verified=True);save(path,receipt)
    source_map={r['n']:r for r in audit['source_files']};new_rows=[]
    for meta in metadata:
        row=source_map[meta['n']]
        new_rows.append('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in (meta['n'],row['relative_path'],meta['title'],meta['composer'],meta['voice_types'],meta['language'],meta['notes']))+'</tr>')
    skip_html=''.join('<li>'+html.escape(r['relative_path'])+'：'+html.escape('曲库已存在完全相同的PDF' if r['reason']=='existing_library_exact_hash' else '文件夹内完全重复，保留'+r['kept'])+'</li>' for r in audit['skipped'])
    body='<!doctype html><html lang="zh"><meta charset="utf-8"><title>合唱文件夹上传核验</title><style>body{font:16px system-ui;max-width:1600px;margin:32px auto;padding:0 24px;line-height:1.6}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccd2da;padding:8px;vertical-align:top}th{background:#edf4f7}td:nth-child(2){max-width:230px;overflow-wrap:anywhere}h1{font-size:26px}</style><h1>合唱文件夹上传核验</h1><p>已上线83份PDF，共865页，跳过4份完全重复文件。曲库共5,869份乐谱、25份文献。</p><p>87份原始文件、此前5,786份乐谱、25份文献、221条日志与原始投稿均保持不变。本次所有PDF均已逐份核对公开下载字节SHA-256；逐页渲染不等于逐小节校勘。</p><p>原文演唱语言与翻译、译配分开。科萨语、聪加语、立陶宛语、拉脱维亚语、斯洛伐克语、希伯来语已补入后台选项；真正原文本身混用语言的作品仍标多语种。独唱圣母颂按实际归入宗教声乐作品。</p><p>《The Ravens’ Tears》有重页并缺原印刷页8、9，已在标题和说明标注。《四海》含一张重复扫描页；《紫竹调》无署名和歌词，按原文件收录并明确说明。含批注扫描、不同排谱和不同调性的版本保留并区分。</p><h2>跳过的重复文件</h2><ul>'+skip_html+'</ul><h2>本次条目</h2><table><thead><tr><th>编号</th><th>原文件</th><th>条目</th><th>作曲家</th><th>实际编制</th><th>原文语言</th><th>说明</th></tr></thead><tbody>'+''.join(new_rows)+'</tbody></table><p>本报告仅存本地，来源路径未随目录快照公开。发布通过现有对象存储目录快照与指针完成，无须GitHub数据部署。</p></html>'
    (BASE/'report.html').write_text(body,encoding='utf-8')
    if args.cleanup_own_renders and RENDER.exists():
        resolved=RENDER.resolve();assert resolved==ROOT/'tmp/pdfs/choral-folder-20261031' and resolved.is_relative_to(ROOT/'tmp/pdfs')
        shutil.rmtree(resolved);report['temporary_page_renders_removed']=True;save(BASE/'publication.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('browser_verification','anomalies')},ensure_ascii=False))

if __name__=='__main__':main()
