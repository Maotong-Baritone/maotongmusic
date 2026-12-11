"""Curated metadata from rendered source pages and edition catalogues."""
import json
import re
from pathlib import Path
from prepare_piano_vocal_20261030 import OUT, ROOT
from prepare_book_folder_20261030 import read, save

BACH = 'Johann Sebastian Bach/巴赫'
SCARLATTI = 'Domenico Scarlatti/多梅尼科·斯卡拉蒂'
SCRIABIN = 'Alexander Scriabin/斯克里亚宾'
MOZART = 'Wolfgang Amadeus Mozart/莫扎特'
BGA_SOURCE = 'https://imslp.org/wiki/Bach-Gesellschaft_Ausgabe'
SCARLATTI_SOURCE = 'https://imslp.org/wiki/Opere_complete_per_clavicembalo_(Scarlatti,_Domenico)'

def main():
    rows = read(OUT/'source_inventory.json')
    entries = {}
    def add(n,title,composer=BACH,category='器乐独奏',sub_category='键盘独奏',voice_types='键盘独奏',language='',work='',tonality='',notes='',edition='用户提供的电子谱；按现有谱面著录，未核实的出版项不补写',voice_count=1,contents=None):
        row=next(r for r in rows if r['n']==n)
        if contents is None:
            contents=[dict(title=v['title'].strip(),pdf_page=v['pdf_page']) for v in row['outlines'] if v['depth']==0 and not re.search(r'^(BGA Band|Johann Sebastian Bach|Verzeichnis der Mitglieder|Frontpage)',v['title'])][:36]
        entries[n]=dict(n=n,title=title,work=work,composer=composer,category=category,sub_category=sub_category,voice_types=voice_types,voice_count=voice_count,language=language,tonality=tonality,edition=edition,notes=notes,contents=contents or [dict(title='文件起始',pdf_page=1)])

    add(1,'Le couteau（刀）',composer='Nadia Boulanger/娜迪亚·布朗热',category='艺术歌曲',sub_category='法国艺术歌曲',voice_types='独唱、钢琴',language='法语',notes='Camille Mauclair诗。谱面题名Le couteau；原文件名Elégy boulanger有误，与另一文件Nadia Boulanger Le couteau内容完全相同，合并收录；并非另一首Élégie。',edition='Ricordi扫描摘录，原书第25—27页，题署Nadia Boulanger')
    vocal={3:('Canon libre à la quinte（自由五度卡农）','女高音、男中音、钢琴','M. H. Brugnière词，谱面声部为Soprano与Bariton。'),4:('Pleure, pauvre Colette（哭吧，可怜的科莱特）','男高音二重唱（或女高音二重唱）、钢琴','Romance，Émile Deschamps词；两声部均题Tenore（Soprano）。'),5:('Le montagnard exilé（流亡的山民）','女高音、女中音、钢琴（或竖琴）','Chant élégiaque，Albert Duboys词；声部题Soprano、Mezzo-Soprano，伴奏题Pianoforte/Arpa。')}
    for n,(title,voices,note) in vocal.items():add(n,title,composer='Hector Berlioz/柏辽兹',category='艺术歌曲',sub_category='二重唱',voice_types=voices,voice_count=2,language='法语',notes=note+'原文为法语；谱下另配德语和英语译词，译词不计为作品原文语言。',edition='Breitkopf & Härtel旧版扫描摘录，含法语原词及德、英译配')
    add(6,'三首前奏曲',composer='张帅',voice_types='钢琴独奏',sub_category='钢琴独奏',notes='谱面收录三首前奏曲，按整组收录。')
    add(7,'音乐会练习曲 Op.25 No.3',composer='Anton Arensky/阿连斯基',voice_types='钢琴独奏',sub_category='钢琴练习曲',notes='题署A. Arensky，献给S. Remizoff；文件俗称“茉莉花练习曲”，以谱面作品号为主题。')
    add(8,'钢琴初步教程 Op.599（Practical Method for Beginners）',composer='Carl Czerny/车尔尼',voice_types='钢琴独奏',sub_category='钢琴练习曲集',notes='保留现有教程PDF及练习编号；不将其作为文字论著。')
    add(9,'C大调小奏鸣曲 Op.36 No.1：第三乐章',composer='Muzio Clementi/克莱门蒂',voice_types='钢琴独奏',sub_category='小奏鸣曲选段',tonality='C大调',notes='仅第三乐章Vivace，两页带指法教学谱；不是整首小奏鸣曲。')
    add(10,'Automne（秋）Op.35 No.2',composer='Cécile Chaminade/夏米娜德',voice_types='钢琴独奏',sub_category='音乐会练习曲',notes='选自Études de concert；谱面题名Automne，献给Hélène Kryzanowska。')

    cantatas={11:(1,10,1),12:(11,20,2),13:(21,30,3),16:(31,40,4),19:(41,50,5),25:(71,80,8),29:(91,100,10),30:(101,110,11),31:(111,120,12),33:(121,130,13),35:(131,140,14),37:(141,150,15),39:(151,160,16),40:(161,170,17),42:(171,180,18),44:(181,190,19)}
    bga_notes='Bach-Gesellschaft旧全集扫描分卷，保留序言、校订及附录。部分旧版所收作品的现代作者归属可能与原刊不同，不能把旧版卷名当作所有附录作品的最终作者认定。'
    for row in rows:
        n=row['n']
        if not 11<=n<=55 or n in (51,54):continue
        vol=Path(row['relative_path']).stem.replace('BGA Band ','').replace('_','.')
        ed='Bach-Gesellschaft Ausgabe（BGA），Leipzig: Breitkopf & Härtel，第'+vol+'卷；旧版扫描'
        if n in cantatas:
            start,end,book=cantatas[n]
            add(n,f'巴赫旧全集 BGA {vol}：教会康塔塔集{book}（旧编号{start}—{end}）',category='宗教声乐作品总谱',sub_category='康塔塔总谱集',voice_types='独唱、合唱、乐队与通奏低音（各曲编制不同）',voice_count='',language='德语',work=f'Bach-Gesellschaft Ausgabe，第{vol}卷',notes=bga_notes,edition=ed)
        else:
            mapping={
                14:('圣诞清唱剧 BWV 248','宗教声乐作品总谱','清唱剧总谱','独唱、合唱、乐队与通奏低音','德语'),
                15:('b小调弥撒 BWV 232','宗教声乐作品总谱','弥撒曲总谱','独唱、合唱、乐队与通奏低音','拉丁语'),
                17:('四首弥撒曲 BWV 233—236','宗教声乐作品总谱','弥撒曲总谱集','独唱、合唱、乐队与通奏低音','拉丁语'),
                18:('室内乐集1：长笛、小提琴、维奥尔琴与键盘作品','室内乐','室内乐总谱集','长笛、小提琴、维奥尔琴、键盘与通奏低音（各曲编制不同）',''),
                20:('圣母颂、四首圣哉经及世俗康塔塔','乐谱书/曲集','宗教与世俗声乐总谱集','独唱、合唱、乐队与通奏低音（混合编制）','多语种'),
                21:('约翰受难曲与教会康塔塔集6','宗教声乐作品总谱','受难曲与康塔塔总谱','独唱、合唱、乐队与通奏低音','德语'),
                22:('平均律键盘曲集第一、二册 BWV 846—893','器乐独奏','键盘曲集','键盘独奏',''),
                23:('管风琴作品集1','器乐独奏','管风琴曲集','管风琴独奏',''),
                24:('古钢琴协奏曲与三重协奏曲','协奏曲总谱','键盘协奏曲总谱集','古钢琴、弦乐、通奏低音；三重协奏曲另有长笛、小提琴',''),
                26:('六首勃兰登堡协奏曲 BWV 1046—1051','协奏曲总谱','协奏曲总谱集','独奏乐器群、乐队与通奏低音（各曲编制不同）',''),
                27:('教会康塔塔集9与世俗声乐作品集2','乐谱书/曲集','康塔塔总谱集','独唱、合唱、乐队与通奏低音','德语'),
                28:('小提琴协奏曲、双古钢琴协奏曲与复活节清唱剧','乐谱书/曲集','协奏曲与清唱剧总谱集','小提琴、古钢琴、乐队；清唱剧另含独唱与合唱','德语'),
                32:('赋格的艺术与管风琴作品集2','器乐独奏','复调与管风琴作品集','键盘、管风琴；《赋格的艺术》采用复调总谱',''),
                34:('无伴奏小提琴、大提琴作品及康塔塔主题目录','器乐独奏','无伴奏弦乐作品集','小提琴独奏、大提琴独奏（分别成曲）',''),
                36:('世俗声乐作品集3','音乐会咏叹调/世俗康塔塔','世俗康塔塔总谱集','独唱、合唱、乐队与通奏低音','德语'),
                38:('管弦乐组曲、音乐的奉献及三古钢琴协奏曲','管弦乐/交响曲','管弦乐与室内乐总谱集','管弦乐、室内乐、键盘及通奏低音（各曲编制不同）',''),
                41:('世俗声乐作品集4','音乐会咏叹调/世俗康塔塔','世俗康塔塔总谱集','独唱、合唱、乐队与通奏低音','德语'),
                43:('键盘作品集4','器乐独奏','键盘曲集','键盘独奏',''),
                45:('管风琴作品集3','器乐独奏','管风琴曲集','管风琴独奏',''),
                46:('经文歌、圣咏与歌曲','合唱作品','经文歌、圣咏与歌曲集','合唱、独唱与通奏低音（各曲编制不同）','德语'),
                47:('管风琴作品集4','器乐独奏','管风琴曲集','管风琴独奏',''),
                48:('宗教声乐作品补编','宗教声乐作品总谱','宗教声乐总谱补编','独唱、合唱、乐队与通奏低音','多语种'),
                49:('键盘作品集5','器乐独奏','键盘曲集','键盘独奏',''),
                50:('室内乐集8与安娜·玛格达莱娜笔记本','乐谱书/曲集','室内乐与键盘、歌曲混合曲集','长笛、键盘、通奏低音与独唱（各曲编制不同）','德语'),
                52:('器乐作品补编与英、法组曲修订版','乐谱书/曲集','器乐补编与校订附录','键盘及其他器乐；附录含声乐片段','德语'),
                53:('路加受难曲 BWV 246（旧归巴赫）','宗教声乐作品总谱','受难曲总谱','独唱、合唱、乐队与通奏低音','德语'),
                55:('赋格的艺术 BWV 1080（Graeser编订补卷，1926）','室内乐','复调总谱','复调总谱（编制与配置方案见编者说明）',''),
            }
            title,category,sub,voices,language=mapping[n]
            extra=''
            if n==20:extra='合订BGA 11.1及11.2，实际包含拉丁语、德语及意大利语原文作品，因此标多语种。'
            if n==34:extra='后半册为教会康塔塔主题目录，不据目录说明文字增列器乐演唱语言。'
            if n==48:extra='实际收有拉丁语Gloria、Kyrie、Sanctus及德语康塔塔，故标多语种。'
            if n==53:extra='现代出版社Carus列为佚名、旧归巴赫；不据旧版题署认定J.S. Bach为作曲者。'
            add(n,f'巴赫旧全集 BGA {vol}：{title}',category=category,sub_category=sub,voice_types=voices,voice_count=1 if category=='器乐独奏' else '',language=language,work=f'Bach-Gesellschaft Ausgabe，第{vol}卷',notes=bga_notes+extra,edition=ed,composer='佚名' if n==53 else BACH)

    add(56,'C大调第三钢琴奏鸣曲 Op.25',composer='Erich Wolfgang Korngold/科恩戈尔德',voice_types='钢琴独奏',sub_category='钢琴奏鸣曲',tonality='C大调',notes='谱面题Sonate No.3 C dur，Op.25；原文件名中的no-1不是作品编号。')
    add(57,'白胡子星璇：传奇曲 Op.27 No.3',composer='黄于冰',voice_types='钢琴独奏',sub_category='钢琴独奏',notes='谱面署黄于冰，作于2021年10月23—27日；“白胡子星璇”为作品标题，并非作曲者。')
    add(58,'大奏鸣曲 Op.16（Grand Sonata）',composer='Carl Loewe',voice_types='钢琴独奏',sub_category='钢琴奏鸣曲',notes='现存扫描摘录，首印刷页17，题Grosse Sonate Op.16；保留原文件范围。')
    add(59,'六首勃兰登堡协奏曲（钢琴四手联弹改编）',category='室内乐',sub_category='钢琴四手联弹',voice_types='钢琴四手联弹',voice_count=2,work='BWV 1046—1051',notes='改编谱，各曲按Primo与Secondo分列；不是管弦乐总谱，也不是双钢琴原作。')
    basic={60:'六首英国组曲 BWV 806—811',61:'六首法国组曲 BWV 812—817',62:'六首帕蒂塔 BWV 825—830',63:'七首托卡塔 BWV 910—916',65:'哥德堡变奏曲 BWV 988',66:'g小调加伏特舞曲（Gavotte）',67:'五首前奏曲 BWV 939—943',68:'六首前奏曲 BWV 933—938',69:'半音阶幻想曲早期版本 BWV 903a',70:'半音阶幻想曲与赋格 BWV 903',71:'降B大调幻想曲与小赋格 BWV 907（旧归巴赫）',72:'D大调幻想曲与小赋格 BWV 908（旧归巴赫）',73:'a小调幻想曲与赋格 BWV 904',74:'a小调幻想曲与赋格 BWV 944',75:'c小调幻想曲与赋格 BWV 906',76:'d小调幻想曲与赋格 BWV 905（旧归巴赫）',77:'c小调幻想曲 BWV Anh.86（未完成，旧归巴赫）',78:'c小调幻想曲 BWV 919（旧归巴赫）',79:'g小调幻想曲 BWV 917',80:'g小调幻想曲 BWV 920（旧归巴赫）',81:'c小调回旋曲主题幻想曲 BWV 918',82:'c小调小赋格 BWV 961',83:'A大调赋格 BWV 896',84:'a小调赋格 BWV 897（旧归巴赫）',85:'a小调赋格 BWV 947',86:'A大调赋格 BWV 949',87:'A大调赋格 BWV 950（阿尔比诺尼主题）',88:'a小调赋格 BWV 958',89:'a小调赋格 BWV 959',90:'b小调赋格 BWV 951（阿尔比诺尼主题）',91:'降B大调赋格 BWV 954（赖因肯原作改编）',92:'降B大调赋格 BWV 955（埃尔泽利乌斯原作改编）',93:'C大调赋格 BWV 946',94:'C大调赋格 BWV 952',95:'C大调赋格 BWV 953',96:'d小调赋格 BWV 948',97:'e小调赋格 BWV 956（旧归巴赫）',98:'G大调赋格 BWV 957',99:'a小调前奏曲（幻想曲）BWV 922',100:'c小调前奏曲（幻想曲）BWV 921',101:'d小调前奏曲与小赋格 BWV 899',102:'e小调前奏曲与小赋格 BWV 900',103:'F大调前奏曲与小赋格 BWV 901',104:'G大调前奏曲与小赋格 BWV 902',105:'a小调前奏曲与赋格 BWV 894',106:'a小调前奏曲与赋格 BWV 895',107:'b小调前奏曲 BWV 923（旧归巴赫）',108:'f小调前奏曲（旧版巴赫键盘曲集摘录）',109:'G大调前奏曲另一版本 BWV 902a',110:'降E大调前奏曲、赋格与快板 BWV 998',111:'键盘奏鸣曲 BWV 963—966',115:'十五首二部创意曲 BWV 772—786（清晰版）',116:'G大调柔板 BWV 968（小提琴奏鸣曲改编）',117:'意大利风格咏叹调变奏曲 BWV 989',118:'E大调随想曲 BWV 993',119:'送别最亲爱的兄长随想曲 BWV 992',120:'为威廉·弗里德曼编写的键盘小册（选编）',121:'c小调协奏曲与赋格 BWV 909（旧归巴赫）',123:'意大利协奏曲 BWV 971',131:'F大调序曲 BWV 820',132:'法国风格序曲 BWV 831',133:'A大调组曲 BWV 832（旧归巴赫）',134:'c小调组曲 BWV 997',135:'E大调组曲 BWV 1006a',136:'a小调组曲 BWV 818',137:'降B大调组曲 BWV 821（旧归巴赫）',138:'降E大调组曲 BWV 819',139:'f小调组曲 BWV 823（未完成）',141:'十五首三部创意曲 BWV 787—801',142:'十五首二部创意曲 BWV 772—786',144:'平均律键盘曲集第一册 BWV 846—869',145:'平均律键盘曲集第二册 BWV 870—893'}
    for n,title in basic.items():
        note='按谱面曲名及编号著录；同曲不同排印或指法版本分别保留。'
        if '旧归巴赫' in title:note+='本谱出自旧版巴赫作品目录，归属存疑；暂按旧归属检索并在题名明示，不作最终作者认定。'
        if n in (66,108):note+='谱面未题作品编号，不据文件夹名称猜补BWV号。'
        if n in (77,139):note+='源谱标示作品未完成，保留现有残篇，不宣称完整作品。'
        if n in (110,134,135):note+='谱面允许鲁特琴或键盘演奏，按键盘谱收录。'
        add(n,title,notes=note)
    add(64,'四声部圣咏集（Four-Part Chorales）',category='合唱作品',sub_category='四声部圣咏集',voice_types='四声部合谱（两行谱表，无完整歌词）',voice_count=4,language='德语',notes='圣咏和声编配集合，以两行合谱排印；本文件无完整歌唱文本，不据文件夹名误标为钢琴原创曲集。')
    add(112,'赋格的艺术 BWV 1080（第一部分）',category='室内乐',sub_category='复调总谱',voice_types='四声部总谱（未指定乐器）',voice_count='',notes='第一部分，起于Contrapunctus I；与第二部分分开收录，非整部单册。')
    add(113,'赋格的艺术 BWV 1080（第二部分）',category='室内乐',sub_category='复调总谱',voice_types='复调总谱与键盘排印（见各曲）',voice_count='',notes='第二部分，起于Contrapunctus XI；与第一部分分开收录。')
    add(114,'音乐的奉献 BWV 1079',category='室内乐',sub_category='室内乐与复调作品集',voice_types='键盘、长笛、小提琴与通奏低音（见各曲）',voice_count='',notes='包括利切卡尔、卡农与三重奏鸣曲，不能整册视为钢琴独奏。')
    for n,key,suffix in [(124,'c小调',''),(125,'F大调',''),(126,'G大调',''),(127,'g小调','A版'),(128,'g小调','B版')]:add(n,f'{key}小步舞曲（未署名{suffix}）',composer='佚名',notes='来自用户的巴赫键盘资料目录，但本页未题作曲者与作品号；未凭文件夹认定为巴赫或与同调其他小步舞曲合并。作者及编号待进一步考订。')
    add(129,'安娜·玛格达莱娜键盘笔记本选曲',composer='多位作曲家',notes='23页无文字歌词的键盘选编，以F大调小步舞曲开篇；不等同于1722、1725年两册完整手稿。含其他作曲者作品，不能全部署为J.S. Bach。另一NoRestriction文件的逐页内容流和图像解码后完全相同，作为重复文件跳过；未以该文件名推断授权。')
    add(140,'初级键盘曲集（旧版巴赫名下教学选编）',composer='多位作曲家',notes='含指法与教学提示，开篇为旧归巴赫、今归Christian Petzold的G大调小步舞曲。作为混合作曲者选集收录，旧版各曲题署不视为最终作者认定。')
    add(143,'G大调小步舞曲 BWV Anh.114（佩措尔德）',composer='Christian Petzold/克里斯蒂安·佩措尔德',notes='出自安娜·玛格达莱娜笔记本的著名G大调小步舞曲，旧归巴赫，现署Christian Petzold；保留本指法版本。')
    add(146,'意象集第一册（Images, Book I）',composer='Claude Debussy/德彪西',voice_types='钢琴独奏',sub_category='钢琴曲集',notes='三曲为水中倒影、拉莫赞歌、运动；标题语言不等于演唱语言。')
    add(147,'e小调托卡塔 Op.24',composer='Aram Khachaturian/哈恰图良',voice_types='钢琴独奏',sub_category='钢琴独奏',tonality='e小调',notes='谱面题Toccata in E Minor for piano，Opus24（1932），Andrew Owen修订。')
    add(148,'第三钢琴协奏曲 Op.30：第三乐章（双钢琴缩编）',composer='Sergei Rachmaninoff/拉赫玛尼诺夫',category='室内乐',sub_category='双钢琴协奏曲缩编',voice_types='双钢琴',voice_count=2,notes='仅第三乐章，41页；含独奏与第二钢琴的乐队缩编，不是完整三乐章协奏曲总谱。')
    scriabin={149:'诗曲 Op.41',150:'两首诗曲 Op.44',151:'纪念册一页 Op.58',152:'两首夜曲 Op.5',153:'两首诗曲 Op.63',154:'两首诗曲 Op.71',155:'两首舞曲 Op.73',156:'撒旦诗篇 Op.36',157:'Tempo di ballo（舞曲速度）',158:'降D大调圆舞曲（1886）',159:'升g小调圆舞曲（1886）'}
    for n,title in scriabin.items():add(n,title,composer=SCRIABIN,voice_types='钢琴独奏',sub_category='钢琴独奏',notes='按现有扫描或排印版收录；谱上法语、俄语等标题与表情术语不作为演唱语言。')
    for row in rows:
        n=row['n']
        if not 160<=n<=195:continue
        filename=Path(row['relative_path']).stem;nums=list(map(int,re.findall(r'\d+',filename)));start,end=nums
        supplemental='Supp' in filename
        number=f'L.S{start}—L.S{end}' if supplemental else f'L.{start}—L.{end}'
        add(n,f'键盘奏鸣曲{ "补集" if supplemental else "集" } {number}',composer=SCARLATTI,sub_category='键盘奏鸣曲集',work='Domenico Scarlatti：Longo编号键盘奏鸣曲',notes='分册内编号采用Longo体系，不能当作Kirkpatrick（K.）号。保留所给分册范围，未凭文件名“全集”宣称收齐现代目录。编订者/数字重排者未在本扫描中确证，不把Alessandro Longo当作作曲家。',edition='Longo编号顺序的分册键盘谱；所给电子排印版本，出版项未核')
    add(196,'儿童曲集 Op.39（Album for the Young）',composer='Pyotr Ilyich Tchaikovsky/柴科夫斯基',voice_types='钢琴独奏',sub_category='钢琴曲集',notes='原文件名“施默尔版_33”未提供作品名；以谱面Album for the Young，Op.39（1878）及曲目核对为柴科夫斯基作品。',edition='Schirmer版，Adolf Ruthardt编辑与指法；现存33页PDF')
    add(197,'Clair de lune（月光）',composer='Claude Debussy/德彪西',voice_types='钢琴独奏',sub_category='钢琴独奏',work='Suite bergamasque（贝加莫组曲）',notes='谱面注明据Fromont，Paris，1905版；此文件仅月光单曲。')
    chopin='Frédéric Chopin/肖邦'
    add(198,'降b小调第二谐谑曲 Op.31',composer=chopin,voice_types='钢琴独奏',sub_category='钢琴独奏',notes='Schirmer/Mikuli版本扫描，20页，谱面作品号Op.31。')
    add(199,'A大调波兰舞曲 Op.40 No.1（军队）',composer=chopin,voice_types='钢琴独奏',sub_category='钢琴独奏',tonality='A大调',notes='按谱面题名及音乐核对为“军队”波兰舞曲。')
    add(200,'降G大调练习曲 Op.10 No.5（黑键）',composer=chopin,voice_types='钢琴独奏',sub_category='钢琴练习曲',tonality='降G大调',notes='谱面作品号Op.10 No.5，保留现有四页扫描。')
    for n,title in {201:'钢琴变奏曲集（17组，含附录）',202:'十八首钢琴奏鸣曲集',206:'钢琴奏鸣曲集第一卷（原始版）',207:'钢琴奏鸣曲集第二卷（原始版）'}.items():add(n,title,composer=MOZART,voice_types='钢琴独奏',sub_category='钢琴曲集',notes='按所给整册收录，不把编者说明、曲名或主题来源的外语当作演唱语言。原书或书签编号若有差异，以各曲谱面为准。')
    add(203,'钢琴四手联弹曲集',composer=MOZART,category='室内乐',sub_category='钢琴四手联弹曲集',voice_types='钢琴四手联弹',voice_count=2,notes='中文/德/英/法说明的原始版谱集，目录含KV381、358、497、521、501、357、19d、594、608；说明语言不作为器乐演唱语言。')
    add(204,'A大调小提琴奏鸣曲 K.305（293d）：钢琴分谱',composer=MOZART,category='器乐分谱',sub_category='小提琴奏鸣曲钢琴分谱',voice_types='钢琴（小提琴奏鸣曲的钢琴分谱）',notes='13页钢琴分谱，旋律提示不等同完整独奏小提琴分谱；不能当作钢琴独奏奏鸣曲。')
    add(205,'D大调双钢琴奏鸣曲 K.448 与c小调赋格 K.426',composer=MOZART,category='室内乐',sub_category='双钢琴',voice_types='双钢琴',voice_count=2,notes='谱面标题Sonata in D and Fugue，Köchel Nos.448 and426；Edwin Hughes编辑，实际含奏鸣曲及赋格，不仅K.448。')
    add(208,'G大调第五钢琴奏鸣曲 K.283',composer=MOZART,voice_types='钢琴独奏',sub_category='钢琴奏鸣曲',tonality='G大调',notes='14页单首摘录，谱面Köchel No.283；原文件名“钢琴奏鸣曲全集”不反映实际范围。')
    beethoven='Ludwig van Beethoven/贝多芬'
    add(209,'C大调第三钢琴奏鸣曲 Op.2 No.3',composer=beethoven,voice_types='钢琴独奏',sub_category='钢琴奏鸣曲',tonality='C大调',notes='谱面作品号Op.2 No.3，献给Joseph Haydn；26页现有扫描。')
    add(210,'钢琴奏鸣曲集（合订扫描，含异常页）',composer=beethoven,voice_types='钢琴独奏',sub_category='钢琴奏鸣曲集',notes='613页合订扫描，起于Op.2 No.1；原PDF第4页整页为黑色，存在缺失内容风险，未宣称完整全集。按原有顺序收录，不擅自补页。')
    for n in (206,207):
        entries[n]['edition']='Henle原始版，Ernst Herttrich编订、Hans-Martin Theopold指法，上海音乐出版社中文版扫描'
    entries[207]['notes']+='本PDF第7页明确标注“原书缺页”，保留并提示此扫描缺页情况。'
    entries[202]['title']='钢琴奏鸣曲集（319页扫描，含异常页）'
    entries[202]['notes']+='原文件名为“十八首钢琴奏鸣曲全集”，但本PDF第26页整页为黑色，未宣称扫描完整。'

    literature=[]
    for n in (51,54):
        row=next(r for r in rows if r['n']==n)
        title='巴赫手稿：按年代排列的影印（BGA第44卷）' if n==51 else '巴赫旧全集终卷：出版报告与主题目录（BGA第46卷）'
        authors=[dict(id='hermann-kretzschmar',name='Hermann Kretzschmar',role='编者' if n==51 else '编著')]
        if n==51:authors.insert(0,dict(id='johann-sebastian-bach',name=BACH,role='手稿作者'))
        literature.append(dict(n=n,title=title,original_title="Joh. Seb. Bach’s Handschrift in zeitlich geordneten Nachbildungen" if n==51 else 'Joh. Seb. Bach’s Werke: Schlussband. Bericht und Verzeichnisse',work_id='bga-44-facsimiles' if n==51 else 'bga-46-catalogue',authors=authors,translators=[],is_translation=False,publisher='Breitkopf & Härtel, Leipzig',year=1895 if n==51 else 1899,edition=f'Bach-Gesellschaft Ausgabe，第{44 if n==51 else 46}卷；原版扫描',document_type='primary-source' if n==51 else 'book',subjects=['musicology','composer-studies','reference'],tags=['巴赫','BGA','手稿影印','史料','年代研究'] if n==51 else ['巴赫','BGA','主题目录','版本研究','参考书目'],purpose='手稿笔迹、年代与版本研究' if n==51 else '作品与全集卷次检索、版本研究',languages=['德语'],text_status='扫描版（无可检索正文文本）',related_composers=[dict(id='johann-sebastian-bach',name=BACH,has_scores=True)],summary='按年代编排的巴赫手稿影印与编者说明，属于原始文献资料，不作为钢琴演奏谱集。' if n==51 else '旧巴赫全集出版报告、声乐主题目录、器乐索引及总目录，属于研究参考文献。',notes=f'现存PDF共{row["page_count"]}页，保留卷首与附录；德语为文献正文语言。'+('文件约501MB，保持原始PDF字节，采用对象存储提供下载。' if n==51 else ''),contents=[dict(title=v['title'],pdf_page=v['pdf_page']) for v in row['outlines'] if v['depth']==0 and not re.search(r'^(BGA Band|Johann Sebastian Bach|Verzeichnis der Mitglieder)',v['title'])][:20],bibliography_sources=[dict(title='Bach-Gesellschaft Ausgabe：卷次与编者',url=BGA_SOURCE)]))
    assert set(entries)=={r['n'] for r in rows}-{51,54,130}, sorted({r['n'] for r in rows}-{51,54,130}-set(entries))
    result=dict(entries=[entries[n] for n in sorted(entries)],literature=literature,bibliography_sources=[dict(title='Bach-Gesellschaft Ausgabe',url=BGA_SOURCE),dict(title='Domenico Scarlatti: Longo edition',url=SCARLATTI_SOURCE),dict(title='Lukaspassion的佚名归属（Carus出版社）',url='https://www.carus-verlag.com/en/music-scores-and-recordings/anonymus-johann-sebastian-bach-formerly-ascribed-lukaspassion-1029500.html')])
    save(OUT/'metadata.json',result)
    print(json.dumps(dict(scores=len(entries),literature=len(literature),pages=sum(r['page_count'] for r in rows)),ensure_ascii=False))

if __name__=='__main__':main()
