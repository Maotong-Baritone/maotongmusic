"""Freeze reviewed work identities, actual file scopes and bilingual titles."""
from pathlib import Path
from prepare_modern_choral_folder_20261104 import ROOT, OUT, read, save

PREFIX='modern-choral-wang-guya-20261104'
CHOR,REL,BOOK='合唱作品','宗教声乐作品','乐谱书/曲集'
EW='Eric Whitacre/埃里克·惠塔克'
KJ='Karl Jenkins/卡尔·詹金斯'
BB='Benjamin Britten/布里顿'
HG='Henryk Mikołaj Górecki/亨里克·米科瓦伊·戈雷茨基'
VAR='Various/多位作曲家'
SATB='混声合唱（SATB）、钢琴'

# n, original title, Chinese title, catalogue, edition, composer, category, voices, original language, notes
ROWS=[
 (1,'2024 삼성 모빌리티 찾아가는 음악회 II','2024三星Mobility巡演音乐会合唱乐谱第二册','','龙仁市立合唱团演出曲集',VAR,BOOK,SATB,'多语种',
  '222页，含韩国艺术歌曲、森林音乐会、音乐剧三个板块共22项。音乐正文印刷页1—218。原作包含韩语及英语作品；韩语译配另记为版本信息，不由韩文封面判全册语言。本批另有部分曲目的独立谱和另一音乐剧节目曲集，范围不同分别保留。'),
 (2,'A Ceremony of Carols','圣诞颂歌仪式','Op. 28','Mathias Charton 2013排版，女声三部与竖琴',BB,REL,
  '女声三部合唱（SMA）、竖琴（键盘式记谱）','多语种',
  '封面Chœur SMA、Harpe；谱内伴奏行虽标Piano，按封面为竖琴作品谱。含Procession至Recession及竖琴Interlude；英语／中古英语与拉丁语原词，法文编辑说明不计语言。文件名Cermony/Carol拼写按谱面更正，不改原PDF。'),
 (3,'A Little Jazz Mass','小爵士弥撒','','Oxford混声合唱与钢琴版','Bob Chilcott/鲍勃·奇尔科特',REL,SATB,'拉丁语',
  '35页音乐谱，Kyrie起、Agnus Dei止，含完整五部；钢琴可按谱注加入贝司与鼓，不把本件著录为管弦乐总谱。'),
 (4,'Rejoice in the Lamb','羔羊颂','Op. 30','Boosey & Hawkes声乐与管风琴谱，含批注',BB,REL,
  '童声高音、女低音、男高音、男低音独唱、混声合唱、管风琴','英语',
  'Festival Cantata，Christopher Smart原词。44页含说明及音乐页1—40，保留彩色指挥标记和手写批注。文件名Briten/Reioic按谱面更正。'),
 (5,'The Seal Lullaby','海豹摇篮曲','','女声SSA与钢琴版',EW,CHOR,'女声合唱（SSA）、钢琴','英语',
  'Rudyard Kipling词，8页音乐及1页About the Work。与本批8页SATB版声部不同，分别收录。中文题名沿用用户提供的源文件名，仍按暂译记录。'),
 (6,'Five Hebrew Love Songs','希伯来情歌五首','','Walton混声合唱、小提琴与钢琴版',EW,CHOR,
  '混声合唱（SATB）、小提琴、钢琴','希伯来语',
  'Hila Plitmann原作希伯来语诗，完整五首Temuná、Kalá Kallá、Laróv、Éyze Shéleg!、Rakút。英语译文与前言不计作品语言。文件名“希伯来民歌”按作品身份改为情歌，不当作传统民歌。'),
 (7,'Leonardo Dreams of His Flying Machine','莱昂纳多梦见他的飞行器','','混声无伴奏合唱谱，含批注',EW,CHOR,
  '混声合唱（含分部）、打击乐','多语种',
  'Charles Anthony Silvestri词，英语与意大利语均是原作演唱文本。26页对应印刷页3—28，完整音乐；钢琴为排练提示，不列为演出钢琴伴奏。保留打孔边、彩色及手写批注。'),
 (8,'little man in a hurry','匆忙的小人','','混声合唱与钢琴，附《奇切斯特诗篇》两页片段',EW+'；Leonard Bernstein/伦纳德·伯恩斯坦',CHOR,SATB,'多语种',
  '前24页为The City and the Sea第5首完整音乐，E.E.Cummings英语原诗；末两页另为Chichester Psalms第二乐章的印刷页19—20、希伯来语Psalm23片段，不是Five Hebrew Love Songs，也不是完整《奇切斯特诗篇》。原文件不拆分，附页范围明确保留。'),
 (9,'The Seal Lullaby','海豹摇篮曲','','混声SATB与钢琴版，含手写标记',EW,CHOR,SATB,'英语',
  'Rudyard Kipling词，8页完整混声合唱音乐；与本批9页女声SSA版分开，不因同题合并。'),
 (10,'Frauenliebe und -leben','女人的爱情与生活','Op. 42','Nam-gyu Jung混声合唱改编，全八首','Robert Schumann/舒曼',CHOR,SATB,'德语',
  'Adelbert von Chamisso德语原诗，Nam-gyu Jung合唱改编。45页含八首及最后钢琴尾奏，非原独唱版；各曲PDF起页1、6、14、21、26、32、38、42。中文沿用用户源文件名，状态按暂译记录。'),
 (11,'Gloria','荣耀颂','','Boosey & Hawkes完整钢琴声乐谱',KJ,REL,'独唱、混声合唱（SATB）、钢琴缩编','多语种',
  '五乐章，84页；原作演唱包含拉丁语、希伯来语及英语，Psalm150另有拉丁文可选文本。间插宗教经典朗读与对照译文不自动算作合唱演唱语言。当前文件为钢琴声乐缩编，非管弦乐总谱。'),
 (12,'Joy to the World','普世欢腾','','九首圣诞颂歌合唱组曲，钢琴声乐谱',KJ,REL,
  '混声合唱、可选第二合唱、钢琴缩编','多语种',
  '九首传统颂歌由Jenkins编配，88页；英语与拉丁语演唱文本，依据实际曲目判断语言，不把德国、法国、西班牙来源的所有传统原文一概写进本版语言。含In dulci jubilo、Silent Night、Son of Maria、The First Nowell等，非单曲Joy to the World。'),
 (13,'Requiem','安魂曲','','Boosey & Hawkes完整钢琴声乐谱',KJ,REL,
  '混声合唱（SATB）、可选独唱、钢琴缩编','多语种',
  '116页，13个乐章。拉丁文安魂弥撒与五首日语俳句均为原作演唱文本；两语有同时叠置段落，故标多语种。钢琴声乐谱，非乐队总谱。'),
 (14,'Stabat Mater','圣母悼歌','','Boosey & Hawkes完整钢琴声乐谱',KJ,REL,
  '女低音独唱、混声合唱（SATB）、钢琴缩编','多语种',
  '132页，12个乐章。原作实际使用拉丁语、英语、阿拉伯语、阿拉米语、希伯来语、希腊语，依谱内作曲家说明及原词核对；英文译文另行区分。当前为钢琴声乐谱。'),
 (15,'Stella natalis','诞生之星','','Boosey & Hawkes完整钢琴声乐谱',KJ,REL,
  '女高音独唱、混声合唱、可选SSA合唱、钢琴缩编','多语种',
  '164页、十二乐章圣诞作品，英语、拉丁语及祖鲁语等原作文本；拉丁标题不代表全曲拉丁语。与本批Joy to the World为不同作品。钢琴标注排练缩编，不是管弦乐总谱。'),
 (16,'Te Deum','感恩赞','','Boosey & Hawkes完整钢琴声乐谱',KJ,REL,
  '混声合唱（SATB）、钢琴缩编','拉丁语',
  '60页，传统拉丁文Te Deum原词，音乐印刷页1—50；英语说明不计入演唱语言，当前为声乐缩编。'),
 (17,'The Armed Man: A Mass for Peace','武装的人：和平弥撒','','Boosey & Hawkes完整钢琴声乐谱',KJ,REL,
  '独唱、混声合唱（SATB）、钢琴缩编','多语种',
  '132页、十三部分，法语L’homme armé、英语诗文、希腊语Kyrie、拉丁经文与阿拉伯语Adhaan等构成原作文本。Angry Flames虽据日本诗人作品，当前配乐采用英语译诗，不因此增加日语标签。钢琴声乐谱，含Adhaan文本页。'),
 (18,'The Peacemakers','缔造和平者','','Boosey & Hawkes完整钢琴声乐谱',KJ,CHOR,
  '女高音独唱、混声合唱、可选SSA合唱、钢琴缩编','多语种',
  '144页、两部及间奏共17段。英语与拉丁语为主要原词，Fanfara等还把各语言“和平”词汇写进实际演唱，谱前对照说明已核。含可选无词合唱与弦乐Solitude，不把这段器乐内容拆出另收。'),
 (19,'Dirait-on','人们会说','','混声SATB与钢琴版','Morten Lauridsen/莫滕·劳里森',CHOR,SATB,'法语',
  'Les Chansons des Roses第5首，11页。Rainer Maria Rilke直接以法语创作本诗；英语译文及说明不改变法语演唱语言。封面列全套五首，但当前文件实际只有Dirait-on。'),
 (20,'Magnificat','尊主颂','','Oxford完整钢琴声乐谱','John Rutter/约翰·鲁特',REL,
  '女高音或女中音独唱、混声合唱、钢琴缩编','多语种',
  '88页，Rutter本人作曲，文件名arr.不代表他只是改编者。七个乐章含拉丁经文及英语原作诗歌Of a Rose, a lovely Rose；经文谱下英语译配不另增加语言。伴奏为piano reduction，非乐队总谱。'),
 (21,'Missa Festiva','节庆弥撒','','Aumbram 2004混声合唱与钢琴版','John Leavitt/约翰·莱维特',REL,SATB,'拉丁语',
  '43页，含Kyrie、Gloria、Credo、Sanctus、Agnus Dei。葡萄牙语说明和译文不计演唱语言；不把作品名Festival Mass误判为英语歌词。'),
 (22,'The Ground','大地','','Walton SATB分部与钢琴版','Ola Gjeilo',REL,'混声合唱（SATB分部）、钢琴；可选弦乐四重奏','拉丁语',
  '12页，WW1460；独立演出版由Sunrise Mass末乐章材料发展，实际含Pleni sunt caeli、Benedictus、Agnus Dei等拉丁词。当前谱为合唱与钢琴，不因说明提到弦乐四重奏而声称内含整套弦乐分谱。'),
 (23,'Sing a Joyful Alleluia!','欢唱哈利路亚','','合唱与伴奏缩编谱','Michael Cox',REL,SATB,'英语',
  'Wesley Forbis词，17页为印刷页163—179的完整单曲；伴奏行标Orch.但实际为双谱表键盘缩编，不记作完整管弦乐总谱。'),
 (24,'Mass','弥撒','','合唱与钢琴声乐谱','Steve Dobrogosz',REL,SATB,'拉丁语',
  '30页，谱面Mass—Choir/Piano Score，1992；含器乐Introitus及Kyrie、Gloria、Credo、Sanctus、Agnus Dei，不把Introitus拆成独立器乐条目。'),
 (25,'The Fire Dance of Luna; Remember Me','露娜的火舞；请记念我','','混声合唱合订谱，两首', 'Darius Lim；Deborah Govenor',CHOR,SATB,'英语',
  'PDF第1—17页为Darius Lim的The Fire Dance of Luna，第18—24页为Deborah Govenor词曲Remember Me（Beckenhorst BP1340，印刷页2—8）。页眉JIANG HANYUE为使用者标记，不当作作曲家；不是一首作品24页，也不将Remember Me误署Bob Chilcott。'),
 (26,'Totus Tuus','全然属于你','Op. 60','Boosey & Hawkes无伴奏合唱谱',HG,REL,
  '混声合唱（SSAATTBB），无伴奏','拉丁语',
  '15页含说明及13页音乐，Maria Bogusławska拉丁词。谱注钢琴仅供排练，演出为无伴奏；封面横向保留原方向。'),
 (27,'Winter','冬天','','Alfred SATB与钢琴版','Greg Gilpin',CHOR,SATB,'英语',
  'H.P.Nichols诗、Greg Gilpin本人作曲，2023，14页（印刷页2—15），文件名arr.按实际署名纠正；不是其他作曲家同名Winter的改编。'),
 (28,'A Jazz Trio','爵士三曲','','Alfred SAB与钢琴版','Jay Althouse',CHOR,'混声三部合唱（SAB）、钢琴','英语',
  '15页包含Swingin’ the Night Away、Nightingale、I-95三首；trio指三首作品组合，本谱实际为SAB合唱，不是三件器乐组合。'),
 (29,'Amen','阿门','Op. 35','八声部无伴奏合唱谱',HG,REL,'混声合唱（SSAATTBB），无伴奏','拉丁语',
  '1975作品，10页；原词只有Amen。钢琴标for rehearsal only，不列演出钢琴伴奏。'),
 (30,'Her Sacred Spirit Soars','她神圣的灵魂翱翔','','双合唱无伴奏谱，含批注',EW,CHOR,
  '两组混声合唱（各含分部），无伴奏','英语',
  'Charles Anthony Silvestri词，26页为印刷页3—28完整音乐。题名含Sacred并不使歌词变为拉丁语或构成弥撒；本件为双合唱作品，保留手写批注。'),
 (31,'I Got Rhythm','我有节奏','','Mark Hayes混声SATB改编版','George Gershwin/乔治·格什温',CHOR,SATB,'英语',
  'Ira Gershwin词，Alfred 25176，13页完整音乐；Mark Hayes合唱编配。亦见本批音乐剧节目曲集，独立源文件便于检索，保留原有批注与版式区别。'),
 (32,'I’m Beginning to See the Light','我开始看见光明','','Michelle Weir混声SATB改编版','Don George；Johnny Hodges；Duke Ellington；Harry James',CHOR,SATB,'英语',
  '18页，谱面Words and Music共同署名四位作者，Michelle Weir编配，Samba风格，Alfred 38154；不按熟悉演唱者姓名替代作者。'),
 (33,'Jazz Alleluia','爵士哈利路亚','','Alfred混声SATB与伴奏版','Craig Curry',REL,SATB,'拉丁语',
  '8页，Craig Curry词曲，Alfred 42506；实际反复演唱Alleluia，英语演出说明不计演唱语言。'),
 (34,'Sweet Georgia Brown','可爱的乔治娅·布朗','','Greg Jasperse混声SATB改编版','Ben Bernie；Maceo Pinkard；Kenneth Casey',CHOR,SATB,'英语',
  '15页，三位作者共同署Words and Music，Greg Jasperse编配，Alfred 41714。原题为人名Georgia Brown，不误解为只有美国佐治亚州。'),
 (35,'Water Night','水之夜','','混声无伴奏合唱谱',EW,CHOR,'混声合唱（含分部），无伴奏','英语',
  'Octavio Paz西班牙语诗由Muriel Rukeyser译成英语，Whitacre作曲时采用英语文本，故作品演唱语言为英语；当前谱面也为英语。7页，钢琴仅供排练。'),
 (36,'You Make Me Feel So Young','你让我如此年轻','','Jay Althouse混声SATB改编版','Josef Myrow',CHOR,SATB,'英语',
  'Mack Gordon词，Josef Myrow曲，Jay Althouse编配，Alfred 38095；12页含封面，完整合唱与钢琴谱。'),
 (37,'Five Choral Scores for Conducting Study','指挥学习合唱选曲五首','','五首合订，含批注',VAR,BOOK,
  '混声合唱、独唱、钢琴或管风琴','英语',
  '47页实收五首：Praise the Lord（Handel/Hopson）、Sing unto God（Handel/Coste）、Go Down Moses（Mark Hayes）、There Will Be a New Day!（Greg Gilpin）、Long Time Ago（Copland改编、Irving Fine合唱移编）。不是五首均为近现代原创；英语演唱，保留指挥批注。此集合题由用户文件名概括，英文为整理用题名。'),
 (38,'행복나무플러스 2025 삶과 나눔 콘서트','幸福树Plus：2025生活与分享音乐会','','演出合唱乐谱及节目资料',VAR,BOOK,
  '独唱、混声合唱、童声合唱、钢琴缩编及含声乐乐队总谱','多语种',
  '50页，封面日期2025-11-20，含Laudate Dominum（Mozart K.339）、Dies Irae与Lacrymosa、童谣联唱、韩语歌曲及附页。多部作品原词实际含拉丁语、韩语等，不能因韩文说明把整册统一为韩语。保留混合合唱总谱、缩编和节目资料，不拆分器乐分部。'),
 (39,'The Water Dance of Lluvia','雨水之舞','','混声合唱与钢琴谱，含水印','Darius Lim',CHOR,
  '混声合唱（含分部）、钢琴','无词',
  '8页，Darius Lim原作，主要为Lluvia、lu/vi/a、ba等拟声与非叙事音节；标题中的西班牙语词不据以认定全曲西班牙语。中文沿用用户源文件名并标暂译。保留扫描与水印。'),
 (40,'가고파','想回去','','조혜영混声合唱编配版','김동진 (Kim Dong-jin)',CHOR,SATB,'韩语',
  '이은상词、김동진曲、조혜영编配，8页。按谱面实际作者著录；韩语原词。'),
 (41,'꽃구름 속에','在花云之中','','混声合唱、长笛与钢琴版','조성은 (Sungeun Jo)',CHOR,
  '混声合唱、长笛、钢琴','韩语',
  '박두진词、조성은曲，11页，2011版；谱内长笛为实际伴奏谱表，不省略为单纯合唱钢琴谱。'),
 (42,'나 하나 꽃 피어','我这一朵花盛开','','混声合唱与钢琴版','윤학준 (Yoon Hak-jun)',CHOR,SATB,'韩语',
  '조동화诗、윤학준曲，7页；前段钢琴引子后女声、男声陆续进入，不误当钢琴独奏或女声单一编制。'),
 (43,'내 맘의 강물','我心中的河流','','混声合唱与钢琴版','이수인 (Lee Soo-in)',CHOR,SATB,'韩语',
  '谱面署이수인作词作曲，5页，保留现存合唱编配版式；不按英文同名作品套用作者。'),
 (44,'雪の華 (눈의 꽃)','雪之华','','韩语译配混声合唱与钢琴版','Ryoki Matsumoto/松本良喜',CHOR,SATB,'日语',
  '原作《雪の華》Satomi词、松本良喜曲；当前为《눈의 꽃》韩语译配合唱谱，7页。按原作品日语演唱语言著录，韩语译配写入版本说明；不因译配而标成多语种。韩语标题保留检索别名。'),
 (45,'못 잊어','难以忘怀','','女高音独唱、SSA与钢琴版','양재훈 (Yang Jae-hoon)',CHOR,
  '女高音独唱、女声合唱（SSA）、钢琴','韩语',
  '김소월诗、양재훈曲，为Pyeongtaek-si Women’s Choir写作的女声版本，11页。不同于其他作曲家的同名歌曲，不套用同题作者。'),
 (46,'바람은 남풍','风从南方来','','混声合唱与钢琴版','조혜영 (Hyo-young Cho)',CHOR,SATB,'韩语',
  '김동환词、조혜영曲，印刷页49—55，共7页。起头有无伴奏段，后有实际钢琴伴奏，不把整首写成无伴奏。'),
 (47,'삶이 그대를 속일지라도','假如生活欺骗了你','','Euree Min合唱编配，含打击乐','김효근 (Kim Hyo-geun)',CHOR,
  '独唱、混声合唱、钢琴、打击乐','韩语',
  '김효근作曲并采用韩语文本，Choir arr. by Euree Min；11页（印刷页35—45），实含打击乐。源文件亦见本批2024三星第二册，独立谱保留便于检索；与13页降B调合唱编配不同。标题与普希金诗意相关，但当前配乐原词为韩语，不直接标俄语。'),
 (48,'삶이 그대를 속일지라도','假如生活欺骗了你','','降B调合唱与钢琴版','김효근 (Kim Hyo-geun)',CHOR,
  '独唱、混声合唱、钢琴','韩语',
  '13页，题名明确(Bb)，谱面김효근作曲、译词，普希金原诗；此配乐采用的原演唱文本为韩语。与本批Euree Min含打击乐的11页版在调性、编制和编配上有别。'),
 (49,'세노야','塞诺呀','','조혜영混声无伴奏编配版','김광희 (Kim Kwang-hee)',CHOR,
  '女低音独唱、混声合唱（SATB），无伴奏','韩语',
  '고은词、김광희曲、조혜영编配；10页为印刷页94—103。钢琴标for rehearsal only，不作演出伴奏；中文为原题音译暂译。'),
 (50,'오래된 가을','久远的秋天','','独唱、合唱与钢琴版','박나리 (Park Na-ri)',CHOR,
  '女声独唱、混声合唱、钢琴','韩语',
  '천양희诗、박나리曲，5页；开头女性独唱，随后女声及男声进入，不按首行判定为独唱全曲。'),
 (51,'해설과 함께하는 원더풀 뮤지컬','带解说的精彩音乐剧合唱选集','','龙仁市立合唱团2024演出曲集',VAR,BOOK,SATB,'英语',
  '133页、节目曲集，音乐印刷页1—129；含I Got Rhythm、Tonight and America、Over the Rainbow、The Sound of Music联唱、The Phantom of the Opera、Memory、On My Own、Sun and Moon、Jekyll and Hyde联唱及Dancing Queen。所选曲目为英语原作或具体英语舞台版本，部分为韩语译配；On My Own按Les Misérables的1985英语版具体歌曲判断，不按整部作品法语起源自动标多语种。韩语译配与韩文封面不改写原作语言。与2024三星第二册收录范围不同，分别保留。'),
]

