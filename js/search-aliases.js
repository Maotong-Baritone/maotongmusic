/* Search only: names Chinese singers commonly use, and pinyin for composers. Displayed titles are unaffected. */
(function (root) {
    'use strict';

    // [start of the original title, other names]. A third value limits the entry to one composer.
    const TITLES = [
        ['Una furtiva lagrima', '偷洒一滴泪 偷洒一滴眼泪 一滴情泪 一滴晶莹的泪'],
        ['Caro mio ben', '卡罗米奥本 我亲爱的 我亲爱的宝贝'],
        ['O mio babbino caro', '啊我亲爱的爸爸 我亲爱的父亲'],
        ['La donna è mobile', '女人善变 女人爱变心 女人多变'],
        ['Che gelida manina', '冰凉的小手 多么冰凉的小手 你那冰凉的小手'],
        ['Mi chiamano Mimì', '人们叫我咪咪 我叫咪咪 我的名字叫咪咪'],
        ['Quando me n’vo', '漫步街上 当我漫步街头 穆塞塔圆舞曲'],
        ["Quando m'en vo", '漫步街上 当我漫步街头 穆塞塔圆舞曲'],
        ['Donde lieta', '离别 咪咪的告别'],
        ['Vecchia zimarra', '破旧的大衣 旧外套'],
        ["Vissi d'arte", '为艺术为爱情 为了艺术为了爱情'],
        ['E lucevan le stelle', '星光灿烂 今夜星光灿烂'],
        ['Recondita armonia', '奇妙的和谐'],
        ['Un bel dì', '晴朗的一天 美好的一天', 'Puccini'],
        ['Addio, fiorito asil', '永别了幸福的家'],
        ['Donna non vidi mai', '从未见过这样的美人 我从未见过这样的姑娘'],
        ['In quelle trine morbide', '在这柔软的花边里'],
        ['Sola, perduta, abbandonata', '孤独失落被抛弃'],
        ["Signore, ascolta", '主人请听我说'],
        ['Tu che di gel', '冰冷的公主 冰冷的心'],
        ['Chi il bel sogno', '多蕾塔的美梦 多瑞塔的美梦'],
        ['Senza mamma', '没有妈妈 没有母亲'],
        ["Ch'ella mi creda", '让她相信我已自由'],
        ['Largo al factotum', '快给大忙人让路 忙人之歌 费加罗之歌 给忙人让路'],
        ['Una voce poco fa', '我听到美妙的歌声 我心里有个声音 美妙的歌声'],
        ['La calunnia', '诽谤像微风 造谣中伤像微风 谣言像微风 诽谤之歌', 'Rossini'],
        ['Ecco ridente in cielo', '在这美丽的天空 看天空在微笑'],
        ['Di tanti palpiti', '心儿这样跳'],
        ['Bel raggio lusinghier', '美丽迷人的光'],
        ['Non più andrai', '不要再去做情郎 再不要去做情郎 你再不要去做情郎'],
        ['Voi che sapete', '你们可知道 你们可知道什么是爱情'],
        ['Non so più', '我不知道我是谁 不知为何我心跳', 'Mozart'],
        ['Porgi, amor', '求爱神给我安慰 爱神请垂怜'],
        ['Dove sono', '美好时光在哪里 何处寻觅那美妙的好时光 美妙时刻今何在'],
        ['Deh vieni, non tardar', '美妙时刻即将来临 快来吧别迟延'],
        ['Deh, vieni alla finestra', '到窗前来吧 唐璜小夜曲'],
        ['Se vuol ballare', '如果你想跳舞 我亲爱的伯爵'],
        ['Madamina', '登记册之歌 花名册之歌 列波莱洛的咏叹调'],
        ['Batti, batti', '打吧打吧 鞭打我吧'],
        ['Vedrai, carino', '亲爱的你要是听话'],
        ['Fin ch’han dal vino', '香槟之歌 香槟咏叹调'],
        ["Fin ch'han dal vino", '香槟之歌 香槟咏叹调'],
        ['Il mio tesoro', '我的宝贝 我的珍宝', 'Mozart'],
        ['Dalla sua pace', '她的安宁就是我的安宁'],
        ["Un'aura amorosa", '爱情的气息 爱的微风'],
        ['Come scoglio', '坚如磐石'],
        ['Smanie implacabili', '难以平息的痛苦'],
        ['Der Hölle Rache', '夜后咏叹调 复仇的火焰 地狱的复仇 复仇的火焰在我心中燃烧'],
        ['O zittre nicht', '夜后咏叹调 不要害怕'],
        ['Ach, ich fühl’s', '啊我感到爱情已消失'],
        ["Ach, ich fühl's", '啊我感到爱情已消失'],
        ['Der Vogelfänger', '捕鸟人之歌 我是一个快乐的捕鸟人'],
        ['Ein Mädchen oder Weibchen', '帕帕盖诺想要一个姑娘 姑娘或妇人'],
        ['Dies Bildnis', '多么美丽的肖像 这肖像真美丽'],
        ['In diesen heil’gen Hallen', '在这神圣的殿堂里'],
        ["In diesen heil'gen Hallen", '在这神圣的殿堂里'],
        ['Casta diva', '圣洁的女神 贞洁的女神'],
        ['Ah! non credea mirarti', '啊没想到你会这样快凋谢'],
        ['Come per me sereno', '今天对我多么晴朗'],
        ['O rendetemi la speme', '啊给我希望'],
        ['Son vergin vezzosa', '我是美丽的少女'],
        ['Oh! quante volte', '啊多少次'],
        ['Vaga luna', '美丽的月亮 游移的月亮'],
        ['Malinconia, ninfa gentile', '忧郁温柔的仙女'],
        ['Vanne, o rosa fortunata', '去吧幸运的玫瑰'],
        ['Per pietà, bell’idol mio', '可怜我吧我美丽的偶像'],
        ['Regnava nel silenzio', '四周寂静 夜色笼罩寂静'],
        ['Spargi d’amaro pianto', '疯狂场景 香烟缭绕'],
        ['Il dolce suono', '疯狂场景 香烟缭绕 那温柔的声音'],
        ['Ah! mes amis', '啊朋友们 九个高音C'],
        ['Ah, mes amis', '啊朋友们 九个高音C'],
        ['Quel guardo il cavaliere', '那骑士的目光'],
        ['Prendi, per me sei libero', '拿着吧你自由了'],
        ['O luce di quest', '我心灵的光 啊我灵魂的光'],
        ['Caro nome', '亲爱的名字'],
        ['Questa o quella', '不管这位还是那位 这个那个都一样'],
        ['Cortigiani, vil razza', '你们这些奴才 狗强盗'],
        ['Tutte le feste al tempio', '每逢节日在教堂'],
        ['Libiamo', '饮酒歌 让我们高举起欢乐的酒杯'],
        ["Ah, fors'è lui", '啊也许是他 他也许是我渴望见到的人'],
        ["È strano", '啊也许是他 多么奇怪'],
        ['Sempre libera', '及时行乐 永远自由'],
        ['Addio, del passato', '永别了过去的美梦 告别了往日的美梦 再见吧往日的美梦'],
        ['Addio del passato', '永别了过去的美梦 告别了往日的美梦 再见吧往日的美梦'],
        ['Di Provenza il mar', '普罗旺斯的陆地和海洋 你可记得普罗旺斯'],
        ["De' miei bollenti spiriti", '沸腾的心 我那沸腾的心'],
        ['Stride la vampa', '熊熊烈火 烈火在燃烧'],
        ['Di quella pira', '看那熊熊烈火 柴堆上火焰熊熊'],
        ['Tacea la notte placida', '寂静的夜晚'],
        ["D'amor sull'ali rosee", '爱情乘着玫瑰色的翅膀'],
        ['Il balen del suo sorriso', '她明亮的微笑 她的微笑多迷人'],
        ['Celeste Aida', '圣洁的阿依达 天仙般的阿依达'],
        ['Ritorna vincitor', '愿你凯旋归来 祝你凯旋'],
        ['O patria mia', '啊我的祖国 啊我的故乡'],
        ['Pace, pace, mio Dio', '安宁安宁我的上帝 赐我安宁'],
        ['O don fatale', '啊致命的美貌 可怕的天赋'],
        ['Ella giammai m', '她从来没有爱过我'],
        ['Tu che le vanità', '你深知世上的虚荣'],
        ['Eri tu', '是你玷污了这个灵魂 是你毁了我的心'],
        ['Ave Maria', '圣母颂'],
        ['Credo in un Dio crudel', '雅戈的信条 我相信残酷的上帝'],
        ['Va, pensiero', '飞吧思想 乘着金色的翅膀 希伯来奴隶合唱'],
        ['Vesti la giubba', '穿上戏装 粉墨登场 披上彩衣'],
        ['Mattinata', '黎明 晨歌 清晨', 'Leoncavallo'],
        ['Voi lo sapete', '妈妈你知道 好妈妈你知道'],
        ['Ebben', '那么我要去远方 我就要远离家乡', 'Catalani'],
        ['La mamma morta', '妈妈死了 母亲被杀死'],
        ['Io son l’umile ancella', '我是艺术的仆人 我是谦卑的仆人'],
        ["Io son l'umile ancella", '我是艺术的仆人 我是谦卑的仆人'],
        ['È la solita storia', '弗雷德里克的哀歌 牧童的故事'],
        ['Cielo e mar', '天空与大海'],
        ['Habanera', '哈巴涅拉 爱情像一只自由的小鸟'],
        ["L'amour est un oiseau rebelle", '哈巴涅拉 爱情像一只自由的小鸟 爱情是只自由的鸟'],
        ['Près des remparts de Séville', '塞吉迪亚 在塞维利亚城墙边'],
        ['Votre toast', '斗牛士之歌'],
        ['La fleur que tu m’avais jetée', '花之歌 你抛给我的这朵花'],
        ["La fleur que tu m'avais jetée", '花之歌 你抛给我的这朵花'],
        ["Je dis que rien ne m'épouvante", '米卡埃拉的咏叹调 我说没有什么能让我害怕'],
        ['Je crois entendre encore', '我仍然听到 我仿佛又听见'],
        ['Mon coeur s’ouvre à ta voix', '我心花怒放 你的声音使我心花开放 我的心花开放'],
        ["Mon cœur s'ouvre à ta voix", '我心花怒放 你的声音使我心花开放 我的心花开放'],
        ["Mon coeur s'ouvre à ta voix", '我心花怒放 你的声音使我心花开放 我的心花开放'],
        ['Ah! je ris de me voir', '珠宝之歌'],
        ['Je veux vivre', '我愿生活在美梦中 朱丽叶的圆舞曲 我要生活在梦幻里'],
        ['Avant de quitter ces lieux', '瓦伦丁的咏叹调 在离开故乡之前'],
        ['Salut! demeure chaste', '你好纯洁的小屋 贞洁的小屋'],
        ['Le veau d’or', '金牛犊之歌'],
        ["Le veau d'or", '金牛犊之歌'],
        ['Pourquoi me réveiller', '春风为何将我唤醒 为什么把我唤醒 奥西安之歌'],
        ['Adieu, notre petite table', '再见吧我们的小桌子'],
        ['Où va la jeune Hindoue', '铃铛之歌 银铃之歌'],
        ['Les oiseaux dans la charmille', '玩偶之歌 木偶之歌'],
        ['Belle nuit', '船歌 霍夫曼船歌', 'Offenbach'],
        ['Connais-tu le pays', '你可知道那地方 你可知道那柠檬花开的地方'],
        ['Che farò senza Euridice', '世上没有优丽狄茜我怎能活 失去尤丽狄茜我怎么办 没有优丽狄茜'],
        ["J'ai perdu mon Eurydice", '世上没有优丽狄茜我怎能活 失去尤丽狄茜'],
        ['O del mio dolce ardor', '啊我亲爱的 我温柔的热望'],
        ["Lascia ch'io pianga", '让我痛哭吧 让我哭泣吧'],
        ['Ombra mai fu', '绿树成荫 广板 在绿树荫下'],
        ['Piangerò', '我要哭泣命运 我将为命运哭泣'],
        ["V'adoro, pupille", '我崇拜你的眼睛 我爱你明亮的眼睛'],
        ['Da tempeste', '暴风雨中的小船'],
        ['Tornami a vagheggiar', '再回来吧我的爱人'],
        ['When I am laid in earth', '当我被埋葬在地下 狄朵的哀歌'],
        ['Dich, teure Halle', '你啊亲爱的殿堂'],
        ['O du mein holder Abendstern', '晚星之歌 啊晚星 你温柔的晚星'],
        ['Winterstürme', '冬天的风暴已经过去'],
        ['Mild und leise', '爱之死 伊索尔德的爱之死'],
        ['Mein Herr Marquis', '笑之歌 侯爵请听 阿黛勒的咏叹调'],
        ['Klänge der Heimat', '恰尔达什 故乡的声音'],
        ['Lippen schweigen', '风流寡妇圆舞曲 双唇沉默'],
        ['Vilja', '维利亚之歌'],
        ['Měsíčku', '月亮颂 月亮之歌 水仙女'],
        ['Куда, куда', '连斯基咏叹调 青春你在哪里'],
        ['Kuda, kuda', '连斯基咏叹调 青春你在哪里'],
        ['Куда', '连斯基咏叹调 青春你在哪里', 'Tchaikovsky'],
        ["'O sole mio", '我的太阳 噢我的太阳'],
        ['Torna a Surriento', '重归苏莲托 归来吧苏莲托'],
        ['Non ti scordar di me', '勿忘我 请你别忘了我'],
        ['Santa Lucia', '桑塔露琪亚'],
        ['Sebben, crudele', '虽然你冷酷无情'],
        ['Amarilli', '阿玛丽莉 阿玛丽丽'],
        ['Se tu m', '你若爱我 假如你爱我', 'Pergolesi'],
        ['Già il sole dal Gange', '太阳已从恒河升起 恒河上的太阳'],
        ['Le violette', '紫罗兰', 'Scarlatti'],
        ['O cessate di piagarmi', '不要再伤害我 别再使我受苦'],
        ['Vergin, tutto amor', '圣母充满仁爱 慈爱的圣母'],
        ['Per la gloria', '我多么爱你 为了崇拜你的光荣'],
        ['Tu lo sai', '你可知道'],
        ['Star vicino', '在你身旁 靠近你'],
        ['Lasciatemi morire', '让我死亡吧 让我死去'],
        ['Danza, danza', '跳吧跳吧年轻的姑娘 跳舞吧'],
        ['Nel cor più non mi sento', '我心里不再感到青春火焰燃烧 我心中不再感到'],
        ['Tre giorni son che Nina', '妮娜 尼娜'],
        ['Sento nel core', '我心中感到'],
        ['Alma del core', '我心中的灵魂 心灵的灵魂'],
        ['Come raggio di sol', '犹如阳光照耀 像太阳的光芒'],
        ['Pietà, Signore', '上帝怜悯我 主啊怜悯我'],
        ['Ideale', '理想佳人 理想', 'Tosti'],
        ['Sogno', '梦 梦境', 'Tosti'],
        ['Non t’amo più', '我不再爱你 不再爱你', 'Tosti'],
        ["Non t'amo più", '我不再爱你 不再爱你', 'Tosti'],
        ['La serenata', '小夜曲', 'Tosti'],
        ['Malìa', '魅力 迷惑', 'Tosti'],
        ['La danza', '塔兰泰拉 那不勒斯舞曲', 'Rossini'],
        ['Erlkönig', '魔王'],
        ['Die Forelle', '鳟鱼 鳟鱼之歌'],
        ['Ständchen', '小夜曲'],
        ['Gretchen am Spinnrade', '纺车旁的玛格丽特 纺车旁的格蕾琴 纺车旁的葛丽卿'],
        ['Der Lindenbaum', '菩提树'],
        ['An die Musik', '致音乐 音乐颂'],
        ['Heidenröslein', '野玫瑰'],
        ['Wiegenlied', '摇篮曲'],
        ['Widmung', '献词 奉献'],
        ['Du bist wie eine Blume', '你好像一朵鲜花 你像一朵花'],
        ['Die Lotosblume', '莲花 荷花'],
        ['Im wunderschönen Monat Mai', '在美丽的五月 灿烂鲜艳的五月里'],
        ['Ich grolle nicht', '我不怨恨 我不抱怨'],
        ['Auf Flügeln des Gesanges', '乘着歌声的翅膀 歌之翼'],
        ['Von ewiger Liebe', '永恒的爱情 永恒的爱'],
        ['Morgen', '明晨 明天', 'Strauss'],
        ['Zueignung', '奉献 献给你', 'Strauss'],
        ['Après un rêve', '梦后 梦醒之后'],
        ['Beau soir', '美丽的黄昏 美丽的傍晚'],
        ['Clair de lune', '月光'],
        ['Mandoline', '曼陀铃'],
        ['L’invitation au voyage', '邀游 遨游 旅行邀约'],
        ["L'invitation au voyage", '邀游 遨游 旅行邀约'],
        ['Chanson triste', '悲歌 忧伤的歌'],
        ['Élégie', '悲歌 哀歌', 'Massenet'],
        ['Voi, che', '你们可知道', 'Mozart'],
    ];

    const PINYIN = Object.fromEntries((
        '丁ding 三san 东dong 中zhong 为wei 主zhu 乌wu 乐yue 乔qiao 云yun 亚ya 亢kang 亨heng 什shi 任ren 伊yi 伦lun 伯bo 伴ban 体ti 佚yi 作zuo 佩pei 保bao 健jian 儒ru 元yuan 光guang 克ke 兰lan 关guan 兵bing 兹zi 内nei 军jun 农nong 冠guan 冼xian 凯kai 切qie 刘liu 创chuang 利li 别bie 力li 加jia 努nu 劳lao 劼jie 勃bo 勇yong 勋xun 勒le 华hua 卓zhuo 南nan 博bo 卡ka 卫wei 印yin 历li 友you 发fa 古gu 可ke 吉ji 名ming 吕lv 吴wu 周zhou 咏yong 哈ha 唐tang 喜xi 嘎ga 因yin 圣sheng 在zai 坦tan 垚yao 埃ai 基ji 塔ta 塞sai 士shi 声sheng 夏xia 夔kui 多duo 大da 夫fu 奇qi 奈nai 奎kui 契qi 奥ao 妮ni 姆mu 姜jiang 威wei 娃wa 娅ya 娜na 孝xiao 孟meng 季ji 安an 宏hong 宝bao 家jia 小xiao 尔er 尼ni 居ju 山shan 峡xia 左zuo 巴ba 布bu 帅shuai 帆fan 帕pa 幡fan 平ping 庆qing 库ku 庞pang 庵an 康kang 廉lian 建jian 弓gong 弗fu 张zhang 当dang 彪biao 彼bi 律lv 徐xu 得de 德de 心xin 忠zhong 思si 恩en 恰qia 惠hui 慈ci 戈ge 成cheng 戚qi 才cai 扎zha 托tuo 拉la 振zhen 捷jie 敖ao 文wen 斯si 施shi 旭xu 昂ang 昌chang 易yi 星xing 晃huang 晓xiao 普pu 曲qu 曹cao 曼man 朗lang 木mu 本ben 朱zhu 李li 村cun 杜du 杰jie 松song 林lin 枫feng 柏bo 查cha 柴chai 科ke 秦qin 格ge 栾luan 桑sang 梅mei 棣di 森sen 楠nan 樊fan 欢huan 歌ge 武wu 殿dian 比bi 民min 永yong 汀ting 汪wang 沃wo 沛pei 治zhi 泉quan 法fa 波bo 泰tai 洛luo 洪hong 洲zhou 海hai 涅nie 温wen 滕teng 烈lie 热re 熙xi 爱ai 特te 玉yu 王wang 玛ma 珀po 珂ke 理li 琦qi 琳lin 琴qin 琼qiong 瑙nao 瑞rui 瑟se 瓦wa 生sheng 田tian 登deng 皆jie 皮pi 石shi 砚yan 祖zu 福fu 秋qiu 竹zhu 第di 米mi 索suo 约yue 纳na 维wei 绿lv 罗luo 美mei 群qun 翁weng 翕xi 翰han 耀yao 耳er 耶ye 聪cong 肖xiao 胡hu 自zi 舒shu 良liang 艾ai 芬fen 苏su 英ying 茂mao 范fan 茨ci 荣rong 莉li 莫mo 莱lai 萨sa 蒂di 蒙meng 西xi 解xie 詹zhan 让rang 许xu 诃he 诚cheng 诺nuo 谢xie 谷gu 贝bei 贺he 赖lai 赛sai 赫he 赵zhao 超chao 越yue 路lu 践jian 辛xin 辽liao 达da 进jin 迪di 道dao 邓deng 邦bang 郑zheng 郭guo 采cai 里li 金jin 鑫xin 镇zhen 镕rong 门men 阿a 陆lu 陈chen 陶tao 隆long 雄xiong 雪xue 雷lei 霍huo 青qing 韦wei 顿dun 颂song 额e 饶rao 高gao 马ma 魏wei 鲁lu 鲍bao 鹤he 黄huang 黎li 齐qi 龙long 核he 雨yu 孔kong 图tu 宾bin 冯feng 江jiang 何he 宋song 沈shen 蒋jiang 谭tan 彭peng 余yu 叶ye 方fang 尚shang 丹dan 朴piao'
    ).split(' ').map(entry => [entry[0], entry.slice(1)]));

    // Every reading of each simplified character, for titles and works: syllable followed by its characters.
    const READINGS = new Map();
    ('a啊锕阿 ai哀哎唉嗳埃嫒挨暧爱瑷癌皑矮碍艾蔼隘霭 an俺安岸庵按暗案氨胺谙铵鞍鹌黯 ang昂盎肮 ao傲凹奥媪懊敖澳熬翱螯袄遨骜鳌 ba八叭吧坝巴扒把拔捌爸疤笆罢耙芭跋钯霸靶 bai佰拜摆柏白百稗败 ban伴办半扮扳拌搬斑板版班瓣绊般钣颁 bang傍帮梆棒榜磅绑膀蚌谤邦镑 bao保包堡宝报抱暴爆胞苞薄褒豹雹饱鲍鸨龅 bei倍北卑呗备悲惫杯焙狈碑背被贝辈钡鹎 ben奔本笨苯贲锛 beng崩泵甭绷蹦迸 bi匕哔壁币庇弊彼必敝比毕毖毙滗痹碧笔筚箅臂荜蓖蔽跸逼避鄙铋闭陛鼻 bian便卞变扁笾缏编苄蝙贬辨辩辫边遍鞭 biao彪标膘表镖镳飑飙骠鳔 bie别憋瘪鳖 bin傧宾彬摈斌槟殡滨濒缤膑镔髌鬓 bing丙兵冰并柄炳病禀秉饼 bo伯剥勃博卜帛拨搏播泊波渤玻箔脖膊舶菠薄钵钹铂饽驳鹁 bu不卜哺埠布怖捕步簿补部钸 ca擦 cai彩才材猜睬菜蔡裁财踩采 can参惨惭掺残灿璨蚕餐骖黪 cang仓伧沧舱苍藏 cao操曹槽糙艹草 ce侧册厕恻测策 ceng层曾蹭 cha叉察岔差插搽查碴茬茶诧锸 chai侪差拆柴虿豺钗 chan产冁婵忏搀禅缠蒇蝉觇谄谗铲镡阐颤馋骣 chang伥倡偿厂唱场嫦尝常怅敞昌猖畅肠苌长阊鲳 chao吵嘲巢抄朝潮炒超钞 che彻扯掣撤澈砗车 chen尘忱晨榇沉碜臣衬谌谶趁辰郴陈龀 cheng乘呈城惩成承撑枨柽橙澄秤称程蛏诚逞铖骋 chi侈吃尺弛持敕斥池炽痴翅耻赤迟饬驰鸱齿 chong充冲宠崇憧虫重铳 chou丑仇俦帱惆愁抽畴瞅稠筹绸臭踌酬雠 chu储出刍初厨处搐楚橱滁畜矗础绌触蹰躇锄除雏 chuai揣 chuan串传喘川椽穿船钏 chuang创幢床怆疮窗闯 chui吹垂捶椎炊锤 chun唇春椿淳纯蠢醇鹑 chuo戳绰辍龊 ci伺刺慈次此瓷疵磁茨词赐辞雌鹚 cong丛从匆囱枞聪苁葱骢 cou凑辏 cu促簇粗醋 cuan撺窜篡蹿 cui催崔悴摧淬璀瘁粹翠脆 cun存寸村 cuo挫措搓撮磋锉错鹾 da哒嗒大打搭瘩答达鞑 dai代傣呆带待怠戴歹殆绐袋贷逮骀黛 dan丹但单弹惮担掸旦殚氮淡瘅箪耽胆蛋诞赕郸 dang党当挡档砀荡裆谠铛 dao倒刀到导岛悼捣焘盗祷稻蹈道 de得德的 deng凳灯登瞪等蹬邓镫 di低嘀地堤嫡帝底弟抵敌棣涤滴狄的笛第籴缔翟蒂觌诋谛迪递镝 dian佃典垫奠巅店惦掂殿淀滇点玷电甸癫碘钿靛颠 diao凋刁叼吊掉碉调钓铫雕鲷 die叠爹碟蝶谍跌迭鲽 ding丁叮定盯订钉铤锭顶鼎 diu丢铥 dong东侗冬冻动岽恫懂栋洞董鸫 dou兜抖斗痘窦豆逗都陡 du堵妒度杜椟毒渎渡牍犊独督睹笃肚读赌镀黩 duan断椴段短端簖缎锻 dui兑堆对怼镦队 dun吨囤墩敦炖盹盾趸蹲遁钝顿 duo剁哆垛堕多夺惰掇朵缍舵跺躲铎 e俄厄垩娥峨恶扼莪蛾讹谔轭遏鄂锇锷阏颚额饿鳄鹅鹗 ei诶 en恩 er二儿尔洱而耳贰迩铒饵鲕鸸 fa乏伐发法珐筏罚阀 fan凡反帆幡梵樊泛烦犯番矾繁翻范藩贩返钒饭 fang仿坊妨房放方纺肪芳访钫防鲂 fei匪吠啡妃废扉沸痱绯肥肺菲诽费镄非飞鲱 fen份偾分吩坟奋忿愤氛汾焚粉粪纷芬酚 feng丰冯凤奉封峰枫沣烽疯缝蜂讽逢锋风 fo佛 fou否 fu付伏佛俘俯傅凫副咐复夫妇孵富幅府弗扶抚拂敷斧服氟浮涪父甫福符绂绋缚肤腐腑腹芙蝠袱覆讣负赋赙赴辅辐釜阜附驸鲋鳆麸 ga嘎噶钆 gai丐改概溉盖该赅钙 gan尴干感擀敢杆柑橄甘秆竿绀肝赣赶 gang冈刚岗戆杠港纲缸肛钢 gao告搞槁皋睾稿篙糕缟羔膏诰锆镐高 ge个割各咯哥戈搁格歌疙纥胳葛铬镉阁隔革鸽 gei给 gen亘根跟 geng埂庚更梗绠羹耕耿赓鲠 gong供公共功宫工巩弓恭拱攻汞贡躬龚 gou勾垢够构沟狗篝缑苟觏诟购钩 gu估古咕固姑孤故毂沽箍股菇蛊诂谷辜钴锢雇顾骨鸪鹄鹘鼓 gua刮剐寡挂瓜褂诖鸹 guai乖怪拐掴 guan关冠官惯掼棺灌管罐观贯馆鳏鹳 guang光广犷逛 gui傀刽刿匦圭妫归柜桂桧瑰癸硅规诡贵跪轨闺鬼鲑鳜龟 gun棍滚绲衮辊鲧 guo呙国埚帼果椁蝈裹过郭锅 ha哈蛤铪 hai亥嗨孩害氦海还骇骸 han函含喊寒悍憨憾捍撼旱汉汗涵焊罕翰邯酣阚韩顸颔 hang夯杭绗航行颃 hao号嗥嚎壕好毫浩灏耗蚝豪貉郝颢 he何合呵和喝嗬核河涸盒禾荷菏褐诃贺赫阂阖颌鹤 hei嘿黑 hen很恨狠痕 heng亨哼恒横衡 hong哄宏弘洪烘红荭虹讧轰闳鸿黉 hou侯候厚后吼喉猴鲎 hu乎互呼唬壶弧忽惚户护沪浒湖狐琥瑚糊胡葫虎蝴鹕 hua划化华哗桦滑猾画花话铧骅 huai坏徊怀槐淮 huan唤奂宦幻患换桓欢涣焕环痪缓缳豢还锾鲩 huang凰幌恍惶慌晃煌璜皇磺簧荒蝗谎鳇黄 hui会卉哕回徽恢悔惠慧挥晖晦毁汇浍灰烩珲秽绘缋荟蛔讳诙诲贿辉隳 hun婚昏浑混荤诨阍馄魂 huo伙嚯惑或活火祸获豁货钬镬霍 ji伎冀几击剂即及叽吉哜圾基妓姬嫉季寂寄己忌急悸技挤既机极棘汲济激玑畸疾矶祭积稽箕籍级纪继绩缉羁肌脊荠蓟藉虮觊计讥记诘跻辑迹际集霁饥骥髻鲚鲫鸡齑 jia价佳假加嘉夹嫁家架枷浃甲稼茄荚蛱贾迦郏钾铗镓颊驾 jian件俭健兼减剑剪坚奸尖建戋戬拣捡柬检歼涧渐溅煎监睑硷碱笕笺简箭缄缣肩舰艰茧荐见谏贱践鉴键间鞯饯鲣鹣 jiang僵匠奖姜将强桨江浆疆绛缰蒋讲酱降 jiao交侥剿叫娇峤挢搅教校椒浇焦狡皎矫礁窖绞缴胶脚蕉觉角轿较郊酵铰饺骄鲛鹪 jie介借劫劼姐届戒截捷接揭杰桀洁界疖疥皆睫秸竭结节芥藉街解讦诫阶颉鲒 jin仅今劲卺尽巾斤晋津浸烬矜禁筋紧缙荩襟觐谨赆近进金锦靳馑 jing井京兢净刭境弪径惊憬敬景晶泾痉睛竞竟粳精经胫茎荆警迳镜靓靖静颈鲸 jiong炯窘 jiu久九厩咎就揪救旧柩灸玖疚究纠臼舅酒阄韭鸠鹫 ju举俱具剧句咀局居屦巨惧拒拘据桔榉沮炬狙疽矩窭聚菊讵距踞钜锔锯雎鞠飓驹龃 juan倦卷娟捐眷绢锩镌隽鹃 jue倔决嚼抉掘撅攫爵珏绝觉角诀谲 jun俊军君均峻浚皲竣菌郡钧骏 ka卡咖喀 kai凯剀垲开忾恺慨揩楷铠锴 kan刊勘坎堪槛看瞰砍龛 kang亢康慷扛抗炕糠钪闶 kao拷烤考铐靠 ke克刻可咳坷壳客恪柯棵渴珂磕科缂苛课轲钶锞颏颗骒 ken啃垦恳肯龈 keng吭坑铿 kong孔恐控空 kou口叩寇扣抠 ku哭喾库枯窟苦裤酷骷 kua垮夸挎胯跨 kuai侩哙块快狯筷脍郐 kuan宽款髋 kuang况匡圹旷框狂眶矿筐纩诓诳贶邝 kui亏匮夔奎岿愦愧溃盔窥篑聩葵蒉馈魁 kun困坤捆昆锟阃鲲 kuo廓扩括阔 la剌啦喇垃拉腊落蜡辣 lai崃徕来涞濑癞睐籁莱赉赖铼 lan兰婪岚懒拦揽斓栏榄滥澜烂篮缆蓝褴览谰镧阑 lang廊朗榔浪狼琅郎锒阆 lao佬劳唠姥崂捞涝潦烙牢痨老酪铑铹 le乐了仂勒肋鳓 lei儡勒垒擂泪磊类累缧蕾诔镭雷 leng冷棱楞 li丽例俐俪傈利力励历厉厘吏呖哩坜李枥栎栗梨沥漓犁狸理璃疠痢砺砾礼离立篱粒粝缡苈荔莅莉蓠蛎跞轹逦郦里锂隶雳骊鲡鲤鳢鹂黎 lia俩 lian奁帘廉怜恋敛殓涟潋炼琏练联脸莲蔹裢裣连链镰鲢 liang两亮凉晾梁粮粱良谅辆量魉 liao了僚嘹寥廖撂撩料燎疗缭聊辽钌镣鹩 lie冽列劣烈猎裂 lin临凛吝廪拎林檩淋琳磷蔺赁躏辚邻霖鳞 ling令伶凌另岭棂灵玲绫羚聆菱铃陵零领鲮龄 liu六刘柳榴流浏溜琉留瘤硫绺镏馏骝鹨 long咙垄拢栊泷珑砻窿笼聋胧茏陇隆龙 lou偻喽娄嵝搂楼漏瘘篓耧蒌蝼镂陋露髅 lu卢卤噜垆庐录戮掳撸栌橹氇泸渌潞炉碌禄绿胪舻芦虏赂路轳辂辘陆露颅鲁鲈鸬鹭鹿麓 luan乱卵娈孪峦挛栾滦脔銮鸾 lun仑伦囵抡沦纶论轮 luo啰椤泺洛猡箩络罗脶荦萝落螺裸逻锣镙骆骡 lv侣吕屡履律旅榈氯滤率绿缕虑褛铝闾驴 lve掠略锊 ma吗唛嘛妈嬷杩玛码蚂马骂麻 mai买劢卖埋脉迈麦 man埋幔慢曼满漫瞒缦蔓蛮谩镘颟馒鳗 mang忙氓盲芒茫莽 mao冒卯帽毛猫矛茂茅貌贸铆锚 me么 mei妹媒媚寐嵋昧枚梅每没煤玫眉美莓酶镁霉魅 men们懑扪焖钔门闷 meng孟朦梦檬猛盟萌蒙蜢锰 mi咪密幂弥泌猕眯祢秘米糜芈蜜觅谜谧迷醚靡 mian免冕勉娩棉渑眠绵缅腼面 miao妙庙描渺瞄秒缈苗藐 mie灭蔑 min悯抿敏民皿缗闵闽黾 ming冥名命明螟铭鸣 miu谬 mo墨寞抹摩摸摹末模殁没沫漠磨膜茉莫蓦蘑谟镆陌馍魔默 mou哞某牟眸缪谋 mu亩募墓姆幕慕拇暮木母牡牧目睦穆钼 n嗯 na呐哪娜拿纳那钠 nai乃奈奶氖耐 nan南楠男难 nang囊 nao恼挠淖瑙脑蛲铙闹 ne呢讷 nei内馁 nen嫩 neng能 ni你倪匿妮尼拟昵泥溺腻逆铌霓鲵 nian年念拈捻撵碾蔫辇辗鲶 niang娘酿 niao尿茑袅鸟 nie啮嗫孽捏涅聂蘖蹑镊镍陧颞 nin您 ning凝咛宁拧柠泞狞聍 niu扭牛纽钮 nong侬农哝弄浓脓 nu努奴怒驽 nuan暖 nuo傩懦挪糯诺 nv女钕 nve疟虐 o哦喔噢 ou偶呕怄欧殴沤瓯藕讴鸥 pa啪帕怕爬琶趴 pai徘拍排派湃牌 pan判叛拚攀潘畔盘盼磐蹒 pang乓庞旁耪胖 pao刨咆抛泡炮疱袍跑 pei佩呸培沛胚裴赔辔配陪 pen喷盆 peng彭抨捧朋棚澎烹砰硼碰篷膨蓬鹏 pi僻劈匹啤坯屁批披毗琵疲痞皮砒纰罴脾譬辟铍霹 pian偏片篇翩谝骈骗 piao朴漂瓢票缥飘骠 pie撇瞥 pin品嫔拼聘贫频颦 ping乒凭坪屏平瓶苹萍评 po坡婆泊泼珀破粕迫钋颇魄 pou剖 pu仆圃埔扑普曝朴浦瀑脯莆菩葡蒲谱铺镤镨 qi七乞企其凄启器奇契妻岂崎弃憩戚旗期柒栖桤棋欺歧气汽沏泣漆琦琪畦砌碛祁祈绮脐蕲蛴讫起迄颀骐骑鳍齐 qia恰掐洽 qian仟佥倩前千堑嵌悭扦椠欠歉浅潜牵签缱茜虔谦谴迁遣钎钤钱钳铅骞黔 qiang呛墙嫱强戗抢枪樯炝羌羟腔蔷襁跄锖锵镪 qiao乔侨俏峭巧悄憔撬敲桥橇瞧硗窍缲翘荞诮谯跷锹鞘 qie且切怯惬窃箧锲 qin亲侵勤寝揿擒沁琴禽秦芹钦锓 qing倾卿庆情擎晴氢氰清请轻青顷鲭 qiong琼穷穹筇茕 qiu丘囚巯求泅球秋赇邱酋鳅 qu区去取娶屈岖曲渠蛆觑诎趋趣躯阒驱鸲龋 quan全券劝圈拳权泉犬痊绻蜷诠辁醛铨颧鬈 que却悫榷炔瘸确缺阕阙雀鹊 qun群裙 ran冉染然燃 rang嚷壤攘瓤让 rao娆扰桡绕荛饶 re惹热 ren人仁任刃壬妊忍纫认轫韧饪 reng仍扔 ri日 rong冗容嵘戎溶熔绒茸荣蓉蝾融镕 rou揉柔肉 ru乳儒入如孺汝缛茹蠕褥辱铷 ruan软阮 rui瑞蕊锐 run润闰 ruo弱若 sa撒洒萨飒 sai塞腮赛鳃 san三伞叁散毵糁 sang丧嗓桑颡 sao嫂扫搔缫骚 se啬涩瑟穑色铯 sen森 seng僧 sha傻刹厦啥杀沙煞砂纱莎铩鲨 shai晒筛酾 shan删善姗山扇擅杉汕煽珊缮膳苫衫讪赡钐闪陕骟鳝 shang上伤商垧墒尚晌殇裳觞赏 shao勺哨少捎梢烧稍绍芍邵韶 she厍奢射慑摄涉滠畲社舌舍蛇设赊赦 shei谁 shen什伸呻娠婶审慎沈深渖渗甚申砷神绅肾诜谂身 sheng剩升圣声牲生甥盛省笙绳胜 shi世事仕似使侍势匙十史嗜噬埘士失始实室尸屎市师式弑恃拭拾施时是柿氏湿狮矢石示莳虱蚀视誓识试诗谥贳轼适逝释铈食饰驶鲥 shou兽受售守寿手授收狩瘦绶首 shu书叔墅孰属庶恕戍抒摅数暑曙术束枢树梳殊淑漱熟疏竖纾署舒蔬薯蜀赎输述黍鼠 shua刷耍 shuai帅摔率甩蟀衰 shuan拴栓闩 shuang双爽霜 shui水睡税谁 shun吮瞬舜顺 shuo朔烁硕说铄 si丝似厮司嗣嘶四寺巳思撕斯死私缌肆蛳锶饲驷鸶 song宋怂松耸讼诵送颂 sou嗽搜擞艘薮锼飕馊 su俗僳塑宿溯稣粟素肃苏诉谡速酥 suan算蒜酸 sui岁碎祟穗绥虽谇遂隋随隧髓 sun孙损狲笋荪隼 suo唆唢所梭琐睃索缩蓑锁 ta他塌塔她它挞榻獭踏蹋铊闼鳎 tai台太态抬汰泰胎苔酞钛鲐 tan叹坍坛坦弹探摊昙檀毯滩潭炭痰瘫碳袒谈谭贪钽锬 tang倘傥唐堂塘搪棠汤淌烫糖膛趟躺铴镗饧 tao套掏桃涛淘滔绦萄讨逃陶韬 te忒特铽 teng滕疼腾藤誊 ti体倜剃剔啼嚏屉惕提替梯涕绨缇荑踢蹄锑题鹈 tian填天恬添甜田腆舔阗 tiao挑条眺粜调跳迢鲦龆 tie帖贴铁 ting亭停厅听庭廷挺汀烃艇霆 tong同彤恸捅桐桶痛瞳童筒统通酮铜 tou偷头投透钭 tu兔凸吐图土屠徒涂秃突途钍 tuan团抟湍 tui推腿蜕褪退颓 tun吞屯臀豚饨 tuo唾妥托拓拖椭箨脱陀驮驼鸵鼍 wa哇娃娲挖洼瓦腽蛙袜 wai外歪 wan万丸婉完宛弯惋挽晚湾烷玩皖碗纨绾腕蔓蜿豌顽 wang亡妄往忘惘旺望枉汪王网辋 wei为伟伪位偎卫危味唯喂围委威尉尾巍帏微惟慰未桅沩涠渭潍炜玮畏纬维胃苇萎蔚薇诿谓违闱韦韪魏鲔 wen吻文温瘟稳紊纹蚊问闻阌 weng嗡瓮翁 wo卧我挝握斡沃涡窝莴蜗龌 wu乌五伍侮务勿午吴吾呒呜圬坞妩屋巫庑怃悟戊捂无晤梧武毋污物舞芜诬误邬钨雾骛鹉鹜 xi习吸喜嘻夕媳嬉希席徙息悉惜戏昔晰曦析檄汐洗溪烯熄熙牺犀玺矽硒稀系细翕膝蜥蟋袭西觋铣锡阋隙饩 xia下侠匣吓夏峡暇狭瑕瞎硖虾辖遐霞 xian仙先冼县咸娴嫌宪岘弦掀显涎猃献现痫祆籼纤线羡腺舷苋莶藓蚬衔贤跹锨闲限险陷馅鲜鹇 xiang乡享像厢向响巷想橡湘相祥箱缃翔芗襄详象镶降项飨饷香骧 xiao哓哮啸嚣孝宵小效晓枭校消淆潇硝笑筱箫绡肖萧销霄骁 xie些亵写协卸屑懈挟携撷斜械楔歇泄泻绁缬胁蝎蟹谐谢邪鞋 xin信心忻新欣芯薪衅辛鑫锌馨 xing兴刑型姓幸形性惺星杏猩腥荥行邢醒陉 xiong兄凶匈汹熊胸雄 xiu休修嗅朽秀绣羞臭袖锈馐鸺 xu勖叙吁嘘墟婿序徐恤戌旭絮绪续蓄虚许诩酗需须顼 xuan喧宣悬旋玄癣眩绚萱谖轩选铉镟 xue削学泶穴薛血谑雪靴鳕 xun勋埙寻巡循旬殉汛浔熏荨训讯询迅逊醺驯鲟 ya丫亚压呀哑垭娅崖押桠氩涯牙芽蚜衙讶轧雅鸦鸭 yan严俨兖厌厣咽唁堰奄宴岩延彦恹掩檐沿淹演炎烟焉焰燕盐眼研砚筵腌艳蜒衍言谚谳赝酽闫阉阎雁颜餍验魇鼹 yang仰佯养央扬杨样殃氧洋漾炀疡痒秧羊阳鸯 yao咬垚夭妖姚尧摇瑶窑耀肴腰舀药要谣轺遥邀钥鳐鹞 ye业也冶叶咽噎夜掖晔曳椰液烨爷耶腋谒邺野靥页 yi一义乙亦亿以仪伊佚依倚医呓壹夷姨宜屹峄已异彝役忆怿意抑揖易椅毅沂溢疑疫瘗益矣移绎缢翌翳翼肄胰臆舣艺蚁蜴衣裔议译诒诣谊贻轶迤逸遗邑钇铱镒镱颐饴驿 yin印吟因垠姻寅尹引殷淫瘾茵荫铟银阴隐音饮 ying嘤婴应影撄映樱滢潆璎瘿盈硬缨罂英茔荧莹莺萤营萦蓥蝇赢迎颍颖鹦鹰 yo哟唷 yong佣勇咏庸恿慵拥永泳涌用痈臃蛹踊镛雍 you优佑又友右尤幼幽忧悠有油游犹由莸诱邮酉釉铀铕鱿鼬 yu与予于伛余俞俣喻域妪娱宇寓屿峪嵛御愈愉愚榆欤欲浴淤渔渝狱玉盂禹纡羽育舆芋蓣虞裕觎誉语谀谕豫迂逾遇郁钰阈隅雨预饫驭鱼鹆鹬龉 yuan元冤原员园圆垣怨愿援橼渊源猿缘苑袁辕远院鸢鸳鼋 yue乐岳悦曰月粤约越跃钺阅龠 yun云允匀孕恽愠晕殒氲纭耘芸蕴运郓郧酝陨韫韵 za匝咋杂砸 zai仔再哉在宰栽灾载 zan咱攒暂瓒赞趱錾 zang脏葬藏赃驵 zao凿噪早枣澡灶燥皂糟藻蚤躁造遭 ze仄则啧帻择泽箦责赜 zei贼 zen怎谮 zeng增憎曾缯赠 zha乍喳扎柞栅楂榨渣炸眨蚱诈铡闸 zhai债宅寨摘斋窄 zhan占展崭战斩栈毡沾湛盏瞻站粘绽蘸詹谵 zhang丈仗帐张彰掌杖樟涨漳瘴章胀账长障 zhao兆召找招昭朝沼照爪着罩肇诏赵钊 zhe哲折浙着者蔗蛰褶谪辄辙这遮锗鹧 zhen侦帧振斟枕桢榛浈珍甄疹真砧祯箴缜臻诊贞赈轸针镇阵震鸩 zheng争峥征怔拯挣政整正狰症睁筝蒸证诤郑钲铮 zhi之侄值制只吱址峙帜志执指挚掷支旨智枝栀栉植止殖汁治滞炙痔直知秩稚窒絷纸织置职肢脂至致芝蜘觯质贽趾跖踬踯轵轾骘鸷 zhong中仲众忠盅种终肿衷重钟 zhou周咒宙州帚昼洲皱粥纣绉肘胄舟诌轴骤 zhu主伫住侏助嘱拄朱柱株槠注烛煮猪珠瞩祝竹筑苎蛀蛛诛诸贮逐铢铸驻 zhua抓 zhuai拽 zhuan专传啭撰砖篆赚转颛馔 zhuang壮妆庄撞桩状装 zhui坠缀缒赘追锥骓 zhun准谆 zhuo卓啄拙捉桌浊灼着茁诼酌镯 zi兹咨姊姿子字孜淄渍滋滓眦籽紫缁自谘赀资辎锱鲻龇 zong偬宗总棕纵综踪鬃 zou奏揍诹走邹驺鲰 zu卒族祖租组诅足镞阻 zuan攥纂缵躜钻 zui嘴最罪醉 zun尊遵鳟 zuo佐作做坐左座昨琢'
    ).split(' ').forEach(entry => {
        const syllable = entry.match(/^[a-z]+/)[0];
        for (const character of entry.slice(syllable.length)) READINGS.set(character, [...(READINGS.get(character) || []), foldUmlaut(syllable)]);
    });
    // ü is typed as v or u: lv and lu are the same query.
    function foldUmlaut(text) { return text.replace(/([ln])v/g, '$1u'); }

    // Does the typed pinyin spell the beginning of this Chinese name, ending on a whole character?
    function pinyinStarts(name, typed) {
        const query = foldUmlaut(typed);
        const follow = (index, used) => {
            if (used === query.length) return index >= 2;
            return (READINGS.get(name[index]) || []).some(reading => query.startsWith(reading, used) && follow(index + 1, used + reading.length));
        };
        return follow(0, 0);
    }

    function soundsAlike(a, b) {
        return a.length === b.length && [...a].every((character, index) => character === b[index] ||
            (READINGS.get(character) || []).some(reading => (READINGS.get(b[index]) || []).includes(reading)));
    }

    const names = new Map();
    // Whole names and surnames only: 「bote」 must keep finding Der Bote, not every 舒伯特 song.
    function pinyinFor(text) {
        const key = String(text || '');
        if (names.has(key)) return names.get(key);
        const result = new Set();
        for (const part of key.split(/[^\p{Script=Han}·\-\s]+/u)) {
            const syllables = part.split(/[·\-\s]+/).map(piece => [...piece].map(char => PINYIN[char] || READINGS.get(char)?.[0])).filter(list => list.length);
            if (!syllables.length || syllables.some(list => list.includes(undefined))) continue;
            for (const list of [...syllables, syllables.flat()]) {
                if (list.length < 2) continue;
                const joined = list.join('');
                result.add(joined);
                if (joined.includes('lv')) result.add(joined.replace(/lv/g, 'lu'));
            }
        }
        names.set(key, result);
        return result;
    }

    // Chinese names shown before the December 2026 review; people may still search for them.
    const FORMER = new Map(`
9e18376f 我像麻雀一样快乐
7d8c484a 保持沉默
5b881aaf 为你的歌声
10083b4c 野蛮人，不，没有你
73f5df39 残忍的人，没有你
70d32028 被阿维尔诺女神笼罩
0b809785 哦，命运的无情主宰
b30f9183 我时而呻吟，时而颤抖
e349346b 永别了，欢乐已逝
7cb637b8 残忍，不，你冷酷的心永不会
e4a117cd 光辉的造光者！
ac7a926b 我命运的必然
94d0bbb2 伊菲革涅亚，唉！你已让人太过了解
942a275c 人民向我致敬的誓言
b56600a7 哦，你，最可爱的对象
3f32b163 我多么爱看这谄媚的致敬
34b1f877 他的额头被胜利之手加冕
a0a43788 活下去，活下去，为了我的兄弟俄瑞斯忒斯
064011dc 一幅画像，唉！太过珍爱
98524a93 在这动人的事物中
5bf12edd 不祥的预感，我胆怯的灵魂
63e6b62e 伟大灵魂的神性！
3b07bf1c 这些动人的遗憾对我心多么有魅力
57691d0c 什么！你总是对我的愿望如此固执？
fcc4c13c 噢，你延长了我的生命
dda12416 我曾描绘战斗的恐怖
508651f4 虔诚的人们
147dd3d4 我如此寻找我的爱人
0f151d3c 我为我心爱的人如此哭泣
250ba618 爱神，请收敛你的目光
661e4b75 你们会成为暴君
bb601153 爱神，请归还我的灵魂
beb07674 与命运为敌！
c46c5b90 我失去了我的欧律狄刻
b268fd74 何等新的天空装点此地？
0fe63bfa 臣服于寂静
48d662fe 哦，我甜蜜的渴望
945b52df 来自他金色星辰的温柔鸽子 帕里德与埃莱娜
3bc6b2b7 你的命运在欺骗你 帕里德与埃莱娜
25b67efe 被点燃的天才
9adc2154 太阳黯淡，星辰无光
c353befa 来吧，晴朗的时光
5b2ff7c9 你们，我的生命
a9c07893 父亲，你听不见我内心的声音
dca1e7a1 但愿我还能看见
a860a48d 自然万物皆空
b19cd9b9 啊！不，不，这个名字
cdf41770 噢！灵魂多么甜蜜
0196faae 宛如纯真少女…无人能及
00d4c086 自那日她失踪后…啊！在欢乐的日子里
7414fcf8 自那纯真之日
7c411011 你相信我在沉睡吗，哦，迷人的
b5a9582f 我不愿再忍受屈辱与荣辱…死亡，死亡，侮辱已太多
834b72ec 莫为这歌声心绪难平
a2004606 噢，大地上的上帝
8d877648 祖国敬爱的太阳
02ceb0fa 士兵，我梦见了胜利
44d4cada 我祖先崇拜的土地
aba508a3 多么亲切
f03d8d49 宽恕宽恕我的父亲
d52aed84 缺席者
43399dea 为何哭泣，宝石
122e8ae8 一座祭坛，一条绷带
bba5a37b 耳边响起一个声音
af14f739 你为何流泪
bf329aae 你美丽形象的魅力
63ba747b 听我的爱人 计划疯子
b6210dd0 美好的事物，亲爱的朋友 夜半钟声
f034defb 斟吧，斟吧，愿风消散 夜半钟声
d63af6a7 刚拥抱，她已来到
fdd0ed1e 在那受敬重的圣柜中
19ec87b0 你无故将我抛弃
668132b4 父亲的影子
a4b0f9a1 在羽毛中安眠
26b210e2 此刻伊梅内将我们相连
e7b1e001 我愿你沉默
c3bf7714 看那当芦荟
2c3a6d7c 为子泣血的母亲
d9e95fb1 在你无情的双眸上
ca32b1b5 俊美的帕里斯
62cacd8b 请听，我已是自由身
59fba063 多么美丽，多么珍贵
349c0917 一滴隐秘的泪
e910426a 罗马之魂！……那时我沉默，我离弃……若心已属他人
050fe30c 进入马戏团
9874247b 纯洁的天使（高贵的精神）
e995cdbd 是，你的声音激励着我（是的，仅你一声叹息）
cb2b684a 金色光芒（甜蜜的微风，第二首）
84555264 啊！朋友们，这是多么欢乐的日子！…为我的灵魂
3a0a06eb 少女们，请进
04f629b1 如此伟大的诺言会实现吗
66622bd9 你以为我女儿会怎样 剧院之益与剧院之弊
c6930b30 若对人们如此不公
dfcc9add 露琪亚所在房间
df3b5c56 他那甜蜜的声音以嗓音击中了我
ec2a8b5c 怜悯归于他
b1fa48c3 卑微的渔夫
68d9090f 恨我，啊，恨我
b6ca5af4 在里米尼的致命一天
56aa48d2 是的，来自忏悔的修道院
48f284fa 全胜或死亡，哦上帝！... 在两座坟墓两个幽灵之间
85f0475b 若你为痛苦而悸动
598300ae 或许命运，可曾知晓
ae1fd655 献身于火焰
0ddd4ed7 为何流下甜蜜的泪水... 为何因愚蠢的狂喜
c62375af 你那美丽容颜的影像……不，那刀剑并非无情
af396eb7 负心人，你竟在她身边
f948e7af 啊！莫颤抖
687ab074 我曾在她美妙的诗歌中聆听
3067699d 我甘居托尔夸托之后
012e9b39 刮起一阵不祥的暴风雨/起了一阵不祥的飓风
c21c720d 听那复仇女神的蛇在嘶鸣/复仇女神的嘶鸣
d796d36e 在牢笼中
6c0b9d3d 在那快乐的地方
92bb717f 在那孤独的远方
3245f016 重返幸福
ff312c63 你，你小小的神明
350a020c 啊，曼侬，你背叛了我
036dbcff 在那柔软的锦缎中
00ed9c7b 温柔的，我的主人
5e5db039 叹息之歌
cb6d871f 你可知道我们的茅屋
2fe91669 在爱情甜蜜的驱使下
3d50499e 战斗在微笑的姐妹中
d0e4c003 为何你初次相见... 此刻莫要离我而去
046408d1 静止吧
100e66fe 天边升起一轮朝阳
4cc95a4f 啊，归还我亲爱的丈夫
eb05f678 朦胧的幻影
3dfa3247 亡者居所
0709880c 我的血脉，帕拉斯所赐
ebd0979d 千怒之声
b6aa7679 我心中有个重担
03a7b327 请容爱神稍作喘息
2cc80f62 我的主人是位男子汉 贼遇贼 谩藏诲盗
2abf9550 谁能找到正道，米尔的深处
8c8fec98 啊，但愿如此
034703e9 我愿它缄默
2518bbd1 我的复仇已准备就绪
67af234b 袜带与袜针
0aacf32e 最英勇的战士
69765213 我的恩典
1f87c556 天啊，我该说什么！
d7dcca60 那灵魂之窗
1df2d6dd 若为你们我重返亲爱的人们
52e26a52 英勇的召唤
503807ef 莫惧卑贱之爱
91e8c900 请你们升起
c767fdf7 我终得爱？谁人不爱？
b487a5af 啊，为何我毫无感觉
f44fa9a0 杨柳树下
99506d60 柳树下 剧院之益与剧院之弊
e3ec4cef 美妙歌声随风荡漾
07cfe67e 啊，我灵魂中的主
013697b1 最不幸的罪恶灵魂
6f42c542 宁静的居所…可爱的目标
c61a7795 梦中的欢愉
fe696602 你是你作品的延续
0496dabb 我心灵多么甜蜜
aa947d77 我心中充满激情
f470d5c2 不，死亡并非如此
f7021b6b 天啊！……啊！我徒然试图标记
3798baa5 仁慈的天空，慈悲的天空
f4141fb6 让我独自哭泣
721de9f0 诽谤，我的主人
ec1bcaac 渴望知道
6c4af132 确实是他错了，是真的
cf833014 可憎的对手…祭司们已聚集
8760d2ef 啊，我亲爱的祖国
bf623320 凯旋归来！
66f2cf2d 古斯曼在脆弱的小船上
50c099d5 啊！来自永恒的天庭
036d3b96 在野蛮人手中的埃拉
921d2de4 唯有爱是我们的卡洛
a89383ed 在美丽的花园里
0f2e249d 啊，残酷的命运
1aa51d94 不幸啊！..你曾相信
78a918b9 我蔑视一切埃尔纳尼
459e0096 随我来吧，银币与玫瑰
251f34d8 天穹紧逼我现身
8e162a1f 我就是弗兰科
10f7ba64 致最忠实的朋友
64c39a3c 老父今有女慰望
ac62e31d 这就是那邪恶的奖赏……那致命的青铜
88b62c7b 倘若祈祷是徒劳……不，上帝行事无偏私
b1e5f762 她生命之灯
ea08b04a 我仿佛从欢乐的宴会起身
bca767ff 你来到我卡尔洛的身旁
7e443017 未知的三月如今将成
4b89ac73 致敬，阿拉！全然如此
bf4d2d20 啊，我亲爱的……从那可怕的柴堆
423585ad 尘世荒漠
ed73e056 双生之子
f67354da 那沉醉，至高的幸福
8ad432ad 死！多么可怕！……我命运中注定的骨灰瓮
7218769f 背叛吧，背叛吧，哦，不忠的人
33106d75 逃离，高贵的幽灵
0c98b895 那么，都来吧
5d4faab9 我也曾一度绽放……我已登上黄金宝座
01b873aa 你在我唇上
5a974838 是那夜晚
cfb7070d 向你飞升，仁慈的上帝
734ebc93 啊，从永恒的天座
3e786056 笑对人生
25e9daf4 你若是忠诚
ab6c5bcd 大地回旋
9743ea1f 母亲对我意味着什么，父亲对我意味着什么
26c60d99 母亲对我意味着什么，父亲对我意味着什么
fda1f120 我不擅长忧郁的伤感（奥尔加的咏叹调）
133b1e1f 你们去了哪里（连斯基的咏叹调）
07be02a2 爱情对每个年龄都屈服（格雷明公爵的咏叹调）
21daea07 难道那就是那个塔蒂亚娜吗（奥涅金的小咏叹调）
dc3548d4 没有温柔魅力的叛逆之美
cdfda381 我们的生活不需要死去
9b72bd70 我爱你（王子的咏叹调/耶列茨基公爵的咏叹调）
86a5d026 在天空中燃尽
5d8f68d5 灵魂在祈祷，心在破碎
d733d6a6 爱着、恨着、希望着、恐惧着/哈莱金的咏叹调
c56bdd8d 年轻的子民们，向前来吧
ae32f37b 如初之时（埃尔达的警告）
dc0a7f2b 你难道不想要那一天
d4a8d0a6 每位大师之歌的酒吧
2df8976a 鞋匠与诗人
19cd670f 我不能再叫弗里德蒙德
4429868d 春之歌/冬日风暴已消逝在美妙的五月里
de5878ba 渎神的天神！
847178de 向你们倾诉，我的哀怨
36469b86 不！让他蒙着面纱
c021f639 我等你到地老天荒
54edf5cd 全能的天父（里恩齐的祈祷）
f3d0510e 如嬉戏的孩童
6ee7095f 我曾长久漂泊（齐格弗里德牧歌）
5b6ca770 全能的贞女
24ec3e5f 当你以勇敢之歌向我们走来
25a10cfe 你，可爱的殿堂
e23e993d 赞歌响彻天际！
5f231b62 她那迷人的微笑
599b0889 原谅，原谅
4b6c28a8 人们已经睡了；阿列科小咏叹调
bf3af9b7 倘若我如此（啊，亲爱的，我们本可一同成长）
32cf1c2d 坚如磐石/心如磐石/心若磐石
0341446a 如磐石般坚定不移
15ef9368 我们女人总是这样做
e77b39fb 啊，我多么痛苦
e4af27a6 以温柔与谄媚
8aa29379 摩尔姑娘被囚在摩尔国
6ce0ea52 你的魔力声音多么强烈
d277e262 在何处...那颗忘恩负义的心背叛了我
a56f2123 奥雷斯特与阿贾克斯
5d21ff59 我胸中翻腾着另一片海洋（带花腔/跑花）
4dbfe108 是什么扰乱了我的理智……我胸中翻腾着另一片海洋
8f6f6917 我心中感受到你们
5a6afd4e 我将在周围看到
0b2b94c9 若众星能环绕王座
5c30eadf 若非泪水
daefd25f 悔悟已迟
fc96aed5 回到提图斯身边
682e19d8 "苏珊娜还不来！... 美好时光何处寻"
73f8aca2 你们已经赢了官司……难道让我眼睁睁看着你们得意
15fd189c 在那青春年少时
71fc2059 不知道我干了什么
20c46c94 温柔地安息，你曾闯入我的生命
e4e7ce8c 美酒驱散悲伤（饮酒歌）
29c80ad0 帕里德与埃莱娜
57fdcc71 贼遇贼 谩藏诲盗
8efa56ac 帕里德与埃莱娜
f8a413d3 帕里德与埃莱娜
890181a4 帕里德与埃莱娜
5be95511 帕里德与埃莱娜
39e49c0e 帕里德与埃莱娜
721e0cfa 帕里德与埃莱娜
61d279f5 帕里德与埃莱娜
5d7f039a 帕里德与埃莱娜
0dc836e0 剧院之益与剧院之弊
d729b69a 剧院之益与剧院之弊
5e32a687 计划疯子
4f0bc1a8 贾尼·迪·卡莱斯
7409a6cb 贼遇贼 谩藏诲盗
00b754ac 贼遇贼 谩藏诲盗
`.trim().split('\n').map(line => [line.slice(0, 8), line.slice(9)]));

    // Traditional characters and the simplified ones they are searched as, position by position.
    const TRADITIONAL = '丟並乾亂亙亞伋伕佇佈佔佪併來侖侶侷俁係俠倀倆倉個們倖倣倫偉側偵偺偽傑傖傘備傢傭傯傳傴債傷傾僂僅僇僉僑僕僥僨僱價儀儂億儅儈儉儐儔儕儘償優儲儷儸儺儻儼兇兌兒兗內兩冊冑冪凈凍凜凱別刪剄則剋剎剛剝剮剴創剷劃劇劉劊劌劍劑劻勁動勗務勛勝勞勢勣勦勱勵勸勻匭匯匱區協卹卻厙厭厲厴參叢吋吳吶呂呎咼員唄唸問啞啟啣喚喪喫喬單喲嗆嗇嗎嗚嗩嗶嘆嘍嘔嘖嘗嘜嘩嘮嘯嘰嘵嘸噁噓噠噥噦噯噲噴噸噹嚀嚇嚌嚕嚙嚥嚦嚨嚮嚳嚴嚶囀囁囂囅囈囉囌囑囪圇國圍園圓圖團坰埡執堅堊堝堯報場堿塊塋塏塒塗塢塤塵塹墊墑墜墮墳墻墾壇壎壓壘壙壚壞壟壢壩壯壺壽夠夢夾奐奧奩奪奮妝妳姍姦姪娛婁婦婭媧媯媼媽嫗嫵嫻嬈嬋嬌嬙嬝嬡嬤嬪嬰嬸孃孌孫學孿宮寢實寧審寫寬寵寶將專尋對導尷屆屜屝屢層屨屬岡岧峴島峽崍崗崙崠崢崳嵐嵒嶁嶄嶇嶗嶠嶧嶸嶺嶼嶽巋巑巒巔巖巰巹帥師帳帶幀幃幗幘幟幣幫幬幹幾庂庫廁廂廄廈廚廝廟廠廡廢廣廩廬廱廳弒弔弳張強彆彈彊彌彎彙彥彫彷彿後徑從徠復徬徵徹恆恥悅悵悶悽惡惱惲惻愛愜愨愴愷愾慄慇態慍慘慚慟慣慪慫慮慳慶慼憂憊憐憑憒憚憤憫憮憲憶懇應懌懍懞懟懣懨懲懶懷懸懺懼懾戀戇戉戔戧戩戰戲戶扐扠扢扺抃抆抎抴拋挶挾捨捫捲掃掄掙掛採揀揚換揮揹搆損搖搗搟搶摑摜摟摯摳摶摻撈撐撓撚撟撢撣撥撫撲撳撻撾撿擁擄擇擊擋擔據擠擣擬擯擰擱擲擴擷擺擻擼擾攄攆攏攔攖攙攛攜攝攢攣攤攪攬攷敗敘敵數斂斃斕斬斷於旂昇時晉晝晞暈暉暘暢暫暱暸曄曆曇曉曖曠曬書會朧札朮杇東枙枴柵桿梔條梟棄棖棗棟棧棲椏楊楓楨業極榦榪榮榿槃構槍槓槧槨槳樁樂樅樑樓標樞樣樸樹樺橈橋機橢橫檁檉檔檜檢檣檯檳檸檻櫃櫓櫚櫛櫝櫞櫟櫥櫧櫨櫪櫬櫳櫸櫺櫻欄權欏欒欖欞欽歎歐歟歡歲歷歸歿殘殞殤殫殮殯殲殺殼毀毆毌毬毿氈氌氣氫氬氳氾汍汎汙決沒沖況洩洶浬浹涇涼淒淚淥淨淪淵淶淺渙減渦測渾湊湞湧湯溈準溝溫溼滄滅滌滎滬滯滲滷滸滾滿漁漚漢漣漬漲漸漿潁潑潔潛潟潤潯潰潷潿澀澆澇澗澠澤澩澮澱濁濃濕濘濛濟濤濫濰濱濺濼濾瀅瀆瀉瀋瀏瀕瀘瀝瀟瀠瀧瀨瀰瀲瀾灃灄灑灕灘灝灣灤災為烏烴無煉煒煙煢煥煩煬熒熗熱熾燁燄燈燉燐燒燙燜營燦燬燭燴燼燾爍爐爛爭爲爺爾牀牆牘牠牪牴牽犖犛犢犧狀狹狽猙猶猻獄獅獎獨獪獫獮獰獲獵獷獸獺獻獼玀玆玨珮現琺琿瑋瑣瑤瑩瑪瑯璉璣璦環璽瓊瓏瓔瓖瓚甌甕產甦畝畢畫畬異當疇疊疿痙痠痲痳痺瘋瘍瘓瘞瘡瘧瘺療癆癇癉癘癟癡癢癤癥癩癬癭癮癰癱癲發皚皰皸皺皻盜盞盡監盤盧盪眥眾睏睜睞睪瞇瞞瞭瞼矇矓矚矯砲硃硤硨硯碩碭確碼磚磣磧磯磽礎礙礦礪礫礬礱祅祇祐祕祿禍禎禦禪禮禰禱禿秈稅稈稜稟種稱穀穌積穎穡穢穩穫窩窪窮窯窶窺竄竅竇竊競笻筆筍筧箄箇箋箏節範築篋篠篤篩篳簀簍簑簞簡簣簫簷簽簾籃籌籐籜籟籠籤籥籩籪籬籮籲粵糝糞糢糧糰糲糴糶糾紀紂約紅紆紇紈紉紋納紐紓純紕紗紙級紛紜紡細紱紲紳紹紺紼紿絀終絃組絆絎結絕絛絞絡絢給絨統絲絳絹綁綃綆綈綏經綜綞綠綢綣綬維綰綱網綴綵綸綹綺綻綽綾綿緄緇緊緋緒緗緘緙線緝緞締緡緣緦編緩緬緯緱緲練緶緹緻縈縉縊縋縐縑縚縛縝縞縟縣縫縭縮縯縱縲縳縴縵縶縷縹總績繃繅繆繈繒織繕繚繞繡繢繩繪繫繭繯繰繳繹繼繽繾纈纊續纍纏纓纔纖纘纜缽罈罌罰罵罷羅羆羈羋羣羥羨義習翹耑耬聖聞聯聰聲聳聵聶職聹聽聾肅脅脈脛脣脧脩脫脹腎腡腦腫腳腸膃膚膠膩膽膾膿臉臍臏臘臚臟臠臥臨臺與興舉舊艙艣艤艦艫艱艷艸芐芻苧茍茲荊莊莖莢莧華菴萇萊萬萵葉葒著葦葯葷蒔蒞蒼蓀蓋蓮蓯蓽蔆蔔蔞蔣蔥蔦蔭蕁蕆蕎蕓蕕蕘蕢蕩蕪蕭蕷薈薊薌薑薔薟薦薧薩薺藍藎藝藥藪藶藷藹藺蘄蘆蘇蘊蘋蘗蘚蘞蘢蘭蘺蘿處虛虜號虧蛺蛻蜆蝕蝦蝸螄螞螢螻蟄蟈蟣蟬蟯蟲蟶蟻蠅蠆蠐蠑蠔蠟蠣蠱蠶蠻衆衊術衛衝衹袞裊裏補裝裡製複褲褳褸褻襖襝襠襤襪襬襯襲覈見規覓視覘覡覦親覬覯覲覷覺覽覿觀觔觴觶觸訂訃計訊訌討訐訓訕訖託記訛訝訟訢訣訥訪設許訴訶診註証詁詆詎詐詒詔評詘詛詞詠詡詢詣試詩詫詬詭詮詰話該詳詵詼詿誄誅誆誇誌認誑誒誕誘誚語誠誡誣誤誥誦誨說誰課誶誹誼調諂諄談諉請諍諏諑諒論諗諛諜諞諢諤諦諧諫諭諮諱諳諶諷諸諺諼諾謀謁謂謄謅謊謎謐謔謖謗謙謚講謝謠謨謫謬謳謹謾證譎譏譖識譙譚譜譟譫譯議譴護譽讀變讎讒讓讕讖讚讜讞豈豎豐豔豬貍貓貝貞負財貢貧貨販貪貫責貯貰貲貳貴貶買貸貺費貼貽貿賀賁賂賃賄賅資賈賊賑賒賓賕賚賜賞賠賡賢賣賤賦賧質賬賭賴賺賻購賽賾贄贅贈贊贍贏贐贓贖贗贛趕趙趨趲跡跼踐踡踫踴蹌蹕蹠蹣蹤蹺躉躊躋躍躑躒躓躕躚躡躥躦躪軀車軋軌軍軒軔軛軟軫軸軹軺軻軼軾較輅輇載輊輒輓輔輕輛輜輝輞輟輥輦輩輪輯輳輸輻輾輿轂轄轅轆轉轍轎轔轟轡轢轤辦辭辮辯農迆迴迺逕這連週進遊運過達違遙遜遞遠適遲遷選遺遼邁還邇邊邏邐郃郟郵鄆鄉鄒鄔鄖鄧鄭鄰鄲鄴鄶鄺酈醃醜醞醫醬釀釁釃釅釋釐釓釔釕釗釘釙針釣釤釦釧釩釬釵釷釹鈀鈁鈄鈉鈍鈐鈑鈔鈕鈞鈣鈥鈦鈧鈮鈰鈳鈴鈷鈸鈹鈺鈽鈾鈿鉀鉅鉆鉈鉉鉋鉍鉑鉗鉚鉛鉞鉤鉦鉬鉭鉸鉺鉻鉿銀銃銅銑銓銖銘銚銜銠銣銥銦銨銩銪銫銬銲銳銷銹銻銼鋁鋃鋅鋇鋌鋏鋒鋝鋟鋤鋦鋨鋪鋮鋯鋰鋱鋸鋼錁錄錆錈錐錒錕錘錙錚錛錟錠錢錦錨錫錮錯錳錶錸鍆鍇鍊鍋鍍鍔鍘鍛鍤鍥鍬鍰鍵鍶鍺鍾鎂鎊鎔鎖鎗鎘鎢鎣鎦鎧鎩鎪鎬鎮鎰鎳鎵鏃鏇鏈鏌鏍鏑鏗鏘鏜鏝鏞鏟鏡鏢鏤鏨鏵鏷鏹鏽鐃鐉鐋鐐鐒鐓鐔鐘鐙鐠鐨鐫鐮鐲鐳鐵鐸鐺鐽鐿鑄鑊鑌鑑鑒鑠鑣鑤鑭鑰鑲鑷鑼鑽鑾鑿長門閂閃閆閉開閌閎閏閑閒間閔閘閡閣閤閥閨閩閫閬閭閱閶閹閻閼閽閾閿闃闆闈闊闋闌闐闔闕闖關闞闡闢闥阨阯陘陜陝陣陰陳陸陽隄隉隊階隕際隨險隱隴隸隻雋雖雙雛雜雞離難雲電霑霤霧霽靂靄靈靚靜靦靨鞏鞦韁韃韆韉韋韌韓韙韜韞韻響頁頂頃項順頇須頊頌頎頏預頑頒頓頗領頜頡頤頦頭頰頷頸頹頻顆題額顎顏顓願顙顛類顢顥顧顫顯顰顱顳顴風颮颯颱颳颶颺颼飄飆飛飢飩飪飫飭飯飲飴飼飽飾餃餅餉養餌餑餒餓餘餚餛餞餡館餳餵餼餽餾餿饃饅饈饉饋饌饑饒饗饜饞馬馭馮馱馳馴駁駐駑駒駔駕駘駙駛駝駟駢駭駱駿騁騅騍騎騏騖騙騫騭騮騰騶騷騸騾驀驁驂驃驄驅驊驍驏驕驗驚驛驟驢驤驥驪骯髏髒體髕髖髮鬆鬍鬚鬢鬥鬧鬨鬩鬮鬱魎魘魚魯魴魷鮐鮑鮒鮚鮞鮪鮫鮭鮮鯀鯁鯇鯉鯊鯔鯖鯛鯡鯢鯤鯧鯨鯪鯫鯰鯽鰈鰉鰍鰒鰓鰣鰥鰨鰩鰭鰱鰲鰳鰷鰹鰻鰾鱈鱉鱒鱔鱖鱗鱘鱟鱧鱭鱷鱸鱺鳥鳧鳩鳳鳴鳶鴆鴇鴉鴕鴛鴝鴟鴣鴦鴨鴯鴰鴻鴿鵂鵑鵒鵓鵜鵝鵠鵡鵪鵬鵯鵲鶇鶉鶘鶚鶩鶯鶱鶴鶻鶼鶿鷂鷓鷗鷙鷚鷥鷦鷯鷲鷳鷴鷸鷹鷺鸕鸚鸛鸝鸞鹵鹹鹺鹼鹽麗麥麩麵麼黃黌點黨黲黴黷黽黿鼇鼉鼕鼴齊齋齏齒齔齙齜齟齠齡齣齦齧齪齬齲齷龍龐龔龕龜';
    const SIMPLIFIED = '丢并干乱亘亚汲夫伫布占徊并来仑侣局俣系侠伥俩仓个们幸仿伦伟侧侦咱伪杰伧伞备家佣偬传伛债伤倾偻仅戮佥侨仆侥偾雇价仪侬亿当侩俭傧俦侪尽偿优储俪罗傩傥俨凶兑儿兖内两册胄幂净冻凛凯别删刭则克刹刚剥剐剀创铲划剧刘刽刿剑剂匡劲动勖务勋胜劳势积剿劢励劝匀匦汇匮区协恤却厍厌厉厣参丛寸吴呐吕尺呙员呗念问哑启衔唤丧吃乔单哟呛啬吗呜唢哔叹喽呕啧尝唛哗唠啸叽哓呒恶嘘哒哝哕嗳哙喷吨当咛吓哜噜啮咽呖咙向喾严嘤啭嗫嚣冁呓罗苏嘱囱囵国围园圆图团垧垭执坚垩埚尧报场碱块茔垲埘涂坞埙尘堑垫墒坠堕坟墙垦坛埙压垒圹垆坏垄坜坝壮壶寿够梦夹奂奥奁夺奋妆你姗奸侄娱娄妇娅娲妫媪妈妪妩娴娆婵娇嫱袅嫒嬷嫔婴婶娘娈孙学孪宫寝实宁审写宽宠宝将专寻对导尴届屉扉屡层屦属冈迢岘岛峡崃岗仑岽峥嵛岚岩嵝崭岖崂峤峄嵘岭屿岳岿漓峦巅岩巯卺帅师帐带帧帏帼帻帜币帮帱干几仄库厕厢厩厦厨厮庙厂庑废广廪庐痈厅弑吊弪张强别弹强弥弯汇彦雕仿佛后径从徕复旁征彻恒耻悦怅闷凄恶恼恽恻爱惬悫怆恺忾栗殷态愠惨惭恸惯怄怂虑悭庆戚忧惫怜凭愦惮愤悯怃宪忆恳应怿檩蒙怼懑恹惩懒怀悬忏惧慑恋戆钺戋戗戬战戏户仂叉扦抵拚擦殒曳抛局挟舍扪卷扫抡挣挂采拣扬换挥背构损摇捣擀抢掴掼搂挚抠抟掺捞撑挠捻挢掸掸拨抚扑揿挞挝捡拥掳择击挡担据挤捣拟摈拧搁掷扩撷摆擞撸扰摅撵拢拦撄搀撺携摄攒挛摊搅揽考败叙敌数敛毙斓斩断于旗升时晋昼曦晕晖阳畅暂昵了晔历昙晓暧旷晒书会胧扎术圬东栀拐栅杆栀条枭弃枨枣栋栈栖桠杨枫桢业极干杩荣桤盘构枪杠椠椁桨桩乐枞梁楼标枢样朴树桦桡桥机椭横檩柽档桧检樯台槟柠槛柜橹榈栉椟橼栎橱槠栌枥榇栊榉棂樱栏权椤栾榄棂钦叹欧欤欢岁历归殁残殒殇殚殓殡歼杀壳毁殴毋球毵毡氇气氢氩氲泛丸泛污决没冲况泄汹里浃泾凉凄泪渌净沦渊涞浅涣减涡测浑凑浈涌汤沩准沟温湿沧灭涤荥沪滞渗卤浒滚满渔沤汉涟渍涨渐浆颍泼洁潜泻润浔溃滗涠涩浇涝涧渑泽泶浍淀浊浓湿泞蒙济涛滥潍滨溅泺滤滢渎泻渖浏濒泸沥潇潆泷濑弥潋澜沣滠洒漓滩灏湾滦灾为乌烃无炼炜烟茕焕烦炀荧炝热炽烨焰灯炖磷烧烫焖营灿毁烛烩烬焘烁炉烂争为爷尔床墙牍它瘪抵牵荦犁犊牺状狭狈狰犹狲狱狮奖独狯猃猕狞获猎犷兽獭献猕猡兹珏佩现珐珲玮琐瑶莹玛琅琏玑瑷环玺琼珑璎镶瓒瓯瓮产苏亩毕画畲异当畴叠痱痉酸麻麻痹疯疡痪瘗疮疟瘘疗痨痫瘅疠瘪痴痒疖症癞癣瘿瘾痈瘫癫发皑疱皲皱隳盗盏尽监盘卢荡眦众困睁睐睾眯瞒了睑蒙胧瞩矫炮朱硖砗砚硕砀确码砖碜碛矶硗础碍矿砺砾矾砻祆只佑秘禄祸祯御禅礼祢祷秃籼税秆棱禀种称谷稣积颖穑秽稳获窝洼穷窑窭窥窜窍窦窃竞筇笔笋笕箅个笺筝节范筑箧筱笃筛筚箦篓蓑箪简篑箫檐签帘篮筹藤箨籁笼签龠笾簖篱箩吁粤糁粪馍粮团粝籴粜纠纪纣约红纡纥纨纫纹纳纽纾纯纰纱纸级纷纭纺细绂绁绅绍绀绋绐绌终弦组绊绗结绝绦绞络绚给绒统丝绦绢绑绡绠绨绥经综缍绿绸绻绶维绾纲网缀彩纶绺绮绽绰绫绵绲缁紧绯绪缃缄缂线缉缎缔缗缘缌编缓缅纬缑缈练缏缇致萦缙缢缒绉缣绦缚缜缟缛县缝缡缩演纵缧缚纤缦絷缕缥总绩绷缫缪襁缯织缮缭绕绣缋绳绘系茧缳缲缴绎继缤缱缬纩续累缠缨才纤缵缆钵坛罂罚骂罢罗罴羁芈群羟羡义习翘端耧圣闻联聪声耸聩聂职聍听聋肃胁脉胫唇睃修脱胀肾脶脑肿脚肠腽肤胶腻胆脍脓脸脐膑腊胪脏脔卧临台与兴举旧舱橹舣舰舻艰艳艹苄刍苎苟兹荆庄茎荚苋华庵苌莱万莴叶荭着苇药荤莳莅苍荪盖莲苁荜菱卜蒌蒋葱茑荫荨蒇荞芸莸荛蒉荡芜萧蓣荟蓟芗姜蔷莶荐槁萨荠蓝荩艺药薮苈薯蔼蔺蕲芦苏蕴苹蘖藓蔹茏兰蓠萝处虚虏号亏蛱蜕蚬蚀虾蜗蛳蚂萤蝼蛰蝈虮蝉蛲虫蛏蚁蝇虿蛴蝾蚝蜡蛎蛊蚕蛮众蔑术卫冲只衮袅里补装里制复裤裢褛亵袄裣裆褴袜摆衬袭核见规觅视觇觋觎亲觊觏觐觑觉览觌观筋觞觯触订讣计讯讧讨讦训讪讫托记讹讶讼欣诀讷访设许诉诃诊注证诂诋讵诈诒诏评诎诅词咏诩询诣试诗诧诟诡诠诘话该详诜诙诖诔诛诓夸志认诳诶诞诱诮语诚诫诬误诰诵诲说谁课谇诽谊调谄谆谈诿请诤诹诼谅论谂谀谍谝诨谔谛谐谏谕谘讳谙谌讽诸谚谖诺谋谒谓誊诌谎谜谧谑谡谤谦谥讲谢谣谟谪谬讴谨谩证谲讥谮识谯谭谱噪谵译议谴护誉读变雠谗让谰谶赞谠谳岂竖丰艳猪狸猫贝贞负财贡贫货贩贪贯责贮贳赀贰贵贬买贷贶费贴贻贸贺贲赂赁贿赅资贾贼赈赊宾赇赉赐赏赔赓贤卖贱赋赕质账赌赖赚赙购赛赜贽赘赠赞赡赢赆赃赎赝赣赶赵趋趱迹局践蜷碰踊跄跸跖蹒踪跷趸踌跻跃踯跞踬蹰跹蹑蹿躜躏躯车轧轨军轩轫轭软轸轴轵轺轲轶轼较辂辁载轾辄挽辅轻辆辎辉辋辍辊辇辈轮辑辏输辐辗舆毂辖辕辘转辙轿辚轰辔轹轳办辞辫辩农迤回乃迳这连周进游运过达违遥逊递远适迟迁选遗辽迈还迩边逻逦合郏邮郓乡邹邬郧邓郑邻郸邺郐邝郦腌丑酝医酱酿衅酾酽释厘钆钇钌钊钉钋针钓钐扣钏钒钎钗钍钕钯钫钭钠钝钤钣钞钮钧钙钬钛钪铌铈钶铃钴钹铍钰钸铀钿钾钜钻铊铉刨铋铂钳铆铅钺钩钲钼钽铰铒铬铪银铳铜铣铨铢铭铫衔铑铷铱铟铵铥铕铯铐焊锐销锈锑锉铝锒锌钡铤铗锋锊锓锄锔锇铺铖锆锂铽锯钢锞录锖锩锥锕锟锤锱铮锛锬锭钱锦锚锡锢错锰表铼钔锴链锅镀锷铡锻锸锲锹锾键锶锗钟镁镑熔锁枪镉钨蓥镏铠铩锼镐镇镒镍镓镞镟链镆镙镝铿锵镗镘镛铲镜镖镂錾铧镤镪锈铙铣铴镣铹镦镡钟镫镨镄镌镰镯镭铁铎铛钽镱铸镬镔监鉴铄镳刨镧钥镶镊锣钻銮凿长门闩闪闫闭开闶闳闰闲闲间闵闸阂阁合阀闺闽阃阆闾阅阊阉阎阏阍阈阌阒板闱阔阕阑阗阖阙闯关阚阐辟闼厄址陉陕陕阵阴陈陆阳堤陧队阶陨际随险隐陇隶只隽虽双雏杂鸡离难云电沾溜雾霁雳霭灵靓静腼靥巩秋缰鞑千鞯韦韧韩韪韬韫韵响页顶顷项顺顸须顼颂颀颃预顽颁顿颇领颌颉颐颏头颊颔颈颓频颗题额颚颜颛愿颡颠类颟颢顾颤显颦颅颞颧风飑飒台刮飓扬飕飘飙飞饥饨饪饫饬饭饮饴饲饱饰饺饼饷养饵饽馁饿余肴馄饯馅馆饧喂饩馈馏馊馍馒馐馑馈馔饥饶飨餍馋马驭冯驮驰驯驳驻驽驹驵驾骀驸驶驼驷骈骇骆骏骋骓骒骑骐骛骗骞骘骝腾驺骚骟骡蓦骜骖骠骢驱骅骁骣骄验惊驿骤驴骧骥骊肮髅脏体髌髋发松胡须鬓斗闹哄阋阄郁魉魇鱼鲁鲂鱿鲐鲍鲋鲒鲕鲔鲛鲑鲜鲧鲠鲩鲤鲨鲻鲭鲷鲱鲵鲲鲳鲸鲮鲰鲶鲫鲽鳇鳅鳆鳃鲥鳏鳎鳐鳍鲢鳌鳓鲦鲣鳗鳔鳕鳖鳟鳝鳜鳞鲟鲎鳢鲚鳄鲈鲡鸟凫鸠凤鸣鸢鸩鸨鸦鸵鸳鸲鸱鸪鸯鸭鸸鸹鸿鸽鸺鹃鹆鹁鹈鹅鹄鹉鹌鹏鹎鹊鸫鹑鹕鹗鹜莺骞鹤鹘鹣鹚鹞鹧鸥鸷鹨鸶鹪鹩鹫鹇鹇鹬鹰鹭鸬鹦鹳鹂鸾卤咸鹾硷盐丽麦麸面么黄黉点党黪霉黩黾鼋鳌鼍冬鼹齐斋齑齿龀龅龇龃龆龄出龈啮龊龉龋龌龙庞龚龛龟';
    const SIMPLER = new Map([...TRADITIONAL].map((character, index) => [character, SIMPLIFIED[index]]));
    const TRADITIONAL_PATTERN = new RegExp(`[${TRADITIONAL}]`, 'g');
    const simplify = text => text.replace(TRADITIONAL_PATTERN, character => SIMPLER.get(character));

    // Other names people search for, reviewed December 2026. A composer or work whose text contains the first value.
    const COMPOSER_NAMES = [
        ['Carl Loewe', '勒韦 勒威'],
        ['Widor', '维多尔 魏多'],
        ['Arensky', '阿连斯基'],
        ['Benjamin Godard', '戈达尔'],
        ['Adolf Jensen', '延森'],
        ['Ippolitov-Ivanov', '伊波利托夫-伊凡诺夫'],
        ['Peter Cornelius', '科内利乌斯'],
        ['Delibes', '德利布'],
        ['Pierné', '皮埃尔内'],
        ['Fernández Caballero', '卡瓦列罗'],
        ['Pessard', '佩萨尔'],
        ['Chausson', '肖松'],
        ['Halévy', '阿莱维'],
        ['Gaztambide', '加斯坦比德'],
        ['Butterworth', '巴特沃斯'],
        ['Sacchini', '萨基尼'],
        ['Cilea', '奇莱亚 契莱亚'],
        ['Piccinni', '皮钦尼 皮契尼'],
        ['Tomás Bretón', '布雷东'],
        ['Glinka', '格林卡'],
        ['Petrella', '佩特雷拉'],
        ['Monsigny', '蒙西尼'],
        ['Giménez', '希门尼斯'],
        ['Pacini', '帕奇尼'],
        ['Verstovsky', '维尔斯托夫斯基'],
        ['Victor Massé', '马塞'],
        ['Balfe', '巴尔夫'],
        ['Borodin', '鲍罗丁'],
        ['Erkel', '埃尔凯尔'],
        ['Auber', '奥柏 奥贝尔'],
        ['Dargomyzhsky', '达尔戈梅日斯基'],
        ['Lecocq', '勒科克'],
        ['Paliashvili', '帕利阿什维利'],
        ['Berwald', '贝瓦尔德'],
        ['Cherubini', '凯鲁比尼'],
        ['Moniuszko', '莫纽什科'],
        ['Samuel Barber', '塞缪尔·巴伯'],
        ['Busoni', '布索尼'],
        ['Charles Ives', '艾夫斯'],
        ['Claude-Michel Schönberg', '克洛德-米歇尔·勋伯格'],
        ['Ferdinando Paer', '帕埃尔'],
        ['Gustave Charpentier', '夏庞蒂埃'],
        ['Théodore Dubois', '杜布瓦'],
        ['Vives i Roig', '比韦斯'],
        ['Finzi', '芬齐'],
        ['Félicien David', '费利西安·大卫'],
        ['Otto Nicolai', '尼古拉'],
        ["d'Albert", '达尔贝特'],
        ['Händel', '韩德尔'],
        ['Johannes Brahms', '布拉姆斯'],
        ['Franz Schubert', '舒柏特'],
        ['Offenbach', '奥芬巴哈'],
        ['Felix Mendelssohn', '孟德尔颂 孟德尔松'],
        ['Donizetti', '董尼采第 唐尼采蒂'],
        ['Giuseppe Verdi', '威尔弟'],
        ['Gluck', '葛路克'],
        ['Massenet', '马斯涅 马思涅 马斯内'],
        ['Tosti', '托斯提'],
        ['Johann Sebastian Bach', '巴哈'],
        ['Grieg', '葛利格'],
        ['Gounod', '顾诺'],
        ['Johann Strauss II', '约翰·史特劳斯'],
        ['Fauré', '佛瑞 弗雷 福莱'],
        ['Wagner', '华格纳'],
        ['Richard Strauss', '理查·史特劳斯 理查德·施特劳斯'],
        ['Vaughan Williams', '佛汉·威廉斯'],
        ['Puccini', '浦契尼'],
        ['Debussy', '德布西'],
        ['Caccini', '卡奇尼'],
        ['Berlioz', '白辽士'],
        ['Leoncavallo', '雷昂卡发洛'],
        ['Poulenc', '浦朗克'],
        ['Umberto Giordano', '焦尔达诺'],
        ['Smetana', '史麦塔纳'],
        ['Britten', '布瑞顿 布列顿'],
        ['Copland', '柯普兰'],
        ['Pergolesi', '裴高雷西 佩戈莱西'],
        ['Rimsky-Korsakov', '李姆斯基-高沙可夫'],
        ['Vivaldi', '韦瓦第'],
        ['Dvořák', '德弗札克 德沃扎克'],
        ['Arnold Schönberg', '荀白克'],
        ['Lehár', '雷哈尔'],
        ['Gershwin', '盖希文'],
        ['Chopin', '萧邦'],
        ['J.S. Bach', '巴哈']
    ];
    const WORK_NAMES = [
        ['Dichterliebe', '诗人的爱'],
        ['Serse', '赛尔斯'],
        ['Giulio Cesare', '朱利奥·凯撒 尤利乌斯·凯撒'],
        ['Winterreise', '冬日之旅'],
        ['Frauenliebe', '妇女的爱情与生活 女人的爱与生命'],
        ['Die schöne Müllerin', '美丽的磨坊姑娘'],
        ['Des Knaben Wunderhorn', '少年魔角 少年的魔法号角'],
        ['Don Giovanni', '唐·乔万尼 唐·乔凡尼'],
        ['Il barbiere di Siviglia', '塞尔维亚理发师 塞维亚理发师'],
        ['Così fan tutte', '女人皆如此'],
        ['Orfeo ed Euridice', '奥菲欧与优丽狄茜 奥尔甫斯与尤丽狄茜'],
        ['Rigoletto', '利哥莱托'],
        ['Il trovatore', '吟游诗人 游唱诗人'],
        ['Lucia di Lammermoor', '拉莫美尔的露琪亚'],
        ['Otello', '奥泰罗'],
        ['La sonnambula', '梦游女郎'],
        ['Un ballo in maschera', '化装舞会 化妆舞会'],
        ['Andrea Chénier', '安德烈·舍尼埃'],
        ['Hänsel und Gretel', '汉泽尔与格蕾太尔 韩塞尔与葛蕾特 糖果屋'],
        ['Queen of Spades', '黑桃女王'],
        ['Werther', '少年维特'],
        ['fahrenden Gesellen', '旅人之歌 流浪少年之歌'],
        ['La forza del destino', '命运的力量'],
        ['Lohengrin', '罗安格林'],
        ['Macbeth', '马克白'],
        ['Manon Lescaut', '曼侬·莱斯科 曼侬·雷斯考'],
        ['Messiah', '救世主'],
        ['Tristan und Isolde', '崔斯坦与伊索德'],
        ['Carmen', '嘉尔曼'],
        ['Eugene Onegin', '尤金·奥涅金 欧根·奥涅金'],
        ["L'italiana in Algeri", '阿尔及尔的意大利女郎'],
        ['Tannhäuser', '汤豪舍'],
        ['Adriana Lecouvreur', '阿德里安娜·莱科芙露尔'],
        ['An die ferne Geliebte', '致远方恋人'],
        ['Die Walküre', '瓦尔基里'],
        ['Les pêcheurs de perles', '采珍珠的人'],
        ['Pagliacci', '小丑'],
        ['Prince Igor', '伊戈尔大公'],
        ["L'elisir d'amore", '爱情灵药 爱的甘醇'],
        ['La fille du régiment', '联队之花'],
        ['Aida', '阿伊达'],
        ['Cavalleria rusticana', '乡间骑士'],
        ['La bohème', '绣花女'],
        ['Nabucco', '拿布果 纳布果'],
        ['Samson et Dalila', '霸王妖姬']
    ];
    // “唐·乔万尼” is also typed without the dot.
    const spellings = list => list.split(' ').flatMap(name => /[·-]/.test(name) ? [name, name.replace(/[·-]/g, '')] : [name]).join('、');
    const composerNamesCache = new Map();
    function composerNames(composer) {
        const key = String(composer || '');
        if (!composerNamesCache.has(key)) {
            composerNamesCache.set(key, COMPOSER_NAMES.filter(([name]) => key.includes(name)).map(([, others]) => spellings(others)).join('、'));
        }
        return composerNamesCache.get(key);
    }
    function workNames(item) {
        const work = String(item.work || ''), title = String(item.title || '');
        return WORK_NAMES.filter(([name]) => work.includes(name) || title.startsWith(name)).map(([, others]) => spellings(others)).join('、');
    }

    function create(normalize) {
        const entries = TITLES.map(([title, aliases, composer]) => ({title: normalize(title), aliases, composer: composer && normalize(composer)}));
        return item => {
            const metadata = item.bilingual_title || {};
            const titles = [item.title, metadata.original_title].filter(Boolean).map(normalize);
            const composer = normalize(item.composer);
            return entries.filter(entry => (!entry.composer || composer.includes(entry.composer)) &&
                titles.some(title => (title + ' ').startsWith(entry.title + (entry.title.length < 9 ? ' ' : '')) ||
                    (entry.title.length >= 9 && title.includes(' ' + entry.title)))).map(entry => entry.aliases)
                .concat(FORMER.get(String(item.public_id || '').slice(0, 8)) || []).join(' ');
        };
    }

    root.SearchAliases = {create, composerNames, workNames, pinyinFor, pinyinStarts, soundsAlike, simplify, titles: TITLES};
})(window);
