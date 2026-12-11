"""Finalize the book-folder publication audit without touching original files."""
import argparse
import hashlib
import html
import json
import shutil
import sqlite3
from datetime import datetime,timezone
from pathlib import Path
import deploy_local_full_scores as git_tools

ROOT=git_tools.ROOT
BASE=ROOT/'output/local_sheetmusic/2026-10-30/book_folder'
SITE=git_tools.SITE
TMP=ROOT/'tmp/pdfs/book-folder-20261030'


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for part in iter(lambda:f.read(1024*1024),b''):h.update(part)
    return h.hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--cleanup-own-renders',action='store_true');args=parser.parse_args()
    audit=read(BASE/'audit.json');baseline=BASE/'baseline';scores=read(ROOT/'data.json');old_scores=read(baseline/'data.json');manifest=read(ROOT/'storage-manifest.json');old_manifest=read(baseline/'storage-manifest.json');lit=read(ROOT/'literature.json');logs=read(ROOT/'logs.json')
    a=read(BASE/'scores/publication.json');b=read(BASE/'literature/publication.json');metadata=read(BASE/'metadata.json')
    assert a['website_status']==b['website_status']=='verified_live' and a['browser_verified'] and b['browser_verified']
    assert a['public_pdf_verified_count']==3 and b['public_pdf_verified_count']==9 and len(b['public_files'])==31
    assert len(scores)==5175 and scores[3:]==old_scores
    assert len(lit['documents'])==14 and lit['documents'][9:]==read(baseline/'literature.json')['documents']
    assert len(logs)==153 and logs[2:]==read(baseline/'logs.json')
    assert logs[0]['batch_id']==b['batch_id'] and logs[1]['batch_id']==a['batch_id']
    assert (ROOT/'site-config.json').read_bytes()==(baseline/'site-config.json').read_bytes()
    old_entries={r['public_id']:r for r in old_manifest['entries']};current_entries={r['public_id']:r for r in manifest['entries']}
    assert len(current_entries)==5175 and all(current_entries[k]==v for k,v in old_entries.items())
    assert set(current_entries)-set(old_entries)=={r['public_id'] for r in a['files']}
    for row in a['files']:
        assert sha(ROOT/'scores'/row['filename'])==row['sha256']
        assert hashlib.sha256(git_tools.git('show',a['deployment_commit']+':scores/'+row['filename'],binary=True)).hexdigest()==row['sha256']
    assert git_tools.git('rev-parse','HEAD')==git_tools.git('rev-parse','origin/main')==b['deployment_commit']
    assert not git_tools.git('diff','--name-only') and not git_tools.git('diff','--cached','--name-only')
    source=Path(audit['source_root']).resolve();now={p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
    assert now=={r['relative_path'].replace('\\','/') for r in audit['source_files']}
    assert len(now)==14 and all(Path(r['source_path']).is_relative_to(source) and Path(r['source_path']).stat().st_size==r['file_size'] and sha(Path(r['source_path']))==r['sha256'] for r in audit['source_files'])
    connections=[sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) for p in [baseline/'submissions.db',ROOT/'submissions.db']]
    try:
        old_db,new_db=connections
        original_submissions=old_db.execute('SELECT * FROM submissions ORDER BY id').fetchall();current_submissions=new_db.execute('SELECT * FROM submissions ORDER BY id').fetchall();assert original_submissions==current_submissions and len(current_submissions)==1
        columns='item_id,public_id,title,composer,category,filename,status,source_submission_id,is_current'
        old_rows=old_db.execute('SELECT '+columns+' FROM catalog_items ORDER BY item_id').fetchall();new_rows=new_db.execute('SELECT '+columns+' FROM catalog_items ORDER BY item_id').fetchall();new_map={r[0]:r for r in new_rows}
        assert len(old_rows)==5172 and len(new_rows)==5175 and all(new_map[r[0]]==r for r in old_rows)
    finally:
        for connection in connections:connection.close()
    checks=BASE/'render_checks';checks.mkdir(exist_ok=True);inventory=read(BASE/'source_inventory.json');total_pages=0
    for row in inventory:
        proof=TMP/f'{row["n"]:02d}/rendered.json';archive=checks/f'{row["n"]:02d}.json'
        if proof.exists():shutil.copyfile(proof,archive)
        rendered=read(archive);assert rendered['pages']==row['page_count'] and rendered['sha256']==row['sha256'];total_pages+=row['page_count']
    assert total_pages==2762
    assert len({d['id'] for d in lit['documents'] if d['work_id']=='diction-for-singers'})==3
    cleanup=dict(requested=args.cleanup_own_renders,removed=False)
    if args.cleanup_own_renders and TMP.exists():
        assert TMP.resolve()==Path('C:/Users/yumao/Desktop/maotongmusic/tmp/pdfs/book-folder-20261030').resolve() and TMP.resolve().is_relative_to(ROOT.resolve()/'tmp/pdfs')
        files=[p for p in TMP.rglob('*') if p.is_file()];cleanup.update(files=len(files),bytes=sum(p.stat().st_size for p in files));shutil.rmtree(TMP);cleanup['removed']=True
    receipt=dict(status='complete',verified_at=datetime.now(timezone.utc).isoformat(),source_root=str(source),source_files=14,new_files=12,score_files=3,literature_files=9,pages=2762,skipped_files=audit['skipped'],unreadable_files=0,public_pdf_verified_count=12,public_site_assets_verified=31,score_catalog_total=5175,literature_catalog_total=14,literature_pdf_pages=3847,homepage_logs=153,baseline_scores_unchanged=5172,baseline_literature_unchanged=5,baseline_logs_unchanged=151,original_submissions_unchanged=1,original_files_sha256_unchanged=14,rights_confirmed=False,rights_review_status='deferred_by_user',final_commit=b['deployment_commit'],source_support_commit=a['deployment_commit'],artifact_bytes=b['artifact_bytes'],tracked_worktree_clean=True,temporary_render_cleanup=cleanup,tests=dict(targeted_suite=29,new_literature_data_checks=13,strict_library_errors=0,strict_library_warnings=0,literature_errors=0,pages_public_asset_whitelist='passed'),screenshots=['published-scores.png','published-literature.png'])
    git_tools.dump(BASE/'publication.json',receipt)
    esc=html.escape;items=[]
    for d,m in zip(a['files'],metadata['scores']):items.append(f'<tr><td>乐谱</td><td><a href="{SITE}?score={d["public_id"]}">{esc(d["title"])}</a></td><td>{next(r["page_count"] for r in inventory if r["n"]==m["n"])}</td><td>{esc(m["edition"])}</td></tr>')
    for d in b['files']:items.append(f'<tr><td>文献</td><td><a href="{SITE}literature.html?document={d["id"]}">{esc(d["title"])}</a></td><td>{d["page_count"]}</td><td>{esc(d["edition"])}</td></tr>')
    skips=''.join(f'<li>{esc(d["relative_path"])}：'+('与本批另一份文件完全重复' if d['reason']=='exact_duplicate_in_folder' else '文件指纹与已有文献完全相同')+'</li>' for d in audit['skipped'])
    page=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>书目录上传完成 · 2026-10-30</title><style>body{{font:16px/1.65 system-ui,sans-serif;max-width:1120px;margin:40px auto;padding:0 24px;color:#183c43;background:#fbfaf7}}h1{{font-size:30px}}a{{color:#007e78}}table{{width:100%;border-collapse:collapse;background:white}}th,td{{padding:12px;border:1px solid #d9e3e1;text-align:left}}th{{background:#e8f3ef}}img{{width:100%;border:1px solid #ddd;border-radius:8px}}small{{color:#607a7d}}</style><h1>书目录上传完成</h1><p>14份源文件中，新增<strong>3份乐谱、9份文献/资料</strong>，共2762页；跳过2份完全重复或已收录文件。原始文件全部保留。</p><p><a href="{SITE}">正式乐谱库：5175份</a> · <a href="{SITE}literature.html">正式文献库：14份 / 3847页</a></p><p>12份新增PDF的公开下载内容指纹与原文件相同，31个正式站资源与部署提交一致。节选按实际文件范围标注，未核出版项明确保留；通用写作与沟通资料归入“通用参考”。</p><table><thead><tr><th>归类</th><th>标题 / 正式详情</th><th>PDF页数</th><th>版本及范围</th></tr></thead><tbody>{''.join(items)}</tbody></table><h2>跳过文件</h2><ul>{skips}</ul><h2>乐谱库页面</h2><img src="published-scores.png" alt="正式乐谱库中三份新曲集"><h2>文献库页面</h2><img src="published-literature.png" alt="正式文献库14份资料与8个学科方向"><p><small>本地整理记录。旧5172份乐谱、5份文献、151条动态和1份原有投稿均已核对保留。原始14份文件SHA-256未变。未声称出版授权已获确认。部署提交：{b['deployment_commit']}。</small></p></html>'''
    (BASE/'review.html').write_text(page,encoding='utf-8')
    (BASE/'CONTINUATION.md').write_text(f'''# Completed — book folder 2026-10-30
All current 14 source files processed: 3 scores + 9 literature = 12 new PDFs / 2762 pages, 2 exact duplicates skipped. No unreadable candidate.
Final site: 5175 scores, 14 literature (3847 pages); 153 logs. Original source14 SHA values and baseline5172 scores, 5 literature, 151 logs, 1 submission preserved.
Commits: {a['deployment_commit']} (scores and explicit unknown bibliography support), {b['deployment_commit']} (literature). Both workflows and formal-site browser checks passed. All12 public PDFs and31 public site assets verified; artifact {b['artifact_bytes']} bytes.
29 targeted tests; 13 literature/composer checks after new metadata; strict score validation, literature validation and build whitelist passed. Tracked worktree clean, HEAD equals origin/main.
Review: review.html; publication.json; scores/publication.json; literature/publication.json. Actual screenshots: published-scores.png / published-literature.png. All rendered fingerprints archived in render_checks; temporary own renders cleaned={cleanup['removed']}.
Original folder untouched. Rights remains false/deferred per user's instruction. No need to request upload permission again. Do not restore old absent source files, import real admin_tool, or execute historical hardcoded batch main routines.
''',encoding='utf-8')
    print(json.dumps({k:v for k,v in receipt.items() if k in ['status','new_files','skipped_files','pages','public_pdf_verified_count','score_catalog_total','literature_catalog_total','original_files_sha256_unchanged','temporary_render_cleanup']},ensure_ascii=False))


if __name__=='__main__':main()