def item(title,pdf_page):return dict(title=title,pdf_page=pdf_page)
CONTENTS={
 1:[item(t,p+4) for t,p in [('마중',1),('연',5),('시간에 기대어',11),('첫사랑',16),('보고싶다',23),('행복을 주는 사람',28),('삶이 그대를 속일지라도',35),('봄바람 난 년들',46),('Earth Song',60),('더불어 숲',65),('머그컵을 붙잡아',78),('별',87),('고향의 봄',98),('아름다운 세상 다 함께 나눠요',107),('Heal the World',117),('남촌',130),('The Sound of Music联唱',139),('Tonight & America',170),('The Phantom of the Opera',184),('Memory',197),('지금 이 순간',204),('Dancing Queen',209)]],
 8:[item('little man in a hurry（完整24页）',1),item('Chichester Psalms第二乐章两页残片（印刷页19—20）',25)],
 10:[item(t,p) for t,p in [('Seit ich ihn gesehen',1),('Er, der Herrlichste von allen',6),('Ich kann’s nicht fassen, nicht glauben',14),('Du Ring an meinem Finger',21),('Helft mir, ihr Schwestern',26),('Süßer Freund, du blickest',32),('An meinem Herzen, an meiner Brust',38),('Nun hast du mir den ersten Schmerz getan',42)]],
 25:[item('The Fire Dance of Luna — Darius Lim',1),item('Remember Me — Deborah Govenor',18)],
 37:[item(t,p) for t,p in [('Praise the Lord — Handel / Hal H. Hopson',1),('Sing unto God — Handel / Robert P. Coste',8),('Go Down Moses — Mark Hayes',20),('There Will Be a New Day! — Greg Gilpin',35),('Long Time Ago — Copland / Irving Fine',42)]],
 51:[item(t,p+4) for t,p in [('I Got Rhythm',1),('Tonight and America',14),('Over the Rainbow',20),('The Sound of Music联唱',25),('The Phantom of the Opera',56),('Memory',69),('On My Own',76),('Sun and Moon',83),('Jekyll and Hyde联唱',92),('Dancing Queen',120)]],
}

