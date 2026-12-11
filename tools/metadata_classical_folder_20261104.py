"""Freeze manually reviewed Classical scores; never modify source PDFs."""
from pathlib import Path
from prepare_classical_folder_20261104 import ROOT, OUT, read, save

PREFIX = 'classical-wang-guya-20261104'
FULL, REL, CHOR = '宗教声乐作品总谱', '宗教声乐作品', '合唱作品'
S = '女高音、女低音、男高音、男低音、混声合唱、管弦乐'
H = 'Franz Joseph Haydn/海顿'
B = 'Ludwig van Beethoven/贝多芬'
M = 'Wolfgang Amadeus Mozart/莫扎特'

# n, original, Chinese, catalogue, edition, composer, category, voices, language, key, edition notes
ROWS = [
 (1, 'Chorfantasie', '合唱幻想曲', 'Op. 80', '管弦乐总谱', B, CHOR,
  '钢琴独奏、六位独唱、混声合唱、管弦乐', '德语', 'c小调',
  '旧版总谱，PDF第3页起为印刷页1—56；含较长钢琴与乐队引子及终段声乐，保留全曲，不拆出器乐段。现代英语封面不改变德语原词语言。'),
 (2, 'Symphonie Nr. 9: Finale', '第九交响曲：终乐章', 'Op. 125', 'Bärenreiter原典总谱，仅第四乐章', B, CHOR, S, '德语', 'd小调',
  '始于印刷页195的Presto，含完整第四乐章至印刷页329及末页出版广告；不是四乐章整部交响曲。与本站已有71页钢琴声乐谱保持独立。109页同版后半部文件逐页渲染一致，另列排除清单。'),
 (3, 'Meeresstille und glückliche Fahrt', '风平浪静与幸福的航行', 'Op. 112', '管弦乐总谱', B, CHOR,
  '混声合唱、管弦乐', '德语', 'D大调',
  '歌德德语原诗，混声四部合唱与管弦乐。现代英语封面后为旧版总谱，PDF第3页起为印刷页1—28。'),
 (4, 'Christus am Ölberge', '基督在橄榄山上', 'Op. 85', '管弦乐总谱', B, FULL,
  '女高音、男高音、男低音、混声合唱、管弦乐', '德语', '',
  '德语清唱剧，Seraph女高音、Jesus男高音、Petrus男低音及混声合唱。现代英语封面后为旧版总谱，印刷页1—124；不按封面文字推定全曲单一调性。'),
 (5, 'Missa solemnis', '庄严弥撒', 'Op. 123', '旧版管弦乐总谱', B, FULL, S+'、管风琴', '拉丁语', 'D大调',
  '现代封面误印Op.117，按PDF第7页乐谱标题及作品身份更正为Op.123；原PDF不改写。前附拉丁歌词及德语译文，乐谱印刷页1—259，含Kyrie、Gloria、Credo、Sanctus/Benedictus、Agnus Dei。德译不计入演唱语言。与已有Jadassohn钢琴声乐谱不同。'),
 (6, 'Messe in C-Dur', 'C大调弥撒', 'Op. 86', '旧全集管弦乐总谱', B, FULL, S+'、管风琴', '拉丁语', 'C大调',
  'Breitkopf & Härtel，Beethovens Werke第19系列No.204。PDF第3页起为印刷页1—138。与本站已有Carl Reinecke缩编65页钢琴声乐谱不同。'),
 (8, 'Heiligmesse', '圣弥撒', 'Hob. XXII:10', '钢琴声乐谱', H, REL,
  '独唱、混声合唱、钢琴', '拉丁语', '降B大调',
  '旧版Mass No.9钢琴声乐谱，包含完整弥撒各部，并非本站现有Gloria单段的重复。历史出版曲序No.9不替代Hoboken作品号。中文为按Heiligmesse拟定的暂译；别题Missa Sancti Bernardi von Offida。'),
 (9, 'Die Schöpfung', '创世纪', 'Hob. XXI:2', 'Carus 51.990/03钢琴声乐谱', H, REL,
  '女高音、男高音、男低音、混声合唱、钢琴', '德语', '',
  'Wolfgang Gersthofer编订、Paul Horn钢琴缩编，164页。本谱歌词为德语，双语目录和前言不使作品成为多语种。与现有156页Julius Stern钢琴声乐谱及本批231页总谱分别保留。沿用本站译名“创世纪”。'),
 (10, 'Die Jahreszeiten', '四季', 'Hob. XXI:3', 'Peters管弦乐总谱', H, '其他',
  '女高音、男高音、男低音、混声合唱、管弦乐', '德语', '',
  '世俗清唱剧，含春夏秋冬四部。英语封面、德语原词与英语译词对照；语言按德语原词著录。312页管弦乐总谱，与本站204页钢琴声乐谱、独立咏叹调选段分别保留。'),
 (11, 'Die Schöpfung', '创世纪', 'Hob. XXI:2', '旧版管弦乐总谱', H, FULL,
  '女高音、男高音、男低音、混声合唱、管弦乐', '德语', '',
  '英语现代封面和目录后为印刷页1—229总谱；德语原词，附英语译词。与本批Carus钢琴声乐谱和本站既有缩编版保持独立；沿用本站译名。'),
 (13, 'Missa brevis in F', 'F大调短弥撒', 'Hob. XXII:1', 'DVG 2020总谱，内嵌配套文件', H, FULL,
  '两位女高音、混声合唱、两把小提琴、管风琴、低音乐器', '拉丁语', 'F大调',
  '44页平板格式总谱，DVG 2020；正文PDF第3—41页。原PDF内嵌11个配套文件（6个Finale MUS数据文件、5个PDF共38页），另行完成静态结构及嵌入PDF全页检查后原样保留，不运行MUS、不拆分或另行上架器乐分部。目录页数仅计主PDF44页。'),
 (14, 'Missa in tempore belli', '战争时期弥撒', 'Hob. XXII:9', '管弦乐总谱正文，不含单簧管附录', H, FULL,
  S+'、管风琴', '拉丁语', 'C大调',
  '别称Paukenmesse（定音鼓弥撒，暂译）。PDF第3页Kyrie第一小节起，至第79页Dona nobis pacem结束，主体音乐齐全。目录提及第80页开始的附录单簧管声部，但本文件未附，不写成含全套演出材料。'),
 (15, 'Missa in angustiis (Nelsonmesse)', '纳尔逊弥撒', 'Hob. XXII:11', '历史抄本总谱，含追加Gloria段', H, FULL,
  S+'、管风琴', '拉丁语', 'd小调',
  '历史馆藏抄本，封面Messe No.3、法语扉页Messe à 4 Voix及增配木管、圆号等编制，不能当作原始简配版。按扉页历史曲序、d小调开头与音乐内容核对Nelsonmesse身份。PDF第11页起正文，至第114页Dona nobis pacem Fine；第117—127页另有Quoniam/Cum Sancto Spiritu段，末尾为装订空白页。保留旧抄本、污渍及装订页的原始影像。'),
 (17, 'Stabat Mater', '圣母悼歌', 'Hob. XXbis', 'Bärenreiter BA 4346管弦乐总谱正文', H, FULL,
  S+'、管风琴或羽管键琴', '拉丁语', 'g小调',
  '14个分曲，168页总谱正文；谱面含完整乐队谱表，并非钢琴声乐缩编。开头有关演出缩减编制的说明不改变当前谱件类型。目录号采用Hob.XXbis，不混用其他作品号。'),
 (18, 'Theresienmesse', '特蕾西亚弥撒', 'Hob. XXII:12', '旧版管弦乐总谱', H, FULL,
  S+'、管风琴', '拉丁语', '降B大调',
  '封面及空白页后为印刷页1—132，包含完整弥撒各部。特蕾西亚为标题专名的暂译，原题完整保留。'),
 (19, 'Requiem', '安魂曲', 'K. 626', '莫扎特原作残篇，Nowak 1965版', M, FULL,
  S+'、管风琴', '拉丁语', 'd小调',
  '新莫扎特全集Leopold Nowak 1965版，扉页明确Fragment nach Mozarts eigenhändiger Niederschrift。正文采用原作未完成形态，不是Süßmayr续成版。当前PDF含音乐页3—58和附录至61页（Rex tremendae及Amen赋格草稿），第60页为横向手稿影像，保留其方向。与本站81页钢琴声乐续成版和Lacrimosa选段不同。'),
 (20, 'Great Mass in c minor', 'c小调大弥撒', 'K. 427 (417a)', 'Philip Legge补配总谱，含附录', M, FULL,
  '两位女高音、男高音、男低音、混声合唱与双合唱、管弦乐、管风琴', '拉丁语', 'c小调',
  'Philip Legge 2001—2009排版、补配的演出总谱，共214页。K.427原作为未完成作品，当前文件不能标为莫扎特亲自完成的全本。正文至第156页；附录A第157—196页取材Missa longa K.262(246a)的Crucifixus、Et resurrexit、Et vitam等，附录B第197—214页明确题Missa aulica K.337的Agnus Dei/Dona nobis pacem。依当前谱面确认337，不采用外部列表误写的339。'),
 (21, 'Missa solemnis in C', 'C大调庄严弥撒', 'K. 337', '旧全集管弦乐总谱', M, FULL,
  S+'、管风琴', '拉丁语', 'C大调',
  'Breitkopf & Härtel旧莫扎特全集第1系列No.18，42页，卷页255—296；谱面题Missa。完整弥撒总谱，不与本批K.427附录内选用的Agnus Dei材料混为同一文件。'),
 (22, 'Vesperae solennes de confessore', '忏悔者庄严晚祷', 'K. 339', '旧全集管弦乐总谱', M, FULL,
  S+'、管风琴', '拉丁语', 'C大调',
  'Breitkopf & Härtel旧莫扎特全集第2系列No.7，卷页237—288；含Dixit Dominus、Confitebor、Beatus vir、Laudate pueri、Laudate Dominum、Magnificat六部。中文为暂译，不将Laudate Dominum单曲标题代替整部作品。'),
 (23, 'Exsultate, jubilate', '欢欣，雀跃', 'K. 165 (158a)', '旧全集管弦乐总谱', M, REL,
  '女高音、管弦乐、管风琴', '拉丁语', 'F大调',
  'Breitkopf & Härtel旧莫扎特全集第3系列No.22，16页；女高音独唱经文歌，含宣叙段及终曲Alleluja。不是只有Alleluja的节选，也不是钢琴伴奏版。中文按原题拟译。'),
 (24, 'Davide penitente', '悔罪的大卫', 'K. 469', '旧全集管弦乐总谱', M, FULL,
  '两位女高音、男高音、混声合唱、管弦乐', '意大利语', '',
  'Breitkopf & Härtel旧莫扎特全集第4系列No.95，127页。卷首另列本系列其他作品仅是总目录，当前正文为Davide penitente。原文歌词为意大利语，不能因宗教题材或借用弥撒音乐而记为拉丁语。'),
]

