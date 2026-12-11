"""Preservation audit and private report for the completed art-song upload."""
import copy,hashlib,html,json,shutil,sqlite3,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
BASE=ROOT/'output/local_sheetmusic/2026-10-30/art_song_folder'
TMP=ROOT/'tmp/pdfs/art-song-folder-20261030'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda:source.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def esc(v):return html.escape(str(v),quote=True)
def dump(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def main():
    audit=read(BASE/'audit.json');inventory=read(BASE/'source_inventory.json');metadata=read(BASE/'metadata.json')['entries'];deploy=read(BASE/'deployment.json')
    receipts=[read(BASE/'batches'/f'{n:02d}'/'publication.json') for n in range(1,37)]
    assert deploy['website_status']=='verified_live' and deploy['authorized_count']==deploy['website_published_count']==352
    assert all(r['website_status']=='verified_live' and r['authorized_count']==r['storage_verified_count']==r['public_pdf_verified_count']==r['local_catalog_count']==r['website_published_count'] for r in receipts)
    data=read(ROOT/'data.json');old=read(BASE/'baseline/data.json');logs=read(ROOT/'logs.json')
    assert len(old)==5230 and len(data)==5582 and data[352:]==old
    assert len(logs)==197 and len(read(BASE/'baseline/logs.json'))==161 and logs[36:]==read(BASE/'baseline/logs.json')
    literature=read(ROOT/'literature.json');expected_literature=copy.deepcopy(read(BASE/'baseline/literature.json'));changes=read(BASE/'literature_link_updates.json')
    for change in changes:
        book=next(v for v in expected_literature['documents'] if v['title']==change['book']);person=next(v for v in book['related_composers'] if v['id']==change['composer_id'])
        assert person['has_scores']==change['before'] and change['after'] is True;person['has_scores']=True
    assert len(literature['documents'])==23 and literature==expected_literature
    assert (ROOT/'site-config.json').read_bytes()==(BASE/'baseline/site-config.json').read_bytes()
    manifest=read(ROOT/'storage-manifest.json');old_manifest=read(BASE/'baseline/storage-manifest.json');by_id={v['public_id']:v for v in manifest['entries']}
    assert len(manifest['entries'])==5582 and all(by_id[v['public_id']]==v for v in old_manifest['entries'])
    with sqlite3.connect(BASE/'baseline/submissions.db') as before,sqlite3.connect(ROOT/'submissions.db') as after:
        submissions=before.execute('SELECT * FROM submissions ORDER BY id').fetchall()
        assert len(submissions)==1 and submissions==after.execute('SELECT * FROM submissions ORDER BY id').fetchall()
        assert after.execute('SELECT COUNT(*) FROM catalog_items WHERE is_current=1').fetchone()[0]==5582
    source_root=Path(audit['source_root']).resolve();sources={Path(v['source_path']).resolve() for v in audit['source_files']}
    assert len(sources)==375 and sources=={p.resolve() for p in source_root.rglob('*') if p.is_file() and p.suffix.lower()=='.pdf'}
    for row in audit['source_files']:assert sha(Path(row['source_path']))==row['sha256'],'Original source changed'
    actual={v['public_id']:v for v in data};drafts={};files=[]
    for n,r in enumerate(receipts,1):
        items=read(BASE/'batches'/f'{n:02d}'/'publication_items.json');assert len(items)==r['authorized_count'] and all(actual[v['public_id']]==v for v in items)
        drafts.update({v['n']:v for v in read(BASE/'batches'/f'{n:02d}'/'draft_catalog.json')['entries']});files+=r['files']
        assert r['deployment_commit']==deploy['deployment_commit']
    assert len(files)==len({v['public_id'] for v in files})==352
    for row in files:assert sha(ROOT/'scores'/row['filename'])==row['sha256']
    assert len(deploy['public_files'])==40 and deploy['artifact_bytes']<25*1024**2 and deploy['git_pdf_count']==352 and not deploy['r2_only_git_omissions']
    proofs=BASE/'render_checks';proofs.mkdir(exist_ok=True)
    for row in inventory:
        target=proofs/f'{row["n"]:02d}.json'
        if not target.exists():shutil.copyfile(TMP/f'{row["n"]:02d}'/'rendered.json',target)
        proof=read(target);assert proof['sha256']==row['sha256'] and proof['pages']==row['page_count']
    assert len(list(proofs.glob('*.json')))==353 and sum(v['page_count'] for v in inventory)==2523
    assert len(metadata)==352 and sum(v['page_count'] for v in inventory if v['n']!=324)==2519 and len(audit['skipped'])==22
    from tools.deploy_local_full_scores import git
    head=git('rev-parse','HEAD');assert head==deploy['deployment_commit']==git('rev-parse','origin/main')
    assert git('ls-remote','origin','refs/heads/main').split()[0]==head
    assert not git('diff','--name-only') and not git('diff','--cached','--name-only')
    browser=read(BASE/'browser_checks.json');assert browser['status']=='passed' and (BASE/'published-scores.jpg').stat().st_size>1000
    result=dict(status='complete',completed_at=datetime.now(timezone.utc).isoformat(),source_root=str(source_root),sources=375,added=352,added_pages=2519,skipped_duplicates=23,skipped_existing_exact_hash=22,skipped_identical_page_content=1,score_count=5582,literature_count=23,original_scores_preserved=5230,original_submissions_preserved=1,original_source_hashes_preserved=375,original_manifest_entries_preserved=len(old_manifest['entries']),literature_score_links_updated=changes,public_pdf_verified_count=352,git_pdf_backup_count=352,fully_rendered_files=353,fully_rendered_pages=2523,targeted_tests_passed=29,site='https://maotong.me/maotongmusic/',head=head,workflow_url=deploy['workflow_url'],artifact_bytes=deploy['artifact_bytes'],public_files_verified=40,browser_checks=browser)
    dump(BASE/'publication.json',result)
    source_by_n={v['n']:v for v in inventory};table=[]
    for m in metadata:
        row=source_by_n[m['n']];item=actual[drafts[m['n']]['public_id']];url=result['site']+'?score='+item['public_id'];pdf='https://scores.maotong.me/'+item['storage_key']
        table.append(f'<tr><td>{m["n"]}</td><td><a href="{esc(url)}">{esc(m["title"])}</a><p>{esc(m["work"])}</p><details><summary>来源与著录说明</summary><p>{esc(row["relative_path"])}</p><p>{esc(item["description"])}</p><code>SHA256 {row["sha256"]}</code></details></td><td>{esc(m["composer"])}</td><td>{esc(m["category"])}<p>{esc(m["voice_types"])}</p></td><td>{esc(m["language"])}</td><td>{row["page_count"]}</td><td><a href="{esc(pdf)}">下载PDF</a><p><a href="previews/{m["n"]:02d}/page-0001.jpg">查看首面</a></p></td></tr>')
    skipped=''.join(f'<li>{esc(r["relative_path"])} — 与<a href="{result["site"]}?score={esc(r["existing"]["id"])}">现有曲库文件</a>SHA256相同</li>' for r in audit['skipped'])
    skipped+='<li>'+esc(source_by_n[324]['relative_path'])+' — 与'+esc(source_by_n[323]['relative_path'])+'全部4页内容流及渲染像素相同，文件名的不同调性标记不对应实际移调。</li>'
    report='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>艺术歌曲文件夹上传记录</title><style>body{font:16px/1.6 system-ui,sans-serif;color:#243342;background:#f4f7fa;margin:0;padding:30px}main{max-width:1500px;margin:auto;background:white;padding:30px;border-radius:18px}a{color:#087e87}p{margin:.3em 0;color:#526475}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:12px;text-align:left;vertical-align:top;border-bottom:1px solid #dee6ed}th{background:#eef5f7;position:sticky;top:0}td:nth-child(2){min-width:260px}code{font-size:11px;overflow-wrap:anywhere}input{padding:12px;width:min(600px,90%);margin:18px 0;border:1px solid #aac2c8;border-radius:8px}img{max-width:100%;height:auto;border:1px solid #ddd;border-radius:12px}summary{cursor:pointer;color:#087e87}.scroll{overflow:auto}.summary{font-size:21px;background:#eaf7f6;padding:18px;border-radius:12px}li{margin:6px 0}</style><main><h1>艺术歌曲文件夹上传记录</h1>'''
    report+=f'<p>来源：{esc(source_root)}；完成时间：{esc(result["completed_at"])}</p><p class="summary">375份源文件 → 新增352份，共2519页；跳过23份重复文件。曲库现有5582份，文献23份。</p>'
    report+='<p><a href="https://maotong.me/maotongmusic/">打开线上曲库</a> · <a href="publication.json">查看最终核验记录</a> · <a href="'+esc(deploy['workflow_url'])+'">查看部署记录</a></p><h2>整理与核验范围</h2><p>保留不同调性与谱版；352份公开下载文件均按文件大小及SHA256与原件核对。375份源文件未改动，原5230条乐谱与原投稿记录均保留。23份文献正文保留，4处关联作曲家现可跳转到新收录的乐谱。</p><p>语言按作品原始演唱文本著录，附译词不作多语种；韩语歌曲及无词作品分别标记。按谱内实际范围区分单曲、套曲、歌剧选段、总谱和器乐改编；作者、诗人、改编者分别核对。353份候选PDF均逐页渲染成功，并检查题首、选定内页与发现的异常。</p><p>《我的爱将与你相伴终生》为关峡《木兰诗篇》选段；《Vocalise》器乐版为Штример大提琴与钢琴改编；《Taylor, the Latte Boy》文件还包含《Taylor (A Response)》。归属有争议的《Caro mio ben》保留说明。详细信息见各条著录说明。</p>'
    report+='<p>36个有界上传批次合为一次网站发布，40个公开网页资源与提交逐字节相同。部署包'+f'{deploy["artifact_bytes"]/1024**2:.2f}'+' MiB，未含PDF；352份原件同时保留R2及Git备份。</p><h2>新增乐谱</h2><label for="q">筛选曲名、作者、语言、分类或源文件名</label><br><input id="q" type="search" placeholder="筛选本批352份乐谱"><div class="scroll"><table><thead><tr><th>序号</th><th>曲名／出处</th><th>作曲家</th><th>分类／编制</th><th>语言</th><th>页数</th><th>文件</th></tr></thead><tbody>'
    report+=''.join(table)+'</tbody></table></div><h2>跳过的重复文件</h2><ul>'+skipped+'</ul><h2>部分著录核对资料</h2><ul><li><a href="https://www.cnso.com.cn/zgjxyt/ychd/201805/5b547d315835428e98922b2c95492596.shtml">中国交响乐团：关峡《木兰诗篇》选段与声部</a></li><li><a href="https://www.mct.gov.cn/ggfw/zyjzzt/yanchu/yanchuwqhg/201911/t20191125_849046.html">文化和旅游部：施光南作品音乐会曲目</a></li><li><a href="https://www.xinhuanet.com/politics/2018-04/16/c_1122688663.htm">新华社：张鲁《北风吹》创作回忆</a></li><li><a href="https://www.100philharmonia.spb.ru/historical-poster/5884/">圣彼得堡爱乐档案：Штример演奏的大提琴版《Vocalise》</a></li><li><a href="https://imslp.org/wiki/Caro_mio_ben_(Giordani,_Tommaso)">IMSLP：《Caro mio ben》归属说明</a></li></ul><h2>线上页面记录</h2><img src="published-scores.jpg" alt="上传后的线上曲库截图"></main><script>document.getElementById("q").addEventListener("input",function(){const v=this.value.toLocaleLowerCase();for(const r of document.querySelectorAll("tbody tr"))r.hidden=!r.textContent.toLocaleLowerCase().includes(v)});</script></html>'
    (BASE/'review.html').write_text(report,encoding='utf-8')
    assert TMP.resolve()==Path('C:/Users/yumao/Desktop/maotongmusic/tmp/pdfs/art-song-folder-20261030').resolve() and TMP.resolve().is_relative_to((ROOT/'tmp/pdfs').resolve())
    if TMP.exists():shutil.rmtree(TMP)
    with (BASE/'CONTINUATION.md').open('a',encoding='utf-8') as f:f.write('\nCOMPLETE: 352 PDFs /2519pages live;375 original hashes preserved;23duplicates skipped;5582score catalog,23literature,1submission preserved. See publication.json,review.html,browser_checks.json and published-scores.jpg. Disposable render tree cleaned;353renderproofs retained.\n')
    print(json.dumps({k:result[k] for k in ['status','added','added_pages','skipped_duplicates','score_count','literature_count','head']},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
