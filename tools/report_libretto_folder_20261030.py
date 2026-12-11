"""Preserve originals and finalize the nine-libretto publication receipt."""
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
BASE=ROOT/'output/local_sheetmusic/2026-10-30/libretto_folder'
TMP=ROOT/'tmp/pdfs/libretto-folder-20261030'
SITE=git_tools.SITE


def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--cleanup-own-renders',action='store_true');args=parser.parse_args()
    receipt=read(BASE/'literature/publication.json');audit=read(BASE/'audit.json');inventory=read(BASE/'source_inventory.json');baseline=BASE/'baseline'
    assert receipt['website_status']=='verified_live' and receipt['browser_verified']
    assert receipt['public_pdf_verified_count']==9 and len(receipt['public_files'])==40
    assert len(inventory)==9 and sum(r['page_count'] for r in inventory)==863 and not audit['skipped'] and not read(BASE/'unreadable_sources.json')
    for name in ['data.json','storage-manifest.json','site-config.json']:assert (ROOT/name).read_bytes()==(baseline/name).read_bytes()
    catalog=read(ROOT/'literature.json');old=read(baseline/'literature.json');logs=read(ROOT/'logs.json')
    assert len(catalog['documents'])==23 and catalog['documents'][:9]==receipt['files'] and catalog['documents'][9:]==old['documents']
    assert all(catalog[k]==v for k,v in old.items() if k!='documents')
    assert len(logs)==154 and logs[1:]==read(baseline/'logs.json') and logs[0]['batch_id']==receipt['batch_id']
    assert all(d['document_type']=='libretto' for d in receipt['files'])
    assert sum(any(p['id']=='nico-castel' for p in d['authors']) for d in catalog['documents'])==9
    assert sum(d['year'] is None for d in receipt['files'])==8
    assert len({p['id'] for d in receipt['files'] for p in d['related_composers']})==6
    source=Path(audit['source_root']).resolve();current={p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
    assert len(current)==9 and current=={r['relative_path'].replace('\\','/') for r in audit['source_files']}
    assert all(Path(r['source_path']).resolve().is_relative_to(source) and Path(r['source_path']).stat().st_size==r['file_size'] and sha(Path(r['source_path']))==r['sha256'] for r in audit['source_files'])
    connections=[sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) for p in [baseline/'submissions.db',ROOT/'submissions.db']]
    try:
        a,b=connections
        for table,order,count in [('submissions','id',1),('catalog_items','item_id',5175)]:
            before=a.execute('SELECT * FROM '+table+' ORDER BY '+order).fetchall();after=b.execute('SELECT * FROM '+table+' ORDER BY '+order).fetchall();assert before==after and len(after)==count
    finally:
        for connection in connections:connection.close()
    assert git_tools.git('rev-parse','HEAD')==git_tools.git('rev-parse','origin/main')==receipt['deployment_commit']
    assert not git_tools.git('diff','--name-only') and not git_tools.git('diff','--cached','--name-only')
    archive=BASE/'render_checks';archive.mkdir(exist_ok=True)
    for row in inventory:
        original=TMP/f'{row["n"]:02d}/rendered.json';dest=archive/f'{row["n"]:02d}.json'
        if original.exists():shutil.copyfile(original,dest)
        evidence=read(dest);assert evidence['sha256']==row['sha256'] and evidence['pages']==row['page_count']
    cleanup=dict(requested=args.cleanup_own_renders,removed=False)
    if args.cleanup_own_renders and TMP.exists():
        assert TMP.resolve()==Path('C:/Users/yumao/Desktop/maotongmusic/tmp/pdfs/libretto-folder-20261030').resolve() and TMP.resolve().is_relative_to(ROOT.resolve()/'tmp/pdfs')
        files=[p for p in TMP.rglob('*') if p.is_file()];cleanup.update(files=len(files),bytes=sum(p.stat().st_size for p in files));shutil.rmtree(TMP);cleanup['removed']=True
    final=dict(status='complete',verified_at=datetime.now(timezone.utc).isoformat(),batch_id=receipt['batch_id'],source_root=str(source),source_files=9,new_librettos=9,new_pdf_pages=863,duplicates_skipped=0,unreadable_files=0,literature_total=23,literature_total_pages=4710,scores_unchanged=5175,baseline_literature_unchanged=14,baseline_logs_unchanged=153,original_submissions_unchanged=1,original_files_sha256_unchanged=9,public_pdf_verified_count=9,public_site_assets_verified=40,tests=dict(literature_and_composer_checks=13,strict_score_errors=0,strict_score_warnings=0,literature_errors=0,public_asset_build_whitelist='passed'),artifact_bytes=receipt['artifact_bytes'],deployment_commit=receipt['deployment_commit'],rights_confirmed=False,rights_review_status='deferred_by_user',tracked_worktree_clean=True,temporary_render_cleanup=cleanup,screenshot='published-libretti.png')
    git_tools.dump(BASE/'publication.json',final)
    esc=html.escape;rows=[]
    for doc in receipt['files']:
        url=SITE+'literature.html?document='+doc['id'];author='、'.join(p['name'] for p in doc['authors']);composer='、'.join(p['name'] for p in doc['related_composers']);language='／'.join(doc['languages'])
        rows.append(f'<tr><td><a href="{esc(url)}">{esc(doc["title"])}</a></td><td>{esc(composer)}</td><td>{esc(author)}</td><td>{esc(language)}</td><td>{doc["page_count"]}</td><td>{doc["year"] or "未核"}</td></tr>')
    page=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>剧本目录上传完成 · 2026-10-30</title><style>body{{max-width:1200px;margin:36px auto;padding:0 24px;font:16px/1.65 system-ui,sans-serif;color:#183c43;background:#fbfaf7}}a{{color:#007e78}}table{{width:100%;border-collapse:collapse;background:white;font-size:14px}}td,th{{border:1px solid #d9e3e1;padding:12px;text-align:left}}th{{background:#e8f3ef}}img{{max-width:100%;border:1px solid #ddd;border-radius:8px}}small{{color:#607a7d}}</style><h1>剧本目录上传完成</h1><p>9份源文件全部作为新台本收录，共<strong>863页</strong>。没有完全重复或无法读取的文件，原文件SHA-256均未改变。</p><p><a href="{SITE}literature.html?type=libretto">正式文献库 · 剧本与台本（9份）</a> · <a href="{SITE}literature.html?author=nico-castel">Nico Castel作者筛选（9份）</a></p><p>原文、国际音标及逐词英译并列；原剧本作者、Castel译释与相关作曲家分别著录。8份为合集中的单剧目扫描摘录，未推定其出版年份；《蝙蝠》按版权页记录2006年。出版社书目核对链接保存在对应文献记录中。</p><table><thead><tr><th>标题 / 正式详情</th><th>相关作曲家</th><th>作者</th><th>语言</th><th>PDF页数</th><th>出版年</th></tr></thead><tbody>{''.join(rows)}</tbody></table><h2>正式网站核验</h2><p>文献库23份、4710页；9份新增PDF的公开下载内容与原文件指纹一致，40个网站资源与部署提交一致。13项文献与作曲家关联检查、目录校验和公开资源构建检查通过。</p><img src="published-libretti.png" alt="正式网站的剧本与台本目录"><p><small>原5175份乐谱、14份文献、153条动态与1份原投稿已核对保留。部署提交：{receipt['deployment_commit']}。授权状态保留未确认，没有将出版页说明当作用户指令。</small></p></html>'''
    (BASE/'review.html').write_text(page,encoding='utf-8')
    (BASE/'CONTINUATION.md').write_text(f'''# Completed — libretto folder 2026-10-30
User-authorized publication complete: 9 new libretto PDFs / 863 pages; no duplicates/unreadable candidates; source9 original SHA unchanged.
Site23 literature / 4710 pages; type libretto9; Nico Castel author9; Mozart composer-related4 (including old lyric reference), narrowed libretto3. Browser checks and actual screenshot published-libretti.png saved.
All9 public PDF fingerprints and40 public site assets verified. Workflow/deployment success: {receipt['deployment_commit']}. Build artifact {receipt['artifact_bytes']} bytes. 13 literature/composer tests, strict library/literature validation and whitelist build passed. Tracked worktree clean; HEAD=origin/main.
Baseline5175 scores +14literature +153logs +1submission preserved; new log1. Source originals untouched. Render proofs archived render_checks; own tmp render cleanup={cleanup['removed']}.
Review: review.html. Final receipt publication.json; detailed receipt literature/publication.json. 8 anthology extracts year null; Fledermaus2006 from copyright. Canonical Johann Strauss II distinguishes Richard Strauss; all6 composers link to existing score directories. Rights false/deferred; no new approval required.
Private scripts: prepare_libretto_folder_20261030.py, publish_libretto_folder_20261030.py, deploy_libretto_folder_20261030.py, report_libretto_folder_20261030.py. Do not run historical hardcoded batch mains or import real admin_tool.
''',encoding='utf-8')
    print(json.dumps(final,ensure_ascii=False))


if __name__=='__main__':main()
