"""Build a traceable receipt from actual verified publication records."""
from collections import Counter
from urllib.parse import quote
from prepare_romantic_folder_20261104 import ROOT, OUT, read, save

def main():
    v = read(OUT/'verification.json')
    assert v['status'] == 'verified_live'
    metadata = read(OUT/'metadata.json')['entries']
    inventory = {r['n']:r for r in read(OUT/'audit.json')['source_files']}
    by_n = {r['n']:r for r in metadata}
    files = {r['n']:r for r in v['files']}
    receipts = [read(p) for p in sorted((OUT/'batches').glob('*/publication.json'))]
    assert sum(r['website_published_count'] for r in receipts) == v['count']
    ui = read(OUT/'online_ui_verification.json')
    assert ui['status'] == 'verified_live'
    result = {k:value for k,value in v.items() if k != 'files'}
    result.update(source_root=read(OUT/'audit.json')['source_root'], source_pdf_count=len(inventory),
        skipped_duplicates=8, existing_duplicate_count=7, internal_duplicate_count=1,
        batch_count=len(receipts), website_url='https://maotong.me/maotongmusic/',
        browser_verification=ui, batches=[{k:r[k] for k in ('batch_id','authorized_count','public_pdf_verified_count','website_published_count','website_status')} for r in receipts])
    save(OUT/'publication.json', result)
    status_counts = Counter(m['bilingual_title']['translation_status'] for m in metadata)
    langs = Counter(m['language'] for m in metadata)
    lines = [
        '# 王顾亚投稿：浪漫主义时期资料文件夹上传回执', '',
        f'已于 {v["published_at"]} 同步正式网站。新增 **{v["count"]}份、{v["pages"]}页**，合计 **{v["bytes"]:,}字节**，均注明投稿人“王顾亚”。乐谱总数由{v["existing_catalog_unchanged"]}份增至{v["catalog_total"]}份，25份音乐文献保持原样。', '',
        '[查看网站用户投稿](https://maotong.me/maotongmusic/?view=submissions#mainContentArea)', '',
        '## 整理与核验', '',
        '- 原文件夹99份PDF：新增91份；7份已由站内同版文件覆盖，另1份为文件夹内重复，均未重复上传。所有99份源文件保持原字节。',
        f'- 91份均使用原文与中文双语标题，保留作品号及版本说明。译名状态：有据候选{status_counts["reference"]}份，沿用已有{status_counts["legacy"]}份，暂译{status_counts["provisional"]}份；暂译在网站单独标记。',
        '- 原文演唱语言：'+ '、'.join(f'{k}{n}份' for k,n in langs.items())+'。译词、逐词释义、封面及编辑说明不计入作品语言。',
        '- 96份非字节重复候选共6720页，全部解析、渲染成功；68张全页索引图、16张首尾页索引图及11张重复对照图已查看。标题、歌词、编制、交界和异常处另作放大检查。此为文件与著录核验，不是逐音符校勘，不能排除原扫描细微缺损或出版勘误。',
        f'- {v["count"]}份上传后均从公开地址完整下载，比对大小与SHA-256，全部一致；线上完整目录快照与本地内容及摘要相同。',
        '- 浏览器核对乐谱总数、投稿列表署名、双语标题、中文搜索、详情署名和PDF链接；见浏览器核验回执与截图。',
        '- 原有5512条目录、原有存储清单、原投稿数据库记录、文献与站点设置均通过保留检查；历史有意下架的610份没有重新收录。严格目录与存储清单检查通过。',
        '- 按用户已给出的授权上传并同步；来源核验按用户指示不开展，不记作已确认来源。', '',
        '## 关键著录更正', '',
        '- 柏辽兹《罗密欧与朱丽叶》文件名虽含Part 1，实际包含三部分；勃拉姆斯《德意志安魂曲》按Op.45更正文件名中的Op.04。',
        '- 德彪西目录内误放的Pierrot lunaire实际为勋伯格作品，与勋伯格目录同谱，仅保留后者一份。',
        '- 李斯特加冕弥撒、格兰弥撒按实际钢琴声乐谱著录；Pater noster与Te Deum编号依谱内I／II更正。',
        '- 舒伯特D453明确为原作未完成残篇；D452主谱完整，末尾六页为D961第二版Benedictus附录。',
        '- 沃恩·威廉斯Five Mystical Songs含全套五首；勋伯格Op.44含无词合唱，属于声乐总谱。',
        '- 同曲不同出版版本、不同配器及声乐缩编分别保留；没有拆分、重排、补写或重压缩PDF。', '',
        '## 跳过的8份重复副本', '',
        '| 序号 | 源文件 | 原因／保留条目 |', '| --- | --- | --- |'
    ]
    skipped = read(OUT/'audit.json')['skipped'] + read(OUT/'excluded_after_review.json')
    for row in sorted(skipped, key=lambda r:r['n']):
        n=row['n']
        if row.get('kept_n'):
            pid=files[row['kept_n']]['public_id']
            reason='与本文件夹第65份同谱，保留勋伯格目录副本'
        else:
            pid=row.get('existing_public_id') or row['matches'][0]['public_id']
            reason='与站内PDF字节完全一致' if row['reason']=='existing_exact_hash' else '与站内同版谱面相同，文件编码或压缩不同'
        lines.append(f'| {n:02d} | {inventory[n]["relative_path"]} | [{reason}](https://maotong.me/maotongmusic/?score={pid}) |')
    lines += ['', '## 新增91份清单', '', '| 序号 | 双语标题 | 页数 | 原文语言 | 源文件 |', '| --- | --- | ---: | --- | --- |']
    for n,m in by_n.items():
        r=files[n]
        lines.append(f'| {n:02d} | [{m["title"]}](https://maotong.me/maotongmusic/?score={r["public_id"]}) | {r["pages"]} | {m["language"]} | {inventory[n]["relative_path"]} |')
    lines += ['', f'发布版本：`{v["revision"]}`。', '',
        '凭据：[全量核验](verification.json)、[上线回执](publication.json)、[双语元数据](metadata.json)、[目视检查范围](visual_review.json)、[浏览器核验](online_ui_verification.json)、[上线截图](online-proof.jpg)。', '']
    (OUT/'report.md').write_text('\n'.join(lines), encoding='utf-8')
    print('Saved report and final publication receipt:',v['count'],'scores')

if __name__ == '__main__':
    main()
