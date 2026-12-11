"""Score-specific bilingual metadata for the second Wang Guya submission."""
from pathlib import Path
from prepare_romantic_folder_20261104 import OUT, read, save

SOURCES={
 'literal':dict(label='据当前谱面的原题、原词及作品范围拟译',location='未取得足以认定通行译名的中文用例，明确标为暂译；不按同名套用其他作品'),
 'legacy_requiem':dict(label='本站同一作品既有中文译名',location='本批基线目录：Ein deutsches Requiem/德意志安魂曲，public_id 52f8163b-7c08-5925-8ac7-dacfde83436f；只沿用曲名，不合并总谱与钢琴谱'),
 'legacy_faure':dict(label='本站同一作品既有中文译名',location='本批基线目录：Requiem in D Minor, Op.48/安魂曲，public_id c91a8e6b-4387-5899-9b65-09d05b08e010；本批为另一总谱版本'),
 'romeo':dict(label='国家大剧院：柏辽兹《罗密欧与朱丽叶》',url='https://www.chncpa.org/ycxm/201611/t20161121_163301.html',location='节目说明；指柏辽兹戏剧交响曲，不是古诺同题歌剧'),
 'pierrot':dict(label='国家大剧院管弦乐团2023/24音乐季：勋伯格《月迷彼埃罗》',url='https://www.chncpa.org/subsite/NCPAO2023-24/chn/times.html',location='声乐套曲Pierrot Lunaire的介绍；别名保留月光下的彼埃罗'),
 'gurrelieder':dict(label='香港管弦乐团：卡基尔演出曲目',url='https://www.hkphil.org/sc/artist/karen-cargill',location='古雷之歌与Gurrelieder对应；仅借用中文名称'),
 'damnation':dict(label='香港管弦乐团：卡基尔演出曲目',url='https://www.hkphil.org/sc/artist/karen-cargill',location='浮士德的天谴与La Damnation de Faust对应；仅借用中文名称'),
}
IDENTITY_SOURCES=[
 dict(label='Anton Bruckner Institut Linz：WAB目录',url='https://abil.at/werke-anton-bruckner-wab/',purpose='区分三首Ave Maria、Christus factus est、弥撒及编制；当前谱件编制仍以实际谱面为准'),
 dict(label='Arnold Schönberg Center：Op.44',url='https://schoenberg.at/en/schoenberg/kompositionen/prelude-op-44',purpose='确认序曲含混声合唱，保留为声乐总谱'),
 dict(label='Arnold Schönberg Center：Op.39',url='https://schoenberg.at/en/schoenberg/kompositionen/kol-nidre-op-39',purpose='确认Rabbi、混声合唱及管弦乐作品身份；当前谱件正文英语'),
 dict(label='Schubert Online：D294',url='https://schubert-online.at/activpage/werke_einzelansicht.php?herkunft=allewerke&lang=E&top=1&werke_id=10127',purpose='Namensfeier首句、编制及作品号'),
 dict(label='Schubert Online：D609',url='https://schubert-online.at/activpage/werke_einzelansicht.php?herkunft=gattungeinzelansicht&lang=E&top=7&werke_id=1286',purpose='Lebenslust／Die Geselligkeit身份及两手钢琴伴奏'),
 dict(label='Schubert Online：D621',url='https://schubert-online.at/activpage/werke_einzelansicht.php?herkunft=allewerke&lang=E&top=7&werke_id=1370',purpose='Deutsche Trauermesse首句、原文德语与Strache版号E.St.19'),
]
BER='Hector Berlioz/柏辽兹';BR='Johannes Brahms/勃拉姆斯';BU='Anton Bruckner/布鲁克纳'
LI='Franz Liszt/李斯特';SC='Franz Schubert/舒伯特';SH='Arnold Schönberg/勋伯格'
VW='Ralph Vaughan Williams/沃恩·威廉斯';VE='Giuseppe Verdi/威尔第';RO='Gioachino Rossini/罗西尼'
FULL='宗教声乐作品总谱';SMALL='宗教声乐作品';CHOR='合唱作品';SEC='音乐会咏叹调/世俗康塔塔';OTHER='其他';BOOK='乐谱书/曲集'
M=[]

def add(n,original,zh,number,composer,voices,*,language='拉丁语',category=SMALL,version='',notes='',work='',count='',key='',source='literal',aliases=None,contents=None):
    title=original+' / '+zh+(', '+number if number else '')+('（'+version+'）' if version else '')
    bilingual=dict(schema_version=1,original_title=original,title_zh=zh,catalog_number=number,version_label=version,
        translation_status='provisional' if source=='literal' else 'legacy' if source.startswith('legacy') else 'reference',
        aliases_zh=aliases or [],translation_sources=[SOURCES[source]],notes='按当前谱件的作品身份、原词及实际范围著录。'+('中文为暂译。' if source=='literal' else ''),review_status='curated',batch_id='romantic-wang-guya-20261104',source_work=work)
    M.append(dict(n=n,title=title,composer=composer,work=work,category=category,sub_category='',voice_types=voices,voice_count=count,language=language,tonality=key,notes=notes,edition=version or '声乐谱',contents=contents or [],bilingual_title=bilingual,submitter_name='王顾亚'))