def source(label, url='', location=''):
    return dict(label=label, url=url, location=location)

def main():
    inventory = {r['n']:r for r in read(OUT/'source_inventory.json')}
    baseline = read(OUT/'baseline/data.json')
    refs = {
      1:[source('香港管弦乐团官方节目：貝多芬｜合唱幻想曲', 'https://www.hkphil.org/tc/concert/beethoven-choral-fantasy', '中文题名用例，Op.80；繁简转换')],
      4:[source('国家大剧院·央视古典音乐赏析：声歌作品', 'https://ncpa-classic.cntv.cn/gdyysx/4/index.shtml', '索引完整页面：贝多芬 基督在橄榄山上；Christus am Olberge Op.85')],
    }
    legacy = {5:'f9342a6f-335c-5173-8c04-7237e5db4fb8',6:'e5431b25-08bb-54b9-b38b-4199fb4da3c0',9:'62d1b546-f2af-548b-98be-2faaa438d979',10:'fe6b0119-c858-5df6-a9b7-7865bc0de96c',11:'62d1b546-f2af-548b-98be-2faaa438d979'}
    mozart_requiem = next(r for r in baseline if 'Requiem' in r['title'] and '莫扎特' in r.get('composer','') and '安魂曲' in r['title'])
    legacy[19] = mozart_requiem['public_id']
    identity = {
      5:[source('Henle：Missa solemnis D major op.123', 'https://www.henle.de/Missa-solemnis-D-major-op.-123/HN-9544', '作品号身份依据；当前PDF第7页明确op.123，现代封面误印117')],
      8:[source('Carus：Heiligmesse Hob.XXII:10', 'https://www.carus-verlag.com/musiknoten-und-aufnahmen/joseph-haydn-missa-sancti-bernardi-von-offida-in-b-4060800.html', '仅核对作品号和别题，不作为中文译名依据')],
      15:[source('Carus：Nelson Mass Hob.XXII:11', 'https://www.carus-verlag.com/en/carus-choir-coaches/joseph-haydn-missa-in-angustiis-in-d-4060991.html', '仅核对作品身份、d小调及别称；当前抄本以谱面为准')],
      17:[source('Henle：Stabat Mater，Hob.XXbis', 'https://www.henle.de/fr/Ser.-22-Vol.-1-Stabat-Mater/HN-5532', '只作编号核对，不称为中文译名用例')],
      19:[source('莫扎特基金会NMA：Requiem，Leopold Nowak 1965', 'https://dme.mozarteum.at/DME/nma/nma_toc.php?l=1&vsep=13', '原作残篇乐谱3—58页、附录及第61页草稿，与当前谱面核对')],
      20:[source('当前Philip Legge总谱', '', 'PDF第157页Missa longa KV262(246a)、第197页Missa aulica KV337；附录及补配身份按当前2009总谱，不按2006缩编前言或外部目录推定')],
    }
    entries=[]
    for n,orig,zh,catno,edition,composer,category,voices,language,key,notes in ROWS:
        status='provisional'
        sources=[source('据当前谱面的原题、原词及作品范围拟译', '', '未取得足以认定通行译名的中文用例，明确标为暂译')]
        if n in refs: status='reference';sources=refs[n]
        if n in legacy:
            old=next(r for r in baseline if r['public_id']==legacy[n])
            status='legacy';sources=[source('沿用本站同一作品的已有中文题名', 'https://maotong.me/maotongmusic/?score='+old['public_id'], old['title']+'；PDF版本分别保留')]
        bt=dict(schema_version=1,original_title=orig,title_zh=zh,catalog_number=catno,version_label=edition,
                translation_status=status,aliases_zh=[],translation_sources=sources,
                notes='按当前谱件的作品身份、原词和实际范围著录。'+('中文为暂译。' if status=='provisional' else ''),
                review_status='curated',batch_id=PREFIX,source_work='',source_title=Path(inventory[n]['source_path']).stem)
        if n==8:bt['aliases_original']=['Missa Sancti Bernardi von Offida']
        if n==14:bt['aliases_original']=['Paukenmesse'];bt['aliases_zh']=['定音鼓弥撒（暂译）']
        if n==15:bt['aliases_original']=['Messe No.3','Messe à 4 Voix']
        if n==1:bt['aliases_original']=['Choral Fantasy','Fantasie für Klavier, Chor und Orchester']
        entries.append(dict(n=n,title=f'{orig} / {zh}, {catno}（{edition}）',composer=composer,
            work='',category=category,sub_category='',voice_types=voices,voice_count='',language=language,
            tonality=key,notes=notes,edition=edition,contents=[],bilingual_title=bt,
            identity_sources=identity.get(n,[]),submitter_name='王顾亚',page_count=inventory[n]['page_count']))
    assert len(entries)==21 and sum(r['page_count'] for r in entries)==2593
    save(OUT/'metadata.json',dict(submitter_name='王顾亚',entries=entries))
    exclusions=[dict(n=n,source_path=inventory[n]['source_path'],sha256=inventory[n]['sha256'],reason=reason) for n,reason in [
       (7,'109页逐页渲染与02号136页总谱第28页起的后半部分一致；保留范围较完整的02号，不另列重复节选。'),
       (12,'实际只有Il ritorno di Tobia的48页器乐序曲，未含人声，按网站声乐方向不收录。'),
       (16,'44页实际为器乐版七言的引子及奏鸣曲I—IV；题辞不是声乐谱，按网站声乐方向不收录。')]]
    save(OUT/'exclusions.json',exclusions)
    save(OUT/'visual_review.json',dict(reviewed_file_numbers=[r['n'] for r in entries],
       all_contact_sheets_reviewed=True,all_source_file_numbers_reviewed=list(range(1,25)),
       main_pdf_pages_parsed_rendered=2794,main_contact_sheets_reviewed=28,
       header_contact_sheets_reviewed=4,existing_counterpart_sheets_reviewed=3,
       embedded_pdf_pages_parsed_rendered_reviewed=38,embedded_review_sheets=2,
       review_scope='All main PDF pages parsed/rendered and visually reviewed in contact sheets; selected enlarged titles, boundaries, scoring, lyrics, identities and anomalies checked. This is not note-by-note proofreading.',
       special_cases={'02-07':'All 109 suffix pages compared at 800px, pixel differences zero.',
         '05':'Cover misprint Op.117; music page confirms Op.123.',
         '13':'11 attachments statically reviewed; 38 embedded PDF pages reviewed, MUS not executed; container retained unchanged.',
         '15':'Historic augmented-wind copy with additional Gloria pages, not a modern original-instrumentation edition.',
         '19':'Original unfinished Mozart fragment, not Süßmayr completion.',
         '20':'Legge completing edition, appendix K.262 and K.337 checked directly.'}))
    save(OUT/'failures.initial.json',read(OUT/'failures.json')) if not (OUT/'failures.initial.json').exists() else None
    save(OUT/'failures.json',[])
    print(f'Frozen {len(entries)} scores, 2593 pages; excluded 3 files; all 24 source files reviewed')

if __name__=='__main__':main()
