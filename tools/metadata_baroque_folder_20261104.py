"""Bounded, score-specific metadata and bilingual titles for Wang Guya's submission."""
from prepare_baroque_folder_20261104 import OUT, read, save

BA='https://emag.baerenreiter.com/wp-content/uploads/2025/05/Baerenreiter_Catalogue_China_2024_2025.pdf'
BA26='https://emag.baerenreiter.com/wp-content/uploads/2026/06/SPA00471_China_2026_nur_chinesisch_ohne_Links.pdf'
SOURCES={
 'ba':dict(label='Bärenreiter 2024/25中文目录',url=BA,location='宗教与世俗声乐作品，第77页及佩尔戈莱西条目；仅用于作品中文名称，不认定当前PDF为该版'),
 'ba26':dict(label='Bärenreiter 2026中文目录',url=BA26,location='蒙特威尔第《圣母晚祷》条目；仅用于作品中文名称'),
 'coffee':dict(label='澳门文化中心：巴哈《咖啡康塔塔》',url='https://www.ccm.gov.mo/gb/othershow/75597?text=1',location='作品介绍，BWV 211'),
 'egypt':dict(label='香港小交响乐团：《以色列人在埃及》',url='https://hksl.org/zh-hant/concert/handel-israel-in-egypt/',location='演出作品名称，繁体转简体'),
 'gloria':dict(label='国家大剧院：维瓦尔第《荣耀经》选段',url='https://www.chncpa.org/yspj_260/zjcpldsj/wqhg_273/201709/t20170904_176324.html',location='节目单；采用体裁名称，不将RV 588与RV 589合并'),
 'tedeum':dict(label='清华大学音乐图书馆：夏庞蒂埃《感恩赞》',url='https://music.lib.tsinghua.edu.cn/index.php?a=lists&c=index&catid=&m=content&yysq=477',location='资源列表：CHARPENTIER Te Deum；仅采用同一赞歌的中文名称'),
 'juditha':dict(label='Apple Music古典乐：朱迪达的胜利，RV 644',url='https://classical.music.apple.com/cn/album/1479182551',location='作品与目录号对应；不借用录音编制作为本谱编制'),
 'legacy':dict(label='本站既有同一作品中文标题',location='本批基线目录中的BWV 244及HWV 56；不同版本分别保留'),
 'literal':dict(label='据本份谱面原文及歌词语境拟译',location='本批独立核验；未取得可直接采用的中文用例，标为暂译，不称为通行译名'),
}
BACH='J.S. Bach/巴赫'; HANDEL='Georg Friedrich Händel/亨德尔'; LOTTI='Antonio Lotti/洛蒂'
CAR='Giacomo Carissimi/卡里西米'; SCH='Heinrich Schütz/许茨'; MON='Claudio Monteverdi/蒙特威尔第'
VIV='Antonio Vivaldi/维瓦尔第'; PUR='Henry Purcell/珀塞尔'; PER='Giovanni Battista Pergolesi/佩尔戈莱西'
GR='Alessandro Grandi/格兰迪'; CHA='Marc-Antoine Charpentier/夏庞蒂埃'; BIB='Heinrich Ignaz Franz Biber/比伯'
FULL='宗教声乐作品总谱'; SMALL='宗教声乐作品'; CHOR='合唱作品'; BOOK='乐谱书/曲集'
M=[]

def add(n,original,zh,number,composer,voices,*,language='拉丁语',category=SMALL,version='',notes='',edition='',work='',count='',key='',source='literal',aliases=None,contents=None):
    source_title=original+(', '+number if number else '')+('（'+version+'）' if version else '')
    title=original+' / '+zh+(', '+number if number else '')+('（'+version+'）' if version else '')
    bilingual=dict(schema_version=1,source_title=source_title,source_work=work,original_title=original,title_zh=zh,
                   catalog_number=number,version_label=version,translation_status=('legacy' if source=='legacy' else 'provisional' if source=='literal' else 'reference'),
                   aliases_zh=aliases or [],translation_sources=[SOURCES[source]],notes=('据实际作品身份、原词及本份谱件范围著录。'+('中文为暂译。' if source=='literal' else '')),review_status='curated',batch_id='baroque-wang-guya-20261104')
    M.append(dict(n=n,title=title,composer=composer,work=work,category=category,sub_category='',voice_types=voices,voice_count=count,
                  language=language,tonality=key,notes=notes,edition=edition or version or '声乐谱',contents=contents or [],bilingual_title=bilingual,submitter_name='王顾亚'))