add(1,'Huit scènes de Faust','浮士德八场景','Op. 1',BER,'独唱、合唱、管弦乐',language='法语',category=OTHER,version='旧全集总谱',notes='Breitkopf & Härtel，版号H.B.30；实际为1829年八场景作品，不能与后来的La Damnation de Faust Op.24合并；法语原词，德英译词不计入语言。正文印刷页1—108，卷页107—214')
add(2,'La Mort d’Ophélie','奥菲莉娅之死','Op. 18 No. 2',BER,'女声二部合唱、管弦乐',language='法语',category=CHOR,version='管弦乐总谱',notes='Tristia第2首；Ernest Legouvé据莎士比亚改编词；两条人声谱表Soprani、Alti；H.B.28，印刷页1—14，附德英译词')
add(3,'Lélio ou le Retour à la vie','莱利奥，或重返生活','Op. 14b',BER,'朗诵、男高音、男中音、合唱、管弦乐（含钢琴伴奏段）',language='法语',category=OTHER,version='旧全集总谱',notes='抒情独角剧；含法语旁白及六段音乐，开头Le Pêcheur按本版为人声与钢琴，后续含管弦乐总谱，不把整本当作钢琴缩编；H.B.31；附德英译词')
add(4,'Messe solennelle','庄严弥撒','',BER,'独唱、混声合唱、管弦乐',category=FULL,version='Bärenreiter 1993总谱正文',notes='文件未附该版题名和导读；音乐从Introduction开始，印刷页3—257；第23卷信息来自原文件名，出版社与年份可见谱面，不将其误作Grande Messe des morts')
add(5,'La Damnation de Faust','浮士德的天谴','Op. 24',BER,'独唱、合唱、童声合唱、管弦乐',language='法语',category=OTHER,version='Bärenreiter总谱正文',source='damnation',notes='四部分戏剧传奇；Bärenreiter 1979，正文印刷页5—453；无封面和前置说明，保留原PDF范围；与1829年八场景分别收录')
add(6,'Roméo et Juliette','罗密欧与朱丽叶','Op. 17',BER,'独唱、合唱、管弦乐',language='法语',category=OTHER,version='戏剧交响曲总谱',source='romeo',notes='原文件名含Part 1，实际目录及音乐包含三部分，至和解宣誓终场；PDF1目录，2起正文印刷1—241；附德英译词，不将其标为纯器乐交响曲',contents=[dict(title='第一部分',pdf_page=2),dict(title='第二部分',pdf_page=43),dict(title='第三部分',pdf_page=156)])
add(7,'Ein deutsches Requiem','德意志安魂曲','Op. 45',BR,'女高音、男中音、混声合唱、管弦乐与管风琴',language='德语',category=FULL,version='旧全集总谱，含校订说明',source='legacy_requiem',notes='原文件名Op.04不正确，按实际德意志安魂曲Op.45著录；Eusebius Mandyczewski校订说明在文件开头，后接完整七乐章管弦乐总谱，原词德语，英语译词不计入作品语言；不是本站既有96页声乐缩编谱')
add(9,'Drei Quartette','三首声乐四重唱','Op. 31',BR,'混声四重唱或合唱、钢琴',language='德语',category=CHOR,version='Peters、Kurt Soldan版，整套',count='4',notes='Peters版号10516；Op.31正文印刷4—25，前附分套封面。包括Wechsellied zum Tanz、Neckereien、Der Gang zum Liebchen；与本站旧全集版不同')
add(10,'Drei Quartette','三首声乐四重唱','Op. 64',BR,'混声四重唱或合唱、钢琴',language='德语',category=CHOR,version='Peters、Kurt Soldan版，整套',count='4',notes='Peters版号10516；包括An die Heimat、Der Abend、Fragen；正文印刷26—51；与Op.31和Op.92分套收录，不当作一本包含所有四重唱的全集')
add(11,'Vier Quartette','四首声乐四重唱','Op. 92',BR,'混声四重唱或合唱、钢琴',language='德语',category=CHOR,version='Peters、Kurt Soldan版，整套',count='4',notes='Peters版号10516，正文印刷52—69；包括O schöne Nacht、Spätherbst、Abendlied、Warum；与本站Simrock德英对照版区别保留')
add(15,'Drei Motetten','三首经文歌','Op. 110',BR,'混声四至八部合唱，无伴奏（附排练钢琴）',language='德语',category=CHOR,version='旧全集合唱总谱，整套',notes='Breitkopf & Härtel，J.B.113；PDF1歌词页，2起音乐；三首Ich aber bin elend、Ach, arme Welt、Wenn wir in höchsten Nöten sein；钢琴注Nur zur Aushilfe beim Einstudieren，不能写作必需钢琴伴奏')
add(16,'Sechs Quartette','六首声乐四重唱','Op. 112',BR,'混声四重唱、钢琴',language='德语',category=CHOR,version='旧全集版，整套',count='4',notes='J.B.108；包括Sehnsucht、Nächtens及四首Zigeunerlieder；歌词均德语；曲名中的吉卜赛题材不等于匈牙利语演唱')
add(17,'Rinaldo','里纳尔多','Op. 50',BR,'男高音独唱、男声四部合唱、管弦乐',language='德语',category=SEC,version='旧全集管弦乐总谱',notes='Goethe词；本作是康塔塔，区别于亨德尔同名歌剧；J.B.91，PDF1词页、2起音乐，末页为旧全集出版目录')
add(18,'Liebeslieder-Walzer','爱之歌圆舞曲','Op. 52',BR,'混声四重唱、钢琴四手联弹',language='德语',category=CHOR,version='旧全集版，整套18首',notes='J.B.104；原题注明Gesang ad libitum，当前PDF完整印有人声及钢琴四手联弹，保留为声乐谱；与本站Simrock初版不同')
add(21,'Zwei Motetten','两首经文歌','Op. 74',BR,'混声四至五部合唱，无伴奏（附排练钢琴）',language='德语',category=CHOR,version='旧全集合唱总谱，整套',notes='J.B.112；两首Warum ist das Licht gegeben dem Mühseligen、O Heiland, reiß die Himmel auf；PDF1歌词，2起音乐；不与本站两分册初版合订文件合并')
add(23,'Messe in e-Moll','e小调第二弥撒','WAB 27',BU,'混声八部合唱、管风琴',category=FULL,version='V. Goller管风琴缩编',count='8',key='e小调',notes='Universal Edition，U.E.2915；封面列管乐或管风琴，本文件实际为Goller的Orgelauszug，不写成管乐队总谱；附编者说明')
add(24,'Requiem in d-Moll','d小调安魂曲','WAB 39',BU,'独唱、混声合唱、管弦乐与管风琴',category=FULL,version='Musikwissenschaftlicher Verlag总谱',key='d小调',notes='Bruckner Gesamtausgabe；蓝色原封、全集书名页及正文，保留管弦乐和人声，未拆作器乐分谱')
add(25,'Choralmesse für den Gründonnerstag','圣周四合唱弥撒','WAB 9',BU,'混声四部合唱，无伴奏',count='4',version='Alexander Reuter版',notes='谱面自笔稿依据A-WnMus.Hs.19697；实际含Christus factus est、Credo及后续弥撒段落，不是仅独立Christus factus est；原作编制及不含Kyrie、Gloria的结构按WAB目录核对')
add(26,'Kronstorfer Messe','克龙斯托夫弥撒','WAB 146',BU,'混声四部合唱，无伴奏',count='4',version='2024年排谱本',notes='谱面注明ohne Gloria und Credo；实际含Kyrie、Sanctus、Benedictus、Agnus Dei，不虚补另两段；原文件四页保留')
add(27,'Missa solemnis in B','降B大调庄严弥撒','WAB 29',BU,'独唱、混声合唱、管弦乐与管风琴',category=FULL,key='降B大调',version='Musikwissenschaftlicher Verlag总谱',notes='1975年全集印本；德语调名B为降B，不写作B大调；正文至Agnus Dei及Dona nobis pacem')
add(28,'Messe Nr. 1 in d-Moll','d小调第一弥撒','WAB 26',BU,'独唱、混声合唱、管弦乐与管风琴',category=FULL,key='d小调',version='Leopold Nowak总谱',notes='Bruckner Gesamtausgabe第16卷，Studienpartitur，1957；音乐与前置页合订')
add(29,'Messe Nr. 2 in e-Moll','e小调第二弥撒','WAB 27',BU,'混声八部合唱、管乐队',category=FULL,count='8',key='e小调',version='1882年第二稿，Nowak总谱',notes='封面Zweite Fassung 1882，1959年全集印本；与本批Goller管风琴缩编不同，保留完整管乐编制')
add(30,'Messe Nr. 3 in f-Moll','f小调第三弥撒','WAB 28',BU,'独唱、混声合唱、管弦乐与管风琴',category=FULL,key='f小调',version='Musikwissenschaftlicher Verlag总谱',notes='1960年Bruckner Gesamtausgabe印本；前附封面及全集书名页，正文到Agnus Dei结尾')
add(31,'Windhaager Messe','温德哈格弥撒','WAB 25',BU,'女低音、两圆号与管风琴',version='Alexander Reuter总谱',count='1',notes='封面及谱面明确Alt、Horn I/II in C、Orgel；不是混声四部合唱或完整管弦乐队；Alexander Reuter 2016，据手稿编辑')
add(32,'Christus factus est II','基督为我们顺从至死','WAB 10',BU,'混声八部合唱、两小提琴、三长号',category=CHOR,version='Alexander Reuter总谱',count='8',notes='谱面起始四条人声后续分部，另列两小提琴及三长号；WAB10为1873年第二次谱曲，与WAB11无伴奏版分开，不因同名合并')
add(33,'Ave Maria II','圣母颂','WAB 6',BU,'混声七部合唱，无伴奏',category=CHOR,count='7',version='Peters合唱版',notes='谱面1861；实际S、A I/II、T I/II、B I/II七声部，开头先四部后分部；Peters Nr.4185，版号11400；原文件名中的2不是二声部')
add(34,'Ave Maria III','圣母颂','WAB 7',BU,'女低音独唱、钢琴或管风琴或簧风琴',count='1',version='2016年排谱本',notes='原文件名Ave_Maria_2，谱内明确Ave Maria III、WAB7、Alto Solo；按实际作品更正；三种键盘伴奏选择依谱面保留')
add(35,'Ave Maria I','圣母颂','WAB 5',BU,'混声四部合唱及独唱、管风琴与大提琴',count='4',version='Alexander Reuter总谱',notes='题为für 4 Singstimmen mit Orgel- und Cellobegleitung；人声含solo与tutti区别，管风琴和大提琴同一组谱表；2016年编辑本')
add(36,'Ecce sacerdos magnus','看哪，这位大司祭','WAB 13',BU,'混声合唱、三长号与管风琴',category=CHOR,version='Peters、Berberich版',notes='1885年作品；Peters版号11400，正文印刷19—26；管风琴及三长号均在当前谱面，保留完整文件')
add(37,'Locus iste','此地乃上帝所造','WAB 23',BU,'混声四部合唱，无伴奏',category=CHOR,count='4',version='LilyPond 2020版',notes='题献H. H. Pater Otto Loidol；2020年排谱，CC BY-SA 4.0；三页谱，与站内两页旧扫描及其他现代排谱版式不同')
add(38,'Os justi','义人的口','WAB 30',BU,'混声合唱，无伴奏',category=CHOR,version='Alexander Reuter版',notes='谱头Graduale (Lydisch)；主体四部并有扩展分部；Alexander Reuter 2016，据自笔稿及St. Florian资料排谱；不按文件名把每一段都强制标成固定八声部')
add(39,'Christus factus est','基督为我们顺从至死','WAB 11',BU,'混声四部合唱，无伴奏',category=CHOR,count='4',version='Alexander Reuter版',notes='1884年第三次谱曲，四部无伴奏；与WAB10带小提琴、长号版本分别保留')
add(40,'Drei Gedichte von Emanuel Geibel','盖贝尔诗三首','Op. 29','Robert Schumann/舒曼','独唱、混声合唱、钢琴',language='德语',category=CHOR,version='Clara Schumann旧全集版，整套',notes='Breitkopf & Härtel，系列X、选编号101，版号R.S.101；当前18页只收本套三首，前封所列其他曲集不等于文件实际包含。包括Ländliches Lied、Lied、Zigeunerleben；保留钢琴伴奏及solo/tutti区别')
add(41,'Trois chansons de Charles d’Orléans','奥尔良的查理诗三首','', 'Claude Debussy/德彪西','混声合唱，无伴奏',language='法语',category=CHOR,version='Durand版，整套',notes='Durand 1909；三首Dieu! qu’il la fait bon regarder、Quant j’ai ouy le tabourin、Yver, vous n’estes qu’un villain；人声分部随曲目变化；不与勋伯格Pierrot lunaire混同')
add(43,'Cantique de Jean Racine','拉辛赞歌','Op. 11','Gabriel Fauré/福雷','混声四部合唱、管风琴或钢琴',language='法语',count='4',version='CPDL 2025版',aliases=['拉辛雅歌'],notes='题献César Franck；13页现代排谱；与本批10页Kalmus转录版不同，均使用拉辛法语原词')
add(44,'Cantique de Jean Racine','拉辛赞歌','Op. 11','Gabriel Fauré/福雷','混声四部合唱、管风琴或钢琴',language='法语',count='4',version='据Kalmus 6177转录版',aliases=['拉辛雅歌'],notes='CPDL 2003，谱注转录者Rafael Ornes，源版Kalmus No.6177；10页现代排谱；与2025年13页排谱版分别保留')
add(45,'Requiem','安魂曲','Op. 48','Gabriel Fauré/福雷','女高音、男中音、混声合唱、管弦乐与管风琴',category=FULL,version='1900年配器、Hamelle总谱',source='legacy_faure',notes='正文128页，J.Hamelle版；开头Introit et Kyrie及末尾In paradisum完整；为大型管弦乐版本，区别于较早室内编制及钢琴声乐缩编')
add(46,'Ungarische Krönungsmesse','匈牙利加冕弥撒','',LI,'独唱、混声合唱、钢琴（附管风琴提示）',category=FULL,version='Schuberth钢琴声乐谱',notes='原文件名Hungarian Messe；封面匈牙利语、拉丁语、德语三种文字，实际演唱歌词拉丁语；PDF4为Kyrie，谱中另有Orgel提示，主伴奏标PIANO，不写作管弦乐总谱',contents=[dict(title='Kyrie及声乐谱正文',pdf_page=4)])
add(47,'Messe für Männerchor','男声弥撒','',LI,'男声四部独唱与合唱、管风琴',category=FULL,version='旧全集版，含编辑报告',count='4',notes='Breitkopf & Härtel，Franz Liszts Musikalische Werke V/3；前14页为卷封、空白及编辑报告等，随后男声弥撒音乐正文；前封列Missa choralis和Requiem是所在卷信息，并非本文件另收这两首')
add(48,'Missa choralis','合唱弥撒','',LI,'独唱、混声四部合唱、管风琴',category=FULL,count='4',version='旧全集总谱',notes='题für gemischten Chor und Orgel，1865；34页连续音乐正文；不是管弦乐伴奏版本')
add(49,'Missa solennis zur Einweihung der Basilika in Gran','格兰大教堂祝圣庄严弥撒','',LI,'独唱、混声合唱、钢琴',category=FULL,version='Arthur Mees钢琴声乐谱',notes='封面英文Graner Messe，Schirmer 1900；Arthur Mees编辑；原题列原编制soli, chorus and orchestra，当前谱件明确Vocal Score，为钢琴缩编，保留书封及图书馆扫描前置页')
add(50,'Requiem','安魂曲','S. 12',LI,'男声四部独唱与合唱、管风琴（两小号、两长号及定音鼓可选）',category=FULL,count='4',version='旧全集总谱',notes='谱头明确Männerstimmen-Soli und Chor及器乐ad libitum；1867—68；54页含末页出版目录；不是混声合唱安魂曲')
add(51,'Der 23. Psalm','诗篇第二十三篇','',LI,'独唱（女高音或男高音）、竖琴、管风琴',language='德语',notes='首句Mein Gott, der ist mein Hirt；Gyula Pfeiffer整理排谱；当前题für eine Singstimme，不按诗篇同题其他版本误写成合唱')
add(52,'Der 13. Psalm','诗篇第十三篇','',LI,'男高音独唱、混声合唱、管弦乐',language='德语',category=FULL,version='旧版管弦乐总谱',notes='首句Herr, wie lange willst du meiner sogar vergessen；现代添加英文封面不改变原词德语；保留原谱正文与独唱、合唱及管弦乐编制')
add(53,'Pater noster II','主祷文第二首','',LI,'男声四部合唱、管风琴',count='4',version='旧全集版',notes='虽然原文件名Pater Noster1，谱内明确Pater noster II；1845创作、1852新订；Tenor I/II、Bass I/II，拉丁原词，版号F.L.V.47')
add(54,'Pater noster I: Das Vater unser','主祷文第一首','',LI,'混声四部合唱、管风琴',language='德语',count='4',version='旧全集版',notes='原文件名Pater Noster2，谱内明确Pater noster I. Das Vater unser；原词Vater unser, der du bist im Himmel为德语，不因拉丁通称写拉丁语；F.L.V.46')
add(55,'Der 137. Psalm','诗篇第一百三十七篇','',LI,'独唱、女声合唱、小提琴、竖琴与管风琴',language='德语',version='Gyula Pfeiffer整理版',notes='首句An den Wassern zu Babylon；当前文件明确eine Singstimme mit Frauenchor；与诗篇其他管弦乐版本区别保留')
add(56,'Te Deum laudamus II','感恩赞第二首','',LI,'男声合唱、管风琴',version='旧全集版',notes='原文件名Te Deum1，谱内为II，1859年；主体Tenor、Bass及分部；F.L.V.66，末页注1880年追加说明')
add(57,'Te Deum laudamus I','感恩赞第一首','',LI,'混声合唱、管风琴（圆号、小号、长号及定音鼓可选）',version='旧全集总谱',notes='原文件名Te Deum2，谱内为I，1853年；声乐与全部可选铜管、定音鼓同页合订；F.L.V.65')
add(58,'Die Legende von der heiligen Elisabeth','圣伊丽莎白传奇','',LI,'独唱、合唱、管弦乐与管风琴',language='德语',category=FULL,version='Kahnt清唱剧总谱',notes='清唱剧完整总谱；C.F.Kahnt Nachfolger，版号1729；前附两张题名页，正文后有作品使用动机及圣咏来源说明；仅卷封售价目录不当作收录分谱')
add(59,'Messa di Gloria','荣耀弥撒','', 'Giacomo Puccini/普契尼','独唱、混声合唱、室内管弦乐',category=FULL,version='Ingo Schulz室内乐队改编总谱',notes='封面明确Version for choir, soloists and chamber orchestra，Ingo Schulz 2004/2015；不是原大乐队配器版本；175页含封面及乐器清单')
add(60,'Requiem','安魂曲','', 'Giacomo Puccini/普契尼','混声三部合唱（女高音、男高音、男低音）、中提琴与管风琴',category=SMALL,count='3',version='Ricordi总谱',notes='谱头PER CORO A TRE VOCI MISTE, VIOLA E ORGANO；Ricordi版号152301；只含本首短篇安魂曲，不虚称完整传统弥撒全套')
add(61,'Petite Messe solennelle','小庄严弥撒','',RO,'独唱、混声合唱、管弦乐与管风琴',category=FULL,version='管弦乐版总谱',notes='谱头Messa solenne (Petite Messe solennelle)；408页为管弦乐配器总谱，非两钢琴与簧风琴原编制；正文始Kyrie，末页有Fine')
add(62,'Stabat Mater','圣母悼歌','',RO,'四独唱、混声合唱、管弦乐',category=FULL,version='Eulenburg、Lucian Tomelleri总谱',notes='封面指两女高音、男高音、男低音与合唱、管弦乐；Lucian Tomelleri据原稿及1842初版编订，E.E.6074；与Carus及Ricordi钢琴谱分别保留')
add(63,'Stabat Mater','圣母悼歌','',RO,'四独唱、混声合唱、钢琴',category=FULL,version='Ricordi钢琴声乐谱',notes='Ricordi 2007，CP49182、ISBN 979-0-040-49182-1；111页，正文1—109；为声乐钢琴缩编，保留原PDF，不重压缩约115MiB扫描件')
add(64,'Stabat Mater','圣母悼歌','',RO,'四独唱、混声合唱、管弦乐',category=FULL,version='Carus、Klaus Döge袖珍总谱',notes='Carus70.089/07，Klaus Döge编；216页含空白、前置说明、正文及出版目录；与Eulenburg总谱版本不同，分别保留；原扫描有装订孔及CamScanner页边标记')
add(65,'Pierrot lunaire','月迷彼埃罗','Op. 21',SH,'人声念唱、长笛兼短笛、单簧管兼低音单簧管、小提琴兼中提琴、大提琴、钢琴',language='德语',category='声乐套曲',version='21曲合订室内乐总谱',source='pierrot',aliases=['月光下的彼埃罗','月光下的皮埃罗'],notes='三部分各七曲；当前为原书印刷63—136的完整21曲谱页，开头Mondestrunken至O alter Duft；人声为Sprechstimme／念唱，不写为普通钢琴伴奏独唱歌曲集')
add(66,'A Survivor from Warsaw','华沙幸存者','Op. 46',SH,'朗诵、男声合唱、管弦乐',language='多语种',category=OTHER,version='Bomart 1949总谱',notes='英语叙述包含德语军官命令，末段男声合唱为希伯来语Shema Yisrael，属于作品原文本身的多语言；不因译文而标多语种。23页完整总谱')
add(67,'Gurrelieder','古雷之歌','',SH,'独唱、朗诵、多合唱团与大型管弦乐',language='德语',category=OTHER,version='Universal Edition手稿影印总谱',source='gurrelieder',notes='UE5697；179页音乐正文，含作曲家手写谱与修订；德语演唱文本为Robert Franz Arnold据Jacobsen丹麦诗所译，作品实际原词德语，不按诗人国籍标丹麦语')
add(68,'Kol nidre','一切誓愿','Op. 39',SH,'朗诵（Rabbi）、混声合唱、管弦乐',language='英语',category=FULL,version='Boelke-Bomart 1949总谱正文',notes='正文印刷3—60，未附封面及前置页；实际英语原词，Rabbi在谱中以定高及节奏记写；德语乐器名称和演奏标记不构成德语演唱；原题为传统祷文的亚兰语名称，不能仅凭题名将全曲标希伯来语')
add(69,'Prelude for mixed chorus and orchestra','混声合唱与管弦乐序曲','Op. 44',SH,'无词混声合唱、管弦乐',language='无词',category=OTHER,version='总谱正文',notes='Genesis Suite的开篇，正文印刷63—89；含合唱谱线及无词发声，按Arnold Schönberg Center作品页核对，保留为声乐总谱；谱面指示末尾无停顿进入The Creation，当前PDF只含本序曲，不虚称整套Genesis Suite')
add(70,'Messe Nr. 1 in F-Dur','F大调第一弥撒','D. 105',SC,'独唱、混声合唱、管弦乐',category=FULL,key='F大调',version='现代排谱总谱',notes='正文从Kyrie至Agnus Dei；114页，含人声和全部管弦乐谱表；原词拉丁语，不因作曲家德语母语标德语')
add(71,'Requiem in c-Moll','c小调安魂曲残篇','D. 453',SC,'独唱、混声合唱、管弦乐',category=FULL,key='c小调',version='Carvaz 2023总谱，原作未完成',notes='题Introitus und Kyrie；末页明确Das Manuskript bricht hier ab，原作在此中断，作为作品残篇收录，不伪称完整安魂弥撒；保留未写满的谱表，不补写音乐')
add(72,'Chor der Engel','天使合唱','D. 440',SC,'混声四部合唱，无伴奏',language='德语',category=CHOR,count='4',version='旧全集版',work='Goethe: Faust',notes='首句Christ ist erstanden；谱题aus Goethe’s Faust，1816年6月；Schuberts Werke系列17 No.15，F.S.213；两页完整独立合唱')
add(73,'Lebenslust','生活的欢乐','D. 609',SC,'混声四重唱、钢琴',language='德语',category=CHOR,count='4',version='旧全集版',notes='首句Wer Lebenslust fühlet，别题Die Geselligkeit；F.S.253，系列17 No.13；Schubert Online核对D609及两手钢琴伴奏，不以同名套用其他歌曲')
add(74,'Magnificat','尊主颂','D. 486',SC,'独唱、混声合唱、管弦乐',category=FULL,key='C大调',version='旧全集总谱',notes='当前封面标C Major D486；封面和空白后为旧全集音乐正文；末段Amen，保留完整26页')
add(75,'Namensfeier','命名日庆典康塔塔','D. 294',SC,'女高音、男高音、男低音、混声合唱与管弦乐',language='德语',category=SEC,version='旧全集总谱',notes='首句Erhabner, verehrter Freund der Jugend；1815年9月27日；Schubert Online以首句、日期、编制对应D294；不与其他命名日或生日题材康塔塔合并')
add(76,'Tantum ergo','如此伟大的圣事','D. 460',SC,'女高音独唱、混声合唱、管弦乐与管风琴',key='C大调',version='旧全集总谱',notes='谱面1816年8月，献Michael Holzer，系列14 No.7、F.S.164；本曲C大调，非本批D730降B大调版本；四页正文保存完整')
add(77,'Tantum ergo','如此伟大的圣事','D. 730',SC,'独唱、混声合唱、管弦乐与管风琴',key='降B大调',version='Carvaz 2023总谱',notes='谱面1821年8月16日；十二页现代排谱，标题in B按德语调名为降B大调；与D460不是同曲不同排版')
add(78,'Deutsche Trauermesse','德语追思弥撒','D. 621',SC,'混声四部合唱、管风琴',language='德语',count='4',version='Edition Strache版',notes='谱头Requiem，首句Bei des Entschlafnen Trauerbahre；E.St.19，印刷页7—13；依Schubert Online核对1928年版与原作身份；十段礼仪曲，各段有领唱与全体交替，不当作拉丁安魂曲')
add(79,'Messe Nr. 5 in As-Dur','降A大调第五弥撒','D. 678',SC,'独唱、混声合唱、管弦乐与管风琴',category=FULL,key='降A大调',version='旧全集总谱',notes='本文件168页含新加封面及空白；其后正文按原旧版版式保留，不凭后加英文封面推断为新校勘版')
add(80,'Messe Nr. 3 in B-Dur','降B大调第三弥撒','D. 324',SC,'独唱、混声合唱、管弦乐与管风琴',category=FULL,key='降B大调',version='旧全集总谱',notes='封面Bb即降B大调；54页含新加封面、空白及52页旧版音乐正文')
add(81,'Messe Nr. 4 in C-Dur','C大调第四弥撒','Op. 48, D. 452；附D. 961',SC,'独唱、混声合唱、管弦乐与管风琴',category=FULL,key='C大调',version='旧全集总谱，含第二版Benedictus附录',notes='并非缺Agnus Dei：PDF35—40为Agnus Dei，41—46明确为Anhang: Zweites Benedictus（D961），末尾Segue Osanna为回接指示；完整主谱及附录合订保留',contents=[dict(title='Agnus Dei',pdf_page=35),dict(title='附录：第二版Benedictus',pdf_page=41)])
add(82,'Messe Nr. 6 in Es-Dur','降E大调第六弥撒','D. 950',SC,'独唱、混声合唱、管弦乐',category=FULL,key='降E大调',version='旧全集总谱',notes='160页含新加英文封面、空白及158页旧版音乐正文；末页Dona nobis pacem结束，原词拉丁语')
add(83,'Stabat Mater','圣母悼歌','D. 383',SC,'独唱、混声合唱、管弦乐',language='德语',category=FULL,key='f小调',version='旧全集总谱',notes='F.G.Klopstock德语诗Jesus Christus schwebt am Kreuze；封面German Text明确，不因拉丁通称Stabat Mater而标拉丁语；68页含封面和空白')
add(84,'Deutsche Messe','德语弥撒','D. 872',SC,'混声四部合唱、管乐、定音鼓、管风琴与可选低音',language='德语',category=FULL,count='4',version='旧全集总谱，含主祷文附录',notes='谱面正式题Gesänge zur Feier des heiligen Opfers der Messe nebst einem Anhange: Das Gebet des Herrn，Johann Philipp Neumann词；含八段正文及Das Gebet des Herrn，不因Messe体裁写拉丁语')
add(85,'Messe Nr. 2 in G-Dur','G大调第二弥撒','D. 167',SC,'独唱、混声四部合唱、管弦乐与管风琴',category=FULL,key='G大调',version='现代排谱总谱',notes='封面写für vier Singstimmen, Orchester und Orgel；40页含前置及末尾空白，按当前全谱编制著录')
add(86,'Dona nobis pacem','赐予我们和平','',VW,'女高音、男中音、混声合唱、管弦乐与管风琴',language='多语种',category=FULL,version='Oxford管弦乐总谱',notes='六段康塔塔；拉丁Dona nobis pacem与Whitman诗歌等英语原文共同构成作品，标多语种有实际歌词依据；Oxford 1971印本，129页音乐正文')
add(87,'Serenade to Music','音乐小夜曲','',VW,'十六位独唱、独奏小提琴与管弦乐',language='英语',category=OTHER,version='Oxford管弦乐总谱',notes='取自莎士比亚The Merchant of Venice；当前含16位独唱分配标记及小提琴独奏，并非纯管弦乐改编；Oxford 1938，44页')
add(88,'Three Shakespeare Songs','莎士比亚之歌三首','',VW,'混声合唱，无伴奏（附排练钢琴）',language='英语',category=CHOR,version='Oxford版，整套',notes='Oxford 1951；Full Fathom Five、The Cloud-Capp’d Towers、Over Hill, Over Dale三首；首曲女高音分部，声部数量随段落扩展；钢琴仅供排练')
add(89,'Five Mystical Songs','五首神秘之歌','',VW,'男中音独唱、混声合唱、管弦乐',language='英语',category=FULL,version='Kalmus管弦乐总谱，整套',notes='George Herbert词；虽原文件名含I. Easter，实际含Easter、I Got Me Flowers、Love Bade Me Welcome、The Call、Antiphon全部五首；不只按第1首命名')
add(90,'Mass in G minor','g小调弥撒','',VW,'四独唱、双混声合唱，无伴奏（管风琴可选）',category=FULL,key='g小调',version='Curwen合唱总谱',notes='J.Curwen & Sons 1923，版号42827；为SATB独唱及双合唱团；谱附管风琴ad libitum，不写作必需钢琴伴奏或管弦乐总谱')
add(91,'Te Deum in G','G大调感恩赞','',VW,'合唱、管风琴',language='英语',key='G大调',version='Oxford 1928版',notes='封面为坎特伯雷大主教就职而作；原词We praise thee, O God为英语；含齐唱与Decani／Cantoris呼应，不将拉丁体裁标题当演唱语言')
add(92,'Magnificat','尊主颂','',VW,'女低音独唱、女声合唱、长笛与钢琴',language='英语',category=FULL,version='长笛与钢琴缩编谱',notes='封面明确contralto solo, female chorus and orchestra，当前为flute and piano reduction；保留长笛独立谱线；歌词含Hail, Mary，实际英语，非拉丁Magnificat原词版本')
add(93,'O clap your hands','万民哪，你们当拍掌','',VW,'混声四部合唱、管风琴',language='英语',count='4',version='作曲家管风琴缩编版',notes='Galaxy版，S.&B.2222；题头原编制铜管、定音鼓等，但同时明确Arranged here for accompaniment of Organ only，当前PDF只含管风琴缩编，不虚列已附铜管分谱')
add(94,'Ave Maria','圣母颂','',VE,'混声四部合唱，无伴奏',category=CHOR,count='4',version='谜样音阶四声部版',work='Quattro pezzi sacri / 四首圣乐',notes='谱头Scala enigmatica armonizzata a quattro voci；实际拉丁歌词，四首圣乐中的Ave Maria，不与威尔第其他同题独唱歌曲混淆')
add(95,'Te Deum','感恩赞','',VE,'双混声四部合唱、管弦乐',category=FULL,count='8',version='Ricordi 1898总谱',work='Quattro pezzi sacri / 四首圣乐',notes='原封及尾封保留；Ricordi1898，版号101730；为四首圣乐中的独立Te Deum，当前文件不含另外三曲')
add(96,'Pater noster','主祷文','',VE,'混声五部合唱，无伴奏',language='意大利语',category=CHOR,count='5',version='现代排谱本',notes='题Dante Alighieri，原词O Padre nostro che ne’ cieli stai；实际SSATB五声部；标题拉丁语不能据此把意大利原词标成拉丁语')
add(97,'Stabat Mater','圣母悼歌','',VE,'混声四部合唱、管弦乐',category=FULL,count='4',version='Ricordi 1898总谱',work='Quattro pezzi sacri / 四首圣乐',notes='Ricordi1898，版号101720；原封及尾封完整；当前只含该独立Stabat Mater，原词拉丁语')
add(98,'Laudi alla Vergine Maria','圣母玛利亚赞歌','',VE,'女声四部合唱，无伴奏',language='意大利语',category=CHOR,count='4',version='现代排谱本',work='Quattro pezzi sacri / 四首圣乐',notes='SSAA；但丁Paradiso第三十三歌，首句Vergine madre, figlia del tuo Figlio；末页意大利原文及德语译文不使演唱语言变成多语种')
add(99,'Messa da Requiem','安魂弥撒','',VE,'四独唱、混声合唱、管弦乐',category=FULL,version='旧版管弦乐总谱',notes='四独唱为女高音、女中音、男高音、男低音；含完整七大段及Dies irae各分段；PDF1后加英文封面，2为旧版目录，3起正文1—204，德语书目说明不计入演唱语言')

