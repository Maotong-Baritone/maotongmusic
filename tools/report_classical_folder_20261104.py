"""Write the Classical-batch receipt using verified publication evidence."""
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
from prepare_classical_folder_20261104 import OUT, read, save

def main():
    v=read(OUT/'verification.json')
    ui=read(OUT/'online_ui_verification.json')
    assert v['status']==ui['status']=='verified_live'
    metadata=read(OUT/'metadata.json')['entries']
    inventory={r['n']:r for r in read(OUT/'source_inventory.json')}
    files={r['n']:r for r in v['files']}
    exclusions=read(OUT/'exclusions.json')
    receipts=[read(p) for p in sorted((OUT/'batches').glob('*/publication.json'))]
    assert len(inventory)==24 and len(metadata)==v['count']==21
    assert sum(r['website_published_count'] for r in receipts)==21
    statuses=Counter(m['bilingual_title']['translation_status'] for m in metadata)
    languages=Counter(m['language'] for m in metadata)
    publication={k:value for k,value in v.items() if k!='files'}
    publication.update(source_root=read(OUT/'audit.json')['source_root'],source_pdf_count=24,
        skipped_instrumental_count=2,skipped_covered_excerpt_count=1,exact_duplicate_count=0,
        batch_count=len(receipts),website_url='https://maotong.me/maotongmusic/',
        browser_verification=ui,bilingual_status_counts=dict(statuses),
        batches=[{k:r[k] for k in ('batch_id','authorized_count','public_pdf_verified_count','website_published_count','website_status')} for r in receipts])
    save(OUT/'publication.json',publication)
    local_time=datetime.fromisoformat(v['published_at']).astimezone(ZoneInfo('America/Denver')).isoformat()
    lines=[
      '# 王顾亚投稿：古典主义时期资料文件夹上传回执','',
      f'已于{local_time}（America/Denver）同步正式网站。新增 **21份、2,593页**，合计 **{v["bytes"]:,}字节**，均注明投稿人“王顾亚”。乐谱总数由5,603份增至 **5,624份**，25份音乐文献保持原样。','',
      '[查看网站用户投稿](https://maotong.me/maotongmusic/?view=submissions#mainContentArea)','',
      '## 整理与核验','',
      '- 文件夹24份PDF：收录21份，跳过两份纯器乐资料及一份被完整覆盖的节选。没有字节相同的副本；所有24份源文件保持原字节。',
      f'- 21份均使用原文与中文双语标题，并保留作品号及版本说明。译名状态：有据候选{statuses["reference"]}份、沿用已有{statuses["legacy"]}份、暂译{statuses["provisional"]}份；暂译在网站单独标记。',
      '- 原文演唱语言：'+'、'.join(f'{k}{n}份' for k,n in languages.items())+'。封面、前言及译配歌词不计入作品语言。',
      '- 24份主PDF共2,794页全部解析、渲染；28张全页总览、4张标题索引、3张站内版本对照及异常处放大页已查看。另检查第13份内嵌5个PDF的全部38页（两张索引图），核对6个MUS为Finale数据文件且未运行。此为文件和元数据核验，不是逐音符校勘。',
      '- 三批上传分别为10份／1,522页、10份／944页、1份／127页。21份公开PDF均完整回下载，比对文件大小及SHA-256，全部与源文件一致。',
      '- 线上完整目录快照与本地内容和摘要一致；浏览器核对总量、投稿署名、双语标题、中文检索、详情与PDF链接。',
      '- 原有5,603条目录、存储清单、原投稿数据库记录、文献及站点设置均通过保留检查；历史有意下架的610份没有重新收录。严格目录及存储清单检查通过。',
      '- 按用户“继续上传该文件夹”及此前批量上传、同步网站的授权执行；投稿人沿用王顾亚。来源核验依用户指示不开展，不记作已确认来源。','',
      '## 版本与范围说明','',
      '- 贝多芬《庄严弥撒》现代封面误印Op.117，按谱面著录为Op.123，未修改原PDF。贝九仅含第四乐章，标题已注明。',
      '- 海顿《创世纪》Carus钢琴声乐谱与旧版管弦乐总谱分别收录，德英对照译词仍记德语；《四季》也按德语原词著录。',
      '- 海顿F大调短弥撒主PDF44页内嵌11个配套文件，经过静态复核后保留原始容器；未拆成新的器乐分部条目。最初自动检查提出的“内嵌文件需另查”已解决，初始记录保留。',
      '- 《战争时期弥撒》主体音乐齐全，目录提到的单簧管附录未含；《纳尔逊弥撒》为增配管乐的历史抄本，另有追加Gloria段。',
      '- 莫扎特K.626为Nowak 1965版原作未完成残篇，并非Süßmayr续成版；横向手稿附页保留。',
      '- K.427为Philip Legge补配版，附录采用K.262及K.337材料，不当作莫扎特亲自完成的整部弥撒；附录B的337依当前谱面确认。',
      '- K.469《悔罪的大卫》原词为意大利语，按实际演唱语言著录。',
      '- 同作品的管弦乐总谱、钢琴声乐谱及不同编订分别保留；未拆分、重排、重压缩或补写PDF。','',
      '## 本次未上架的3份','',
      '| 序号 | 源文件 | 原因 |','| --- | --- | --- |']
    for r in exclusions:lines.append(f'| {r["n"]:02d} | {inventory[r["n"]]["relative_path"]} | {r["reason"]} |')
    lines+=['','贝九节选的109页与较完整文件第28页起的全部后续页渲染比较，逐页差异为0，参见[对比记录](comparisons/02-07.json)。','',
       '## 新增21份清单','','| 序号 | 双语标题 | 页数 | 原文语言 | 源文件 |','| --- | --- | ---: | --- | --- |']
    for m in metadata:
        n=m['n'];r=files[n]
        lines.append(f'| {n:02d} | [{m["title"]}](https://maotong.me/maotongmusic/?score={r["public_id"]}) | {r["pages"]} | {m["language"]} | {inventory[n]["relative_path"]} |')
    lines+=['',f'发布版本：`{v["revision"]}`。','',
      '凭据：[全量核验](verification.json)、[上线回执](publication.json)、[双语元数据与身份依据](metadata.json)、[目视检查范围](visual_review.json)、[内嵌文件复核](embedded_review/manifest.json)、[内嵌结构问题解决记录](structural_review_resolved.json)、[浏览器核验](online_ui_verification.json)、[上线截图](online-proof.jpg)。','']
    (OUT/'report.md').write_text('\n'.join(lines),encoding='utf-8')
    print('Saved Classical report and publication receipt: 21 scores')

if __name__=='__main__':main()