IDENTITY={
 6:[('Eric Whitacre官方作品目录：Five Hebrew Love Songs','https://ericwhitacre.com/music-catalog/five-hebrew-love-songs','原诗、编制版本；非中文译名依据')],
 7:[('Eric Whitacre官方作品目录：Leonardo Dreams of His Flying Machine','https://ericwhitacre.com/music-catalog/leonardo-dreams-of-his-flying-machine','英语与意大利语原文并用；非中文译名依据')],
 8:[('Eric Whitacre作曲家说明','https://ericwhitacre.com/blog/little-man-in-a-hurry-with-recording','The City and the Sea末首、英语原词'),('Bernstein官方作品目录：Chichester Psalms','https://www.leonardbernstein.com/works/view/14/chichester-psalms','第二乐章Psalm23希伯来原文，与当前附页19—20的Adonai roi / Gam ki eilech核对')],
 11:[('Boosey & Hawkes：Gloria','https://www.boosey.com/cr/music/Karl-Jenkins-Gloria/55096','拉丁语、希伯来语、英语原作文本及五乐章')],
 13:[('Boosey & Hawkes：Requiem','https://www.boosey.com/cr/music/Karl-Jenkins-Requiem/47412','拉丁文弥撒与日语俳句原词')],
 14:[('Boosey & Hawkes：Stabat Mater声乐谱','https://www.boosey.com/publications/sheet-music/Jenkins-Karl-Stabat-Mater/39402','作品范围、12乐章与钢琴声乐谱；语言逐项以当前谱内说明为准')],
 15:[('Boosey & Hawkes：Stella natalis','https://www.boosey.com/publications/sheet-music/Karl-Jenkins-Stella-Natalis-SATB-Vocal-Score/39881','12乐章、原词及声乐缩编身份')],
 18:[('Boosey & Hawkes：The Peacemakers','https://www.boosey.com/cr/music/Karl-Jenkins-The-Peacemakers/57402','作者说明、作品范围；多语言演唱词另查当前谱面')],
 25:[('Darius Lim官方作品目录','https://dariuslim.com/music/the-fire-dance-of-luna','Fire Dance作曲家身份，页眉使用者不作作者；Remember Me依当前PDF第18页Deborah Govenor署名')],
 39:[('Darius Lim官方作品目录','https://dariuslim.com/music/the-water-dance-of-lluvia','作品身份；词语性质以当前谱面核对')],
 44:[('Sony Music官方：中岛美嘉《雪の華》','https://www.sonymusic.co.jp/Music/Arch/AI/MikaNakashima/download/d6.html','Satomi词、松本良喜曲、原作日语；当前PDF为韩语译配')],
 46:[('Edition Korea作曲家作品页','https://editionkorea.co.kr/shop/%EB%B0%94%EB%9E%8C%EC%9D%80-%EB%82%A8%ED%92%8D-%EC%A1%B0%ED%98%9C%EC%98%81/','只核对바람은 남풍作曲家조혜영；中文为暂译')],
}

