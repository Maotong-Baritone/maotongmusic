"""Preservation audit and private review report for the completed aria upload."""
import hashlib
import html
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
BASE = ROOT / 'output/local_sheetmusic/2026-10-30/aria_folder'
TMP = ROOT / 'tmp/pdfs/aria-folder-20261030'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def e(value):
    return html.escape(str(value), quote=True)


def main():
    audit = read(BASE / 'audit.json')
    metadata = read(BASE / 'metadata.json')['entries']
    inventory = read(BASE / 'source_inventory.json')
    old = read(BASE / 'baseline/data.json')
    data = read(ROOT / 'data.json')
    logs = read(ROOT / 'logs.json')
    manifest = read(ROOT / 'storage-manifest.json')
    receipts = [read(BASE / 'batches' / f'{n:02d}' / 'publication.json') for n in range(1, 7)]
    assert all(r['website_status'] == 'verified_live' and r['authorized_count'] == r['storage_verified_count'] == r['public_pdf_verified_count'] == r['local_catalog_count'] == r['website_published_count'] for r in receipts)
    assert len(old) == 5175 and len(data) == 5230 and data[55:] == old
    assert len(logs) == 160 and logs[6:] == read(BASE / 'baseline/logs.json')
    assert read(ROOT / 'literature.json') == read(BASE / 'baseline/literature.json')
    assert len(read(ROOT / 'literature.json')['documents']) == 23
    assert (ROOT / 'site-config.json').read_bytes() == (BASE / 'baseline/site-config.json').read_bytes()
    old_manifest = read(BASE / 'baseline/storage-manifest.json')
    by_id = {r['public_id']: r for r in manifest['entries']}
    assert len(manifest['entries']) == 5230 and all(by_id[r['public_id']] == r for r in old_manifest['entries'])
    with sqlite3.connect(BASE / 'baseline/submissions.db') as before, sqlite3.connect(ROOT / 'submissions.db') as after:
        submissions = before.execute('SELECT * FROM submissions ORDER BY id').fetchall()
        assert len(submissions) == 1 and submissions == after.execute('SELECT * FROM submissions ORDER BY id').fetchall()
        assert after.execute('SELECT COUNT(*) FROM catalog_items WHERE is_current=1').fetchone()[0] == 5230
    source_root = Path(audit['source_root']).resolve()
    expected = {Path(r['source_path']).resolve() for r in audit['source_files']}
    assert len(expected) == 59 and {p.resolve() for p in source_root.rglob('*') if p.is_file() and p.suffix.lower() == '.pdf'} == expected
    for row in audit['source_files']:
        assert sha(Path(row['source_path'])) == row['sha256'], 'Original source changed'
    actual = {r['public_id']: r for r in data}
    assert len({v['public_id'] for r in receipts for v in r['files']}) == 55
    for number, receipt in enumerate(receipts, 1):
        items = read(BASE / 'batches' / f'{number:02d}' / 'publication_items.json')
        assert len(items) == receipt['authorized_count'] and all(actual[v['public_id']] == v for v in items)
        assert len(receipt['public_files']) == 40 and receipt['artifact_bytes'] < 25 * 1024**2
        for item in receipt['files']:
            assert sha(ROOT / 'scores' / item['filename']) == item['sha256']
    assert sum(r['git_pdf_count'] for r in receipts) == 54
    assert sum(len(r['r2_only_git_omissions']) for r in receipts) == 1
    proofs = BASE / 'render_checks'
    proofs.mkdir(exist_ok=True)
    for row in inventory:
        proof = proofs / f'{row["n"]:02d}.json'
        if not proof.exists():
            shutil.copyfile(TMP / f'{row["n"]:02d}' / 'rendered.json', proof)
        evidence = read(proof)
        assert evidence['pages'] == row['page_count'] and evidence['sha256'] == row['sha256']
    assert len(list(proofs.glob('*.json'))) == 55 and sum(r['page_count'] for r in inventory) == 431
    from tools.deploy_local_full_scores import git
    head = git('rev-parse', 'HEAD')
    assert head == receipts[-1]['deployment_commit'] == git('rev-parse', 'origin/main')
    assert git('ls-remote', 'origin', 'refs/heads/main').split()[0] == head
    assert not git('diff', '--name-only') and not git('diff', '--cached', '--name-only')
    browser_checks = read(BASE / 'browser_checks.json')
    assert browser_checks['status'] == 'passed' and (BASE / 'published-scores.jpg').stat().st_size > 1000
    result = dict(status='complete', completed_at=datetime.now(timezone.utc).isoformat(), source_root=str(source_root), sources=59, added=55, added_pages=431, skipped_exact_duplicates=4, site='https://maotong.me/maotongmusic/', head=head, score_count=5230, literature_count=23, original_scores_preserved=5175, original_submissions_preserved=1, original_manifest_entries_preserved=len(old_manifest['entries']), original_source_hashes_preserved=59, public_pdf_verified_count=55, git_pdf_backup_count=54, r2_only_pdf_count=1, targeted_tests_passed=29, fully_rendered_files=55, fully_rendered_pages=431, visual_scope='all_headers_and_endings_plus_selected_contents_and_boundaries', batches=[dict(batch_id=r['batch_id'], count=r['authorized_count'], commit=r['deployment_commit'], workflow_url=r['workflow_url'], artifact_bytes=r['artifact_bytes']) for r in receipts], browser_checks=browser_checks)
    (BASE / 'publication.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    source_by_n = {r['n']: r for r in inventory}
    drafts = {r['n']: r for n in range(1, 7) for r in read(BASE / 'batches' / f'{n:02d}' / 'draft_catalog.json')['entries']}
    table = []
    for m in metadata:
        row = source_by_n[m['n']]
        item = actual[drafts[m['n']]['public_id']]
        url = 'https://maotong.me/maotongmusic/?score=' + item['public_id']
        pdf = 'https://scores.maotong.me/' + item['storage_key']
        table.append(f'<tr><td>{m["n"]}</td><td><a href="{e(url)}">{e(m["title"])}</a><p>{e(m["work"])}</p><details><summary>来源与著录说明</summary><p>{e(row["relative_path"])}</p><p>{e(item["description"])}</p><code>SHA256 {row["sha256"]}</code></details></td><td>{e(m["composer"])}</td><td>{e(m["category"])}<p>{e(m["voice_types"])}</p></td><td>{e(m["language"])}</td><td>{row["page_count"]}</td><td><a href="{e(pdf)}">下载PDF</a><p><a href="previews/{m["n"]:02d}/page-0001.jpg">查看首面</a></p></td></tr>')
    skipped = ''.join(f'<li>{e(r["relative_path"])} — 与<a href="https://maotong.me/maotongmusic/?score={e(r["existing"]["id"])}">现有曲库文件</a>SHA256完全相同</li>' for r in audit['skipped'])
    batches = ''.join(f'<li>{e(r["batch_id"])}：{r["authorized_count"]}份，<a href="{e(r["workflow_url"])}">部署成功</a>；40个网站文件核对一致，部署包 {r["artifact_bytes"]/1024**2:.2f} MiB。</li>' for r in receipts)
    report = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>咏叹调文件夹上传记录</title><style>body{font:16px/1.6 system-ui,sans-serif;color:#243342;background:#f4f7fa;margin:0;padding:30px}main{max-width:1500px;margin:auto;background:white;padding:30px;border-radius:18px}a{color:#087e87}p{margin:.3em 0;color:#526475}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:12px;text-align:left;vertical-align:top;border-bottom:1px solid #dee6ed}th{background:#eef5f7;position:sticky;top:0}td:nth-child(2){min-width:260px}code{font-size:11px;overflow-wrap:anywhere}input{padding:12px;width:min(600px,90%);margin:18px 0;border:1px solid #aac2c8;border-radius:8px}img{max-width:100%;height:auto;border:1px solid #ddd;border-radius:12px}summary{cursor:pointer;color:#087e87}.scroll{overflow:auto}.summary{font-size:21px;background:#eaf7f6;padding:18px;border-radius:12px}li{margin:6px 0}</style><main><h1>咏叹调文件夹上传记录</h1>'''
    report += f'<p>来源：{e(source_root)}；完成时间：{e(result["completed_at"])}</p><p class="summary">59份源文件 → 新增55份，共431页；4份完全重复已跳过。曲库现有5230份，文献23份。</p>'
    report += '<p><a href="https://maotong.me/maotongmusic/">打开线上曲库</a> · <a href="publication.json">查看核验记录</a></p><h2>核对与保留范围</h2><p>55份PDF全部逐页渲染成功；逐份核对题首、结尾及必要的中间内容。不同调性与不同谱版分别保留。55个公开PDF已按大小及SHA256核验，59份源文件均未改动；原5175条乐谱、23份文献和原投稿记录均保留。</p><p>《我不知道风是在向哪里吹》的作曲者仍待核，未把诗人姓名当作歌剧出处。节选、后续场景、合唱改编与原文件中的划叉页均有著录说明。《Meine Lippen》归入《Giuditta》，《Voi la sposa》按Berenice咏叹调及所含场景收录。</p><p>约131.8 MiB的《弄臣》四重唱完整存于R2及本地副本，未纳入Git大文件备份；网页部署包均未含PDF。版权核查状态保留为后续处理，未标记为已获授权。</p><h2>新增乐谱</h2><label for="q">筛选曲目、出处、作者、语言或文件名</label><br><input id="q" type="search" placeholder="输入文字筛选本批55份乐谱"><div class="scroll"><table><thead><tr><th>序号</th><th>曲名／出处</th><th>作曲家</th><th>分类／编制</th><th>语言</th><th>页数</th><th>文件</th></tr></thead><tbody>'
    report += ''.join(table) + '</tbody></table></div><h2>跳过的完全重复文件</h2><ul>' + skipped + '</ul><h2>分批发布与部署</h2><ul>' + batches + '</ul>'
    report += '<h2>声部与出处核对资料</h2><ul><li><a href="https://www.boosey.com/pages/opera/moredetails?musicid=4737">Boosey &amp; Hawkes：《Aleko》角色声部</a></li><li><a href="https://www.chncpa.org/ycgp_220/jmcxz/201607/P020190902597561079651.pdf">国家大剧院：《沂蒙山》主演与角色节目资料</a></li><li><a href="https://www.shcmusic.edu.cn/2016/0408/c1619a22669/page.htm">上海音乐学院：《野火春风斗古城》唱段与角色</a></li><li><a href="https://www.cflac.org.cn/wywzt/2020/tpgj/m10/202011/t20201102_514459.html">中国文联：《扶贫路上》主创资料</a></li></ul><h2>线上页面记录</h2><img src="published-scores.jpg" alt="上传后的线上曲库截图"><p>作曲家名称已统一以支持作品归并；详情中的PDF入口使用既有R2地址。</p></main><script>document.getElementById("q").addEventListener("input",function(){let v=this.value.toLocaleLowerCase();for(let r of document.querySelectorAll("tbody tr"))r.hidden=!r.textContent.toLocaleLowerCase().includes(v)});</script></html>'
    (BASE / 'review.html').write_text(report, encoding='utf-8')
    assert TMP.resolve() == Path('C:/Users/yumao/Desktop/maotongmusic/tmp/pdfs/aria-folder-20261030').resolve()
    assert TMP.resolve().is_relative_to((ROOT / 'tmp/pdfs').resolve())
    if TMP.exists():
        print('Removing only verified disposable render tree: ' + str(TMP.resolve()), flush=True)
        shutil.rmtree(TMP)
    with (BASE / 'CONTINUATION.md').open('a', encoding='utf-8') as f:
        f.write('\nCOMPLETE: all six batches deployed and verified; final preservation audit passed. See publication.json, browser_checks.json and review.html. Temporary render tree cleaned; render_checks and selected previews retained.\n')
    print(json.dumps({k: result[k] for k in ['status', 'added', 'added_pages', 'skipped_exact_duplicates', 'score_count', 'literature_count', 'head']}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
