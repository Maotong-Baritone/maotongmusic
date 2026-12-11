"""Build the modern choral batch receipt from actual verified results."""
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
from prepare_modern_choral_folder_20261104 import OUT,read,save

def main():
    v=read(OUT/'verification.json');ui=read(OUT/'online_ui_verification.json')
    assert v['status']==ui['status']=='verified_live'
    metadata=read(OUT/'metadata.json')['entries']
    inventory={r['n']:r for r in read(OUT/'source_inventory.json')}
    files={r['n']:r for r in v['files']}
    receipts=[read(p) for p in sorted((OUT/'batches').glob('*/publication.json'))]
    assert len(inventory)==len(metadata)==v['count']==51
    assert sum(r['website_published_count'] for r in receipts)==51
    statuses=Counter(m['bilingual_title']['translation_status'] for m in metadata)
    languages=Counter(m['language'] for m in metadata)
    final={k:value for k,value in v.items() if k!='files'}
    final.update(source_root=read(OUT/'audit.json')['source_root'],source_pdf_count=51,
        excluded_whole_file_count=0,exact_duplicate_count=0,batch_count=len(receipts),
        website_url='https://maotong.me/maotongmusic/',browser_verification=ui,
        bilingual_status_counts=dict(statuses),language_counts=dict(languages),
        batches=[{k:r[k] for k in ('batch_id','authorized_count','public_pdf_verified_count','website_published_count','website_status')} for r in receipts])
    save(OUT/'publication.json',final)
    local_time=datetime.fromisoformat(v['published_at']).astimezone(ZoneInfo('America/Denver')).isoformat()
    lines=[
      '# 王顾亚投稿：近现代合唱乐谱文件夹上传回执','',
      f'已于{local_time}（America/Denver）同步正式网站。新增 **51份、2,108页**，合计 **{v["bytes"]:,}字节**，投稿人均为“王顾亚”。乐谱总数由5,624份增至 **5,675份**，25份音乐文献保持原样。','',
      '[查看网站用户投稿](https://maotong.me/maotongmusic/?view=submissions#mainContentArea)','',
      '## 整理与核验','',
      '- 51份源PDF全部解析、渲染成功，完整查看22张全页总览及9张标题／首尾页索引；歌词、编制、作品交界、作者、版本及异常处另放大核对。没有需整份排除的文件，所有51份源文件保持原字节。此为文件及元数据核验，不是逐音符校勘。',
      f'- 原文与中文同时保留，版别及合订范围写入标题或简介。有据中文题名{statuses["reference"]}份，暂译{statuses["provisional"]}份；暂译在网站单独标注，译名与作品身份依据单独留存。',
      '- 原作演唱语言：'+'、'.join(f'{k}{n}份' for k,n in languages.items())+'。不把封面、说明、翻译、译配或诗歌更早的语言自动当作当前配乐的原演唱语言。',
      '- 分六批上传，批量页数依次为477、1,019、206、186、87、133页。51份公开PDF逐份完整回下载，文件大小与SHA-256均和源文件一致。',
      '- 线上完整目录快照与本地内容及摘要相同；浏览器核对总量、投稿列表、署名、双语标题、中文搜索、详情及PDF链接。',
      '- 原有5,624条目录、原有存储清单、投稿数据库原记录、文献和站点设置通过保留检查；历史有意下架的610份未被重新收录。严格目录及存储清单检查通过。',
      '- 没有字节相同的整份副本。独立源文件中的单曲也可能出现在演出曲集中，但单曲、合订范围、声部和编配不同，分别说明，并未从曲集再拆出新PDF。',
      '- 用户授权“继续上传”，投稿人沿用王顾亚，延续此前核验后批量上传并同步网站的授权。来源核验依用户指示不开展，不记作已确认来源。','',
      '## 关键范围与著录','',
      '- 《海豹摇篮曲》SSA与SATB两版分别收录；《假如生活欺骗了你》11页含打击乐编配与13页降B调编配也分别保留。',
      '- little man in a hurry前24页为完整本曲，末2页为伯恩斯坦Chichester Psalms第二乐章的印刷页19—20片段；没有误记为Five Hebrew Love Songs或完整第二部作品。',
      '- The Fire Dance of Luna文件实含两首：Darius Lim本曲17页，及Deborah Govenor的Remember Me七页（原印刷页2—8）。使用者页眉不当作作曲家。',
      '- Five Hebrew Love Songs是Whitacre谱写的希伯来情歌，不是传统民歌；英语释义不使其变为多语种。',
      '- Jenkins的Requiem含拉丁原词与日语俳句；Gloria、Stabat Mater、Stella natalis、The Armed Man、The Peacemakers按实际原词保留多语种。Te Deum仍为拉丁语。',
      '- Rutter的Magnificat为本人作曲的完整钢琴声乐谱，英语诗歌Of a Rose确是原作的一部分；不能仅按经文标题记成纯拉丁语。',
      '- 《雪之华》当前为韩语译配谱，语言按原作品记“日语”，译配在版本说明保留；为正确接纳该值，本地校验器语言表补入“日语”，网页筛选随目录自动生成。',
      '- 音乐剧演出曲集按具体选曲及舞台版本判断：On My Own为1985英语版歌曲，不能从全剧法语初版起源自动套成法语，也不因韩语译配将整册记成多语种；该项在第六批上传前更正并留存前后记录。',
      '- Frauenliebe und -leben为Nam-gyu Jung混声合唱改编全八首，非原独唱谱；Dirait-on为玫瑰之歌第5首，封面虽列全套，当前文件不冒充整套。',
      '- 51份保留原始扫描、装订边、水印、横向页和批注；未重排、拆分、重压缩或补写原PDF。','',
      '## 新增51份清单','','| 序号 | 双语标题 | 页数 | 原作语言 | 源文件 |','| --- | --- | ---: | --- | --- |']
    for m in metadata:
        n=m['n'];r=files[n]
        lines.append(f'| {n:02d} | [{m["title"]}](https://maotong.me/maotongmusic/?score={r["public_id"]}) | {r["pages"]} | {m["language"]} | {inventory[n]["relative_path"]} |')
    lines+=['',f'发布版本：`{v["revision"]}`。','',
      '凭据：[全量核验](verification.json)、[上线回执](publication.json)、[双语元数据与身份依据](metadata.json)、[目视检查范围](visual_review.json)、[上传前语言更正](prepublication_corrections/51-language/receipt.json)、[浏览器核验](online_ui_verification.json)、[上线截图](online-proof.jpg)。','']
    (OUT/'report.md').write_text('\n'.join(lines),encoding='utf-8')
    print('Saved modern choral report and receipt: 51 scores')

if __name__=='__main__':main()