add(1,'Schweigt stille, plaudert nicht','咖啡康塔塔','BWV 211',BACH,'女高音、男高音、男低音、器乐与通奏低音',language='德语',category='音乐会咏叹调/世俗康塔塔',version='总谱',count='3',source='coffee',notes='原文别称Kaffee-Kantate；本文件为含独唱及末尾三重唱的整部总谱，非合唱曲集；附封面及空白页',contents=[dict(title='总谱正文',pdf_page=3)])
add(2,'Johannes-Passion','圣约翰受难曲','BWV 245',BACH,'独唱、混声合唱、管弦乐与通奏低音',language='德语',category=FULL,version='NBA总谱',source='ba',aliases=['约翰受难曲'],notes='谱面题Passio secundum Johannem；新巴赫全集II/4，Bärenreiter 1973；封面拉丁标题不改变德语原词',contents=[dict(title='第一部分',pdf_page=3)])
add(3,'Kyrie aus der Missa in c mit Christe in g','垂怜经（含巴赫的基督垂怜经）','BWV Anh. 26、BWV 242','Francesco Durante；J.S. Bach','女高音、女低音、混声合唱、弦乐与通奏低音',category=FULL,version='总谱',notes='原文件误名Bach Mass in g BWV 25，实际为杜兰特c小调弥撒的Kyrie，含J.S.巴赫新作g小调Christe BWV 242；不是BWV 25或完整g小调弥撒。谱面题Fremde Komposition；NBA II/2，印刷页297—310。作品归属核对：Netherlands Bach Society https://www.bachvereniging.nl/en/bwv/bwv-242',contents=[dict(title='Kyrie正文',pdf_page=3)])
add(6,'Herz und Mund und Tat und Leben','心与口、业绩与生平','BWV 147',BACH,'独唱、混声四部合唱、管弦乐与通奏低音',language='德语',category=FULL,version='总谱',source='ba',aliases=['心、口、行为与生活'],notes='NBA I/28.2，Bärenreiter 1995；正文印刷页65—128。整部康塔塔，不把其中众赞歌《Jesu, Joy of Man’s Desiring》的英文改编名用作全曲标题',contents=[dict(title='正文：Herz und Mund und Tat und Leben',pdf_page=3)])
add(7,'Befiehl du deine Wege','交托你的道路','BWV 244 No. 44',BACH,'混声四部合唱',language='德语',category=CHOR,version='人声合唱谱',count='4',work='Matthäus-Passion / 马太受难曲, BWV 244',notes='独立众赞歌，曲号44依本谱；CPDL 2016，Carsten Bohnhorst编辑，LilyPond排谱；未附管弦乐声部')
add(8,'Was Gott tut, das ist wohlgetan','上帝所做的尽都美善','BWV 250',BACH,'混声四部合唱、管乐、弦乐与通奏低音',language='德语',category=CHOR,version='总谱',count='4',notes='题Vor der Trauung；NBA III/2.1，Bärenreiter 1991；实际含人声及乐器，不作为独立乐队分部')
add(9,'Ach Gott, erhör mein Seufzen','啊，上帝，请听我的叹息','BWV 254',BACH,'四部和声短谱（未附歌词）',language='德语',category=CHOR,version='无歌词短谱',count='4',notes='印刷页105，第186首；两行谱表保存众赞歌四部和声，未印歌词，按原作德语著录，不作为钢琴改编曲命名')
add(10,'Matthäus-Passion','马太受难曲','BWV 244',BACH,'独唱、双混声合唱、钢琴',language='德语',category=FULL,version='Julius Stern钢琴声乐谱',source='legacy',notes='Edition Peters，版号7644；Julius Stern缩编，Hermann Kretzschmar前言。独唱、双合唱与钢琴缩编谱，原文件非管弦乐总谱；目录使用历史78段分曲法',contents=[dict(title='本版分曲目录',pdf_page=4),dict(title='第一部分正文',pdf_page=5)])
add(11,'Jesu, meine Freude','耶稣，我的欢乐','BWV 227',BACH,'混声合唱（四至五声部）',language='德语',category=CHOR,version='指挥合唱谱',source='ba',notes='Konrad Ameln、Gottfried Wolters编辑；各段含四或五个人声声部，本文件未写独立器乐谱表',contents=[dict(title='经文歌正文',pdf_page=3)])
add(12,'De profundis','自深处','',BIB,'混声四部合唱、弦乐、管风琴',category=FULL,version='Wim Looyestijn总谱及分谱合订',count='4',notes='取自Vesperae longiores ac breviores，1693；Wim Looyestijn 2013排谱；前9页为总谱，其后附人声及器乐分谱，保留整份混合合订文件；谱注允许非商业复制',contents=[dict(title='总谱',pdf_page=1),dict(title='分谱',pdf_page=10)])
add(13,'Plaudite tympana à 54','击鼓欢呼','',BIB,'双合唱团、管弦乐与通奏低音',category=FULL,version='54声部总谱',notes='1682年作品；Philip Legge 2007排谱，注时值减半；54指全部声乐及器乐谱线，不能写成人声54部',contents=[dict(title='总谱正文',pdf_page=2)])
add(14,'Ave verum corpus','圣体颂','',CAR,'混声四部合唱、管风琴',count='4',notes='James Gibb editions；人声SATB另附管风琴声部')
add(15,'Exsultabunt justi','义人必欢欣','',CAR,'三女高音、通奏低音',count='3',notes='Mick Swithinbank、Jonnathan Goodliffe编辑；三条Soprano声部及通奏低音，不标成混声四部合唱')
add(16,'Dixit Dominus a 8 voci','主对我主说','',CAR,'双混声四部合唱、管风琴通奏低音',count='8',version='总谱及人声、管风琴分谱合订',notes='Düben收藏UUB vmhs011,00；SMC 2009。合订文件含总谱及各人声、管风琴分谱，保留整份PDF')
add(17,'Veni sponsa Christi','来吧，基督的新娘','',CAR,'六声部合唱、通奏低音',count='6',notes='CCATTB及通奏低音；Düben收藏UUB vmhs012,006；SMC 2013')
add(18,'Missa L’Homme armé a 12','武装的人弥撒','',CAR,'三混声四部合唱、管风琴通奏低音',category=FULL,count='12',version='低四度版，归属存疑',notes='Sabine Cassola 2009转录；据法国国家图书馆D.1844；本谱正文明确标Giacomo Carissimi (doubtful work)，保留传署名及归属疑点，不将作曲归属写成定论。alla quarta bassa指低四度版本')
add(19,'Historia di Jephte','耶弗他','',CAR,'独唱、六声部合唱、通奏低音',category=FULL,version='25页排谱本',notes='谱面题HISTORIA DI Jephte；拉丁歌词，含Historicus与Jephte等角色及合唱；与本批29页Charpentier抄本整理版分别保留')
add(20,'Histoire de Jephté','耶弗他','',CAR,'独唱、六声部合唱、通奏低音',category=FULL,version='据Charpentier抄本整理版',notes='Peter McCarthy 2019，据巴黎Charpentier抄本整理；作曲仍署Carissimi，Charpentier是抄写者。附版本差异与编辑干预说明；法语题名及英语导读不改变拉丁原词',contents=[dict(title='编辑说明',pdf_page=2),dict(title='正文',pdf_page=4)])
add(21,'Alma mia','我的灵魂','',"Antonio Cesti/切斯蒂",'中声部独唱、两小提琴、通奏低音',language='意大利语',category='歌剧咏叹调',version='器乐伴奏总谱',work='L’Argia',notes='选自L’Argia第三幕第六场，Laurindo咏叹调；Giovanni Filippo Apolloni词；本文件只含Alma mia，不是整部歌剧')
add(22,'Messe à 8 voix et 8 violons et flûtes','八人声与八件弦管乐器弥撒','H. 3',CHA,'双合唱团、器乐与通奏低音',category=FULL,count='8',version='2015年整理总谱',notes='1672年作品、1680年代作曲家修订版；封面及双语导读，正文拉丁语；Louis Copie，Amsterdam 2015',contents=[dict(title='本版目录',pdf_page=3)])
add(23,'Te Deum','感恩赞','H. 146',CHA,'独唱、混声合唱、管弦乐与通奏低音',category=FULL,version='Eulenburg总谱',source='tedeum',notes='Jean-Paul Montagnier编辑；法语作曲家不等于法语歌词，本曲原词拉丁语')
add(24,'Messa seconda a 8','第二弥撒','',GR,'双混声四部合唱、通奏低音',category=FULL,count='8',version='Wim Looyestijn总谱',notes='据1638年威尼斯Due Messe Concertate；Wim Looyestijn 2018排谱，谱注允许非商业复制')
add(25,'O quam tu pulchra es','你是多么美丽','',GR,'女高音、两琉特琴',count='1',version='声乐与琉特琴指法谱',notes='Anton Höger 2016将伴奏整理为两部琉特琴指法谱；保留女高音及拉丁原词，不当作纯器乐琉特琴分谱')
add(26,'Ave Regina coelorum','天后，万福','',GR,'五声部合唱、管风琴通奏低音',count='5',version='Allen Garvin排谱本',notes='原谱拼作coelerum；Motetti à 5 voci，Vincenti，Venice 1614；Allen Garvin 2018排谱，CC BY-NC 2.5；末页附英语译文，语言仍为拉丁语')
add(27,'Cantabo Domino in vita mea','我要一生歌颂上主','',GR,'混声四部合唱，无伴奏',category=CHOR,count='4',notes='James Gibb editions；拉丁《诗篇》103:33、34b；实际SATB，无独立伴奏声部')
add(28,'O be joyful in the Lord','你们当向主欢呼','HWV 246',HANDEL,'独唱、三部合唱、器乐与通奏低音',language='英语',category=FULL,version='第一首Chandos颂歌总谱',notes='原谱题Anthem I，Chandos Anthems第1首；含器乐谱与钢琴缩谱，正文附德语译词；语言按英语原文著录')
add(30,'Utrecht Jubilate','乌得勒支欢呼颂','HWV 279',HANDEL,'独唱、混声合唱、器乐与通奏低音',language='英语',category=FULL,version='Chrysander总谱',notes='1713年作品；封面误写HWV 278，内页题Utrecht Jubilate，目录按HWV 279更正；不是Te Deum HWV 278。附德语译词',contents=[dict(title='Utrecht Jubilate正文',pdf_page=3)])
add(31,'Utrecht Te Deum','乌得勒支感恩赞','HWV 278',HANDEL,'独唱、混声合唱、管弦乐与通奏低音',language='英语',category=FULL,version='Adrio、Grote总谱',notes='Adam Adrio、Gottfried Grote编辑；拉丁标题Te Deum Laudamus下实际使用英语原词')
add(32,'Messiah','弥赛亚','HWV 56',HANDEL,'四独唱、混声合唱、管弦乐与通奏低音',language='英语',category=FULL,version='Eulenburg、Priestman总谱',source='legacy',notes='Brian Priestman编辑，Eulenburg 1963；Charles Jennens原词，附基于Chrysander的德语译词；按英语原文著录')
add(33,'Zadok the Priest','祭司撒督','HWV 258',HANDEL,'七声部合唱、管弦乐与通奏低音',language='英语',category=FULL,count='7',version='Oxford总谱',notes='Coronation Anthem No.1；实际SSAATBB七部合唱；Oxford University Press 1990')
add(34,'No, di voi non vo’ fidarmi','不，我不愿相信你们','HWV 189',HANDEL,'二女高音、通奏低音',language='意大利语',category='艺术歌曲',count='2',version='室内二重唱',notes='Martin Straeten 2001，pmx/musixtex排谱；谱注允许非商业复制；独立室内二重唱，不作为歌剧重唱')
add(35,'Quel fior che all’alba ride','那朵在晨曦中微笑的花','HWV 192',HANDEL,'二女高音、通奏低音',language='意大利语',category='艺术歌曲',count='2',version='室内二重唱',notes='Martin Straeten 2001，pmx/musixtex排谱；谱注允许非商业复制；独立室内二重唱')
add(36,'Israel in Egypt','以色列人在埃及','HWV 54',HANDEL,'独唱、双合唱团、管弦乐与通奏低音',language='英语',category=FULL,version='Händel-Gesellschaft第16卷总谱',source='egypt',notes='原封面Israel in Aegypten；此卷为Exodus、Moses’ Song两部分版本，不能称含前置哀歌的三部分原始稿；英语原词与德语译词对照',contents=[dict(title='文本与分曲目录',pdf_page=8),dict(title='Exodus',pdf_page=11),dict(title='Moses’ Song',pdf_page=125)])
add(38,'Credo in F','信经','',LOTTI,'混声合唱、弦乐与通奏低音',category=FULL,key='F大调',version='SLUB手稿扫描',notes='SLUB Dresden，Mus.2159-D-5；含封面、手稿谱面及纸张水印照片；不是现代排谱本。与Ben Byram-Wigfield整理版分别保留',contents=[dict(title='手稿正文',pdf_page=3)])
add(39,'Crucifixus a 6','钉十字架','',LOTTI,'混声六部合唱，无伴奏',category=CHOR,count='6',version='James Gibb六声部版',notes='实际SSAATB，与八声部、十声部及男声改编为不同谱件')
add(40,'Crucifixus a 8','钉十字架','',LOTTI,'混声八部合唱、通奏低音',category=CHOR,count='8',version='据Graulich、Horn版调整本',notes='封面说明据1967年Günter Graulich、Paul Horn版，已去掉通奏低音实现、换气及更改拍号等编辑项目；保留该版本说明，不称未经处理扫描')
add(41,'Crucifixus','钉十字架','',LOTTI,'男声四部合唱（附排练钢琴谱）',category=CHOR,count='4',version='Davison男声改编',notes='Concord Series No.42，E.C. Schirmer 1923；A.T.D.编配（文件名Davison）；TTBB无伴奏，钢琴仅供排练')
add(42,'Crucifixus a 10','钉十字架','',LOTTI,'混声十部合唱、通奏低音',category=CHOR,count='10',version='十声部长页总谱',notes='实际SSSAATTTBB加通奏低音，不与六声部或八声部同名合并')
add(43,'Credo in F','信经','',LOTTI,'混声合唱、弦乐与键盘通奏低音',category=FULL,key='F大调',version='Byram-Wigfield整理总谱',notes='Ancient Groove Music，Ben Byram-Wigfield 2018；据Dresden Mus.2159-D-5整理；含八声部Crucifixus，通奏低音实现及编辑说明保留。与手稿扫描分别收录')
add(44,'Crucifixus a 8','钉十字架','',LOTTI,'混声八部合唱、通奏低音',category=CHOR,count='8',version='Raymond Nagem版',notes='Raymond Nagem 2014编辑；SSAATTBB与键盘通奏低音；谱注CPDL许可，允许复制、分发、演出和录音')
add(45,'Miserere mei','求主垂怜','',LOTTI,'混声四部合唱，无伴奏',category=CHOR,count='4',notes='James Gibb editions；SATB谱；不因题名相近而套用阿莱格里的同题作品')
add(46,'Missa brevis','短弥撒','',LOTTI,'混声四部合唱，无伴奏',category=CHOR,count='4',version='含Kyrie、Sanctus、Benedictus、Agnus Dei',notes='原文件名Missa brevis in F，但谱面三降号，不沿用未经证实的F大调；调性留空。CPDL 2001；实际收录Kyrie、Sanctus、Benedictus、Agnus Dei，不虚补Gloria、Credo')
add(47,'Cantate Domino','你们当向主歌唱','',MON,'六声部合唱',category=CHOR,count='6',notes='谱面六条人声谱表；拉丁原词；此独立文件未附器乐通奏低音谱表')
add(48,'Sanctissimae Virgini Missa senis vocibus ac Vesperae','圣母弥撒与晚祷','',MON,'人声分谱与通奏低音合订',category=BOOK,version='1610年原版影印分谱合订',source='ba26',notes='Ricciardo Amadino，Venice 1610；包含六声部弥撒In illo tempore与圣母晚祷等的原版声部分册合订，非仅一部现代晚祷总谱；各分册独立印刷页码，保留原合订范围')
add(49,'Vespro della Beata Vergine','圣母晚祷','SV 206',MON,'独唱、多合唱团、器乐与通奏低音',category=FULL,version='Eulenburg、Roche总谱，前言及附录有删节',source='ba26',notes='Jerome Roche编辑，Eulenburg 1994；原文件省去部分前言及礼仪补编，保留主体总谱、六声部Magnificat附录与译文。PDF含14个失效的非页面xref对象；两种解析器页数一致，257页均可读取及渲染；原件不重写。拉丁演唱原词，德法英说明与译文不计入语言')
add(50,'Dixit Dominus a 12 voci, VI toni','主对我主说','',"Orazio Benevoli/贝内沃利",'三混声四部合唱、通奏低音',category=FULL,count='12',version='第三合唱团低音声部缺失',notes='据Münster Diözesanbibliothek，Sant.Hs.874,2；SMC 2012；原谱明确标Manca il Basso del 3.choro，第三合唱团低音缺失，相关谱线空白；作为存有缺失的研究谱收录，不称完整十二声部演出谱')
add(52,'La serva padrona','女仆作夫人','',PER,'女高音、男低音、弦乐与键盘通奏低音',language='意大利语',category='歌剧总谱',version='两幕间奏剧总谱',aliases=['女仆做夫人','女佣作夫人'],notes='原文件误拼pardona，按谱内padrona更正。人物Serpina、Uberto，Vespone为哑角；实际管弦乐总谱，不能因文件名含声乐作品而标作钢琴缩编')
add(53,'Stabat Mater','圣母悼歌','',PER,'女高音、女低音、弦乐与通奏低音',category=FULL,version='弦乐伴奏总谱',source='ba',key='f小调',count='2',notes='扫描正文从第1乐章开始；原编制两位独唱，不添加合唱编制；与本批T.B.Pratt合唱管风琴改编分别保留')
add(54,'Stabat Mater','圣母悼歌','',PER,'女高音、女低音、混声合唱、管风琴',category=FULL,version='T.B. Pratt合唱管风琴改编',source='ba',notes='虽文件名vocal_score，实际是T.B.Pratt为独唱、混声合唱与管风琴所作改编；按当前版本编制著录',contents=[dict(title='本版12段目录',pdf_page=2),dict(title='Stabat mater dolorosa',pdf_page=3)])
add(55,'Hear my prayer, O Lord','主啊，请听我的祈祷','',PUR,'混声八部合唱，无伴奏',language='英语',category=CHOR,count='8',notes='James Gibb editions；实际SSAATTBB，无独立伴奏声部')
add(56,'See, we assemble','看，我们聚集在此','',PUR,'混声四部合唱、键盘与通奏低音',language='英语',category=CHOR,count='4',version='含前一段结尾',work='King Arthur / 亚瑟王',notes='选自King Arthur寒冷场景；PDF第1页上部为前一独唱段落结尾，Choeur — See, we assemble从该页中部开始；保留相邻段落及原文件')
add(57,'Te Deum and Jubilate','感恩赞与欢呼颂','',PUR,'独唱、混声合唱、小号、弦乐与键盘通奏低音',language='英语',category=FULL,version='Novello总谱',notes='原文件名Purcell Canticle；实际合订Te Deum Laudamus及Jubilate，印刷页90—131；拉丁体裁名下为英语原词，另含键盘缩谱')
add(58,'Behold now, praise the Lord','看哪，你们当赞美主','',PUR,'独唱、混声合唱、弦乐与管风琴',language='英语',category=FULL,version='Novello总谱',notes='原文件名Purcell verse anthem，实际曲名见谱头；Novello，版号14571，印刷页49—63；含器乐声部及管风琴缩谱')
add(59,'Jehova, quam multi sunt hostes mei','耶和华啊，我的仇敌何其多','Z. 135',PUR,'混声五部合唱、管风琴',count='5',notes='SSATB与管风琴；拉丁《诗篇》第3篇；CPDL 2007，谱注允许复制、分发、演出、录音')
add(60,'Oratorio per la Settimana Santa','圣周清唱剧','',"Luigi Rossi/路易吉·罗西",'独唱、五声部合唱、两小提琴与通奏低音',language='意大利语',category=FULL,notes='Woerden 2024排谱；含Pilato、Demone、Vergine Maria及群体合唱；英语和荷兰语导读不计作演唱语言',contents=[dict(title='人物及编制说明',pdf_page=2),dict(title='总谱正文',pdf_page=3)])
add(61,'Beatus vir','有福的人','RV 597 No. 1',VIV,'双合唱团、器乐与管风琴',category=FULL,version='第1乐章总谱',work='Beatus vir, RV 597',notes='jamc2014；正文标题I – Beatus vir，实际仅第1乐章，不称RV 597全曲；两组SATB合唱及器乐谱表')
add(62,'Credo','信经','RV 591',VIV,'混声四部合唱、弦乐与通奏低音',category=FULL,count='4',key='e小调',version='Vladimir Ursic排谱本',notes='Vladimir Ursic 2000；含Credo、Et incarnatus、Crucifixus、Et resurrexit各段；作品身份核对Ricordi声乐作品目录')
add(63,'Gloria','荣耀经','RV 589',VIV,'独唱、混声合唱、钢琴',category=FULL,version='Westermann钢琴声乐谱',source='gloria',aliases=['荣耀颂'],notes='Clayton Westermann编辑及英语译词，Serenissima Music；实际拉丁原词与英语译词对照，语言仅拉丁语',contents=[dict(title='12乐章目录',pdf_page=3),dict(title='Gloria in excelsis',pdf_page=4)])
add(64,'Gloria in excelsis Deo','荣耀归于至高上帝','RV 588 No. 1',VIV,'女低音独唱、混声合唱、管弦乐与通奏低音',category=FULL,version='第1乐章总谱',work='Gloria / 荣耀经, RV 588',notes='仅含155小节的第1乐章，女低音Sonoro modulamine voce与合唱Gloria in excelsis Deo相互交替；并非整部RV 588或RV 589。作品结构核对Ricordi校勘版介绍及ACDA Choral Journal 2011年4月')
add(65,'Juditha triumphans','朱迪达的胜利','RV 644',VIV,'独唱、合唱、管弦乐与通奏低音',category=FULL,version='自笔稿彩色扫描',source='juditha',aliases=['犹滴的胜利','友第德的胜利'],notes='总谱自笔稿影像，含历史谱号、修改与空白页，正文从开场Arma, caedes, vindictae, furores至终场Vivat in pace；第179页有Fine，第180页为空白谱纸，非现代排谱本')
add(66,'Matthäuspassion','马太受难曲','SWV 479',SCH,'独唱、混声合唱，无伴奏',language='德语',category=FULL,version='Peter Kaplan版',notes='CPDL 2009，Peter Kaplan编辑；封面英语说明不改变德语演唱原词')
add(67,'Musikalische Exequien I: Nacket bin ich vom Mutterleibe kommen','葬礼音乐第一部：我赤身出于母胎','Op. 7 No. 1, SWV 279',SCH,'独唱、六声部合唱、通奏低音',language='德语',category=FULL,version='旧全集总谱',notes='原文件以首句命名，实际含整部第I部分，印刷页61—97；不含SWV 280、281两部分，不当作三部全套。旧许茨全集第12卷，含六声部及补充合唱声部',contents=[dict(title='第一部：Concert in Form einer deutschen Begräbnis-Missa',pdf_page=1)])
add(68,'Il primo libro de madrigali','牧歌第一集','Op. 1, SWV 1–19',SCH,'五声部合唱（末曲八声部）',language='意大利语',category=BOOK,version='旧全集合订，含交界重页',notes='以O primavera开头，实际收录I—XIX十九首牧歌，末首Vasto mar为双合唱团；不是仅SWV 1单曲。各独立曲目拼接时含交界页重复，原PDF保留；意大利原词，不因作曲家国籍标德语',contents=[dict(title='第I首：O primavera',pdf_page=1),dict(title='第XIX首：Vasto mar',pdf_page=87)])
add(69,'Johannespassion','约翰受难曲','SWV 481',SCH,'独唱、混声四部合唱，无伴奏',language='德语',category=FULL,version='Peter Kaplan版',notes='Peter Kaplan，ChoralWiki/CPDL 2008；封面英语标题St. John Passion，实际德语原词，不与巴赫BWV 245混同')
add(70,'Lukaspassion','路加受难曲','SWV 480',SCH,'独唱、混声四部合唱，无伴奏',language='德语',category=FULL,version='Peter Kaplan版',notes='CPDL 2009，Peter Kaplan编辑；封面英语说明不计入作品语言')

def main():
    inventory={r['n']:r for r in read(OUT/'source_inventory.json')}
    assert len(M)==65 and {r['n'] for r in M}==set(inventory)-{4,5}
    for r in M:
        r['page_count']=inventory[r['n']]['page_count']
        assert all(1<=c['pdf_page']<=r['page_count'] for c in r['contents'])
    save(OUT/'metadata.json',dict(submitter_name='王顾亚',entries=M,sources=SOURCES,source_review_status='deferred_by_user'))
    save(OUT/'held.json',[dict(n=4,reason='缺少印刷页147—156，且216—226页移到157页之前；暂缓，保留原文件'),dict(n=5,reason='倒序截取印刷页104—88，含不完整前段；内容已由本批完整BWV 147总谱覆盖，跳过')])
    print('Prepared',len(M),'bilingual entries;',sum(r['page_count'] for r in M),'pages')

if __name__=='__main__': main()