def main():
    inventory={r['n']:r for r in read(OUT/'source_inventory.json')}
    entries=[]
    for n,orig,zh,number,edition,composer,category,voices,lang,notes in ROWS:
        status='provisional'
        sources=[dict(label='据当前谱面的原题、原词及实际范围拟译',location='中文为暂译；用户文件名已有中文的予以保留，但不声称是本站旧条目或已核定通行译名')]
        if n==2:
            status='reference'
            sources=[dict(label='澳门特别行政区政府文化局：绝美女声',url='https://m.icm.gov.mo/gb/events/detail/2594',location='节目列布里顿《圣诞颂歌仪式》；只作为同一作品中文题名用例，当前编制按本谱核对')]
        bt=dict(schema_version=1,original_title=orig,title_zh=zh,catalog_number=number,version_label=edition,
            translation_status=status,aliases_zh=[],translation_sources=sources,review_status='curated',
            batch_id=PREFIX,source_work='',source_title=Path(inventory[n]['source_path']).stem,
            notes='按当前谱件身份、原词及范围著录。'+('中文为暂译。' if status=='provisional' else ''))
        if n==6:bt['aliases_zh']=['五首希伯来民歌（源文件旧题，非作品体裁）']
        if n==44:bt['aliases_original']=['눈의 꽃','Yuki no Hana']
        if n==37:bt['notes']+='原文栏是据源文件内容拟定的英文集合题，不冒充谱面原题。'
        title=f'{orig} / {zh}'+(f', {number}' if number else '')+f'（{edition}）'
        work={8:'The City and the Sea，第5首（附另一作品片段）',19:'Les Chansons des Roses，第5首'}.get(n,'')
        entries.append(dict(n=n,title=title,composer=composer,work=work,category=category,sub_category='',
            voice_types=voices,voice_count='',language=lang,tonality='降B大调' if n==48 else '',
            notes=notes,edition=edition,contents=CONTENTS.get(n,[]),bilingual_title=bt,
            identity_sources=[dict(label=a,url=b,location=c) for a,b,c in IDENTITY.get(n,[])],
            submitter_name='王顾亚',page_count=inventory[n]['page_count']))
    assert len(entries)==len(inventory)==51 and sum(r['page_count'] for r in entries)==2108
    assert [r['n'] for r in entries]==list(range(1,52))
    save(OUT/'metadata.json',dict(submitter_name='王顾亚',entries=entries))
    save(OUT/'exclusions.json',[])
    save(OUT/'visual_review.json',dict(reviewed_file_numbers=list(range(1,52)),all_contact_sheets_reviewed=True,
        main_pdf_pages_parsed_rendered=2108,main_contact_sheets_reviewed=22,header_contact_sheets_reviewed=9,
        review_scope='All 51 PDFs parsed, rendered and visually reviewed in complete contact sheets; titles, scoring, languages, boundaries, combined files and anomalies checked at higher resolution. Not note-by-note proofreading.',
        original_pdfs_unchanged=True,notes=['08:24 pages complete little man in a hurry plus two pages Chichester Psalms II, not Five Hebrew Love Songs.','25:17 pages Fire Dance plus 7 pages Remember Me by Deborah Govenor.','44:original Japanese work, current Korean translation arrangement; language Japanese.','51 and 01 are different programme collections; overlapping independently supplied single scores retain their own scope.']))
    print('Frozen 51 scores, 2108 pages; no excluded whole files')

if __name__=='__main__':main()