def main():
    inventory={r['n']:r for r in read(OUT/'source_inventory.json')}
    excluded=[dict(n=n,reason='same_edition_scan_already_in_catalog',existing_public_id=public_id) for n,public_id in {8:'dd4ae6d4-b6d1-46ca-808d-d4e1a6440cc3',12:'7e7da903-3ed5-434d-beb9-439b322259e5',20:'7a5b0248-dc5e-406d-a35d-6be8c9a5adc2',22:'8fcb3e7e-445d-40a2-aa6b-5365ef8fc506'}.items()]
    excluded.append(dict(n=42,reason='same_74_pages_as_folder_copy',kept_n=65))
    assert {m['n'] for m in M}==set(inventory)-{r['n'] for r in excluded}
    for m in M:
        row=inventory[m['n']];m['page_count']=row['page_count']
        m['bilingual_title']['source_title']=Path(row['source_path']).stem
        assert all(1<=r['pdf_page']<=row['page_count'] for r in m['contents'])
    save(OUT/'metadata.json',dict(submitter_name='王顾亚',entries=M,sources=SOURCES,identity_sources=IDENTITY_SOURCES,source_review_status='deferred_by_user'))
    save(OUT/'excluded_after_review.json',excluded)
    print('Prepared',len(M),'entries;',sum(r['page_count'] for r in M),'pages')

if __name__=='__main__':main()
