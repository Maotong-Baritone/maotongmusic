# 标签候选：batch-047-schubert-schiller

请只读本文件，输出同目录的 suggestions.json，不要读其他文件。

1. 只按你对原诗内容有把握的部分给标签；不熟悉的作品整条留空，不要猜。
2. 每首 1–3 个核心标签、0–3 个次要标签，用下方标签表的中文名。
3. 整批共用的作曲家风格标签只写一次，放在 batch.secondary，会加到每一首；单首里不要重复。套曲或曲集本身只标贯穿整体的主题。
4. 标签表缺少、且本批至少两首用得上的概念，可写入 new_tags，最多 8 个；只在一首里出现的不要新增。
5. 每首写一句依据，40 字以内，说明诗里哪里体现这些标签；引用原诗不超过半行。
6. 新的风格标签填 "group_id": "styles"；reading_id（音乐百科条目 id）不确定就留 null，审核时再补。

```json
{"batch": {"core": [], "secondary": ["风格标签"]},
 "works": {"作品编号": {"core": ["中文标签"], "secondary": [], "reason": "依据"}},
 "new_tags": [{"id": "tag-英文短名", "name_zh": "", "name_en": "", "category": "分类 id", "aliases": [],
               "definition": "一句话定义", "group_id": null, "reading_id": null, "recommend": true}]}
```

## 标签分类

theme（主题）、emotion（情绪）、nature（自然）、character（人物）、action（动作）、imagery-symbolism（意象与象征）、literary-features（文学特征）、musical-features（音乐特征）、vocal-technique（声乐技术）、pedagogical-use（教学用途）

## 现有标签

- 爱情（主题）：以恋人之间的情感或爱意的表白为主题。
- 思念（情绪）：盼望与远方的人相聚，或重返已经失去的美好时刻。
- 春天（自然）：歌词描绘春季或冬去春来的景象。
- 流浪者（人物）：以四处漂泊的人为叙述者或主要人物。
- 行走（动作）：人物步行穿过一处场景或沿路远行。
- 梦境（意象与象征）：以梦中所见或梦醒后的记忆表现内心愿望。
- 拟人（文学特征）：赋予花草、流水等非人事物以人的感情、语言或行动。
- 花卉（自然）：歌词以具体花卉为重要意象或叙述对象。
- 十二音技法（音乐特征）：以十二个半音构成的音列组织音高材料的作曲技法。
- 意大利早期巴洛克（音乐特征，风格）：意大利从文艺复兴晚期转向巴洛克早期时形成的创作传统，包括独唱歌曲与通奏低音的实践。
- 维也纳古典主义（音乐特征，风格）：以海顿、莫扎特、贝多芬等人为代表的古典主义创作传统。
- 法国艺术歌曲（音乐特征，风格）：以法语诗歌与音乐的结合为中心的法国艺术歌曲传统，注重诗句韵律与声乐、钢琴的配合。
- 晚期浪漫主义（音乐特征，风格）：19 世纪后半叶至 20 世纪初浪漫主义音乐的延续与发展。这里标记作品的风格传统。
- 英国田园乐派（音乐特征，风格）：20 世纪初英国逐渐形成的音乐传统，常从民歌、调式、诗歌和自然意象等角度讨论。
- 20世纪中国艺术音乐创作（音乐特征，风格）：20 世纪中国专业音乐创作中本土音乐资源与外来作曲观念的交流。
- 后瓦格纳主义（音乐特征，风格）：19 世纪末至 20 世纪初，作曲家对瓦格纳音乐语言和戏剧思想的继承与转化。
- 法国印象主义音乐（音乐特征，风格）：世纪之交法国音乐中对音响色彩、调式、和声与织体的探索。
- 音乐中的象征主义（音乐特征，风格）：象征主义诗歌、美学和戏剧思想在音乐中的体现，常借暗示和文学意象展开。
- 早期表现主义（音乐特征，风格）：20 世纪初侧重内在心理体验、情感冲突与新表达方式的音乐思潮。
- 新古典主义（音乐特征，风格）：20 世纪作曲家用现代音乐语言重新诠释历史体裁、形式与对位传统的创作倾向。
- 失恋（情绪）：爱情落空、被辜负或被抛弃后的痛苦与失落。
- 德国艺术歌曲（音乐特征，风格）：以德语诗歌与钢琴伴奏紧密结合的独唱歌曲传统，在 19 世纪浪漫主义时期达到高峰。
- 死亡（主题）：以死亡、坟墓或埋葬为重要内容或意象。
- 反讽（文学特征）：字面意思与真实情感相反，或用轻快、夸张的口吻写痛苦。
- 泪水（意象与象征）：以眼泪或哭泣作为表达情感的重要意象。
- 鸟（自然）：以鸟或鸟鸣为重要意象，如夜莺、云雀。
- 河流（自然）：歌词以河流、溪水或流水为重要意象或叙述对象。
- 暗恋（情绪）：心怀爱慕却未曾表白，或不确定对方是否回应。
- 喜悦（情绪）：以欢乐、兴奋或幸福感为主要情绪。
- 嫉妒（情绪）：因所爱的人可能被他人夺走而生出的妒意与不安。
- 音乐与歌唱（主题）：以歌唱、乐器或音乐本身为题材或重要意象。
- 色彩象征（意象与象征）：以某种颜色象征情感、人物或命运，如绿色、蓝色。
- 猎人（人物）：以猎人或狩猎为重要人物或情节。
- 对话体（文学特征）：诗歌以两个角色的问答或对话展开，演唱时要区分不同的声音。
- 孩童（人物）：以孩童或婴儿为叙述者或重要人物。
- 田园景象（自然）：歌词描绘田野、牧场、羊群或耕作等乡村景象。与风格标签「英国田园乐派」不同，这里只看诗的内容。
- 夜晚（自然）：歌词以夜晚、黄昏或星空为重要场景或意象。
- 善与恶（主题）：以美德与恶行的对照，或人心中的善恶为主题。
- 信仰（主题）：以宗教信仰、上帝或基督为重要内容。
- 英国音乐复兴（音乐特征，风格）：19 世纪末至 20 世纪初英国艺术音乐的复兴，包括帕里、斯坦福一代的作曲与音乐教育传统。这里标记作品的风格背景。
- 调式写法（音乐特征）：旋律或和声以教会调式、民歌调式等非大小调音阶为基础。只标具体写法，不代表某一时期风格。
- 青春（主题）：以青春年华、年轻人的心境或青春易逝为主题。
- 骑士（人物）：以骑士或骑士式的冒险、效忠与爱慕为主要人物或题材，如堂吉诃德。
- 幽默（文学特征）：以诙谐、夸张或滑稽的口吻引人发笑。与「反讽」不同，不要求字面与本意相反。
- 口语化朗诵（音乐特征）：旋律贴近日常说话的节奏与语调，字词按口语处理，而不按诗歌朗诵或歌唱的习惯。
- 民歌改编（音乐特征）：旋律取自现成的民间曲调，由作曲家配写伴奏或改编，而非原创。
- 舞曲节奏（音乐特征）：旋律或伴奏以某种舞曲的节奏型为基础，如霍塔、华尔兹。只标具体写法，不代表作品本身是舞曲。
- 冬天（自然）：歌词描绘冬季的冰雪、严寒或寒风等景象。
- 孤独（情绪）：人物独自一人，或身在人群中却感到隔绝、无人理解。
- 绝望（情绪）：人物放弃希望，认为处境不会好转，有时转而盼望死亡。
- 幻象（意象与象征）：以鬼火、幻日或远处的灯光等虚幻景象，象征诱人却终会落空的希望。
- 风（自然）：以风、暴风或风雨为重要意象。
- 树木（自然）：以具体的树或树叶为重要意象或叙述对象。
- 森林（自然）：歌词以森林、林间为重要场景或意象。与「树木」不同，这里指整片林地。
- 异乡（主题）：人物身处他乡，感到陌生、孤单，或怀念故乡。
- 传说（主题）：以传说、神话或民间故事中的人物与奇异情节为题材，如魔女罗蕾莱、化作石像的骑士。
- 恐惧（情绪）：人物感到害怕、惊惶或毛骨悚然。
- 婚礼（主题）：以婚礼、订婚或新娘为重要情节或意象。
- 女性叙述者（人物）：诗以女性的口吻第一人称叙述。选曲时可作参考，不限定演唱者的性别或声部。
- 离别（主题）：人物与恋人、亲友或故乡告别。
- 圣经经文（文学特征）：歌词取自《圣经》经文，多为散文体，而非诗人所写的诗。
- 海洋（自然）：歌词以大海、海边或海浪为重要场景或意象。
- 饮酒（主题）：以饮酒、酒或酒宴为重要内容。
- 战争（主题）：以战争、战场或出征的士兵为重要内容。
- 通奏低音（音乐特征）：声乐作品中由低音线与依托低音实现的和声构成伴奏。按作品的写作方式标注，具体演奏编制见各版本。
- 爱神（人物）：诗中作为可呼告或能行动的人物出现的爱神，如执弓或有翼的阿莫尔。泛指爱情时不使用。
- 叹息（意象与象征）：叹息承担传情、求告或流露痛苦的作用，或直接成为歌者倾诉的对象。
- 眼眸（意象与象征）：双眼、目光或以光芒比拟的眼神在爱慕、别离或拒绝中起关键作用。
- 爱火（意象与象征）：诗人借火焰、燃烧或灰烬表现爱情的热烈或折磨。
- 征战隐喻（文学特征）：用武装、交锋、投降、俘获或胜利等一组征战意象描写情感关系。单独出现一支箭不作此标记。
- 呼告（文学特征）：歌者转向缺席者、自然物或抽象事物，发出呼唤、请求或诘问。
- 对照（文学特征）：让相反的处境、感受或形象并置，形成诗句或诗节的主要表现手法。
- 真心与忠贞（主题）：围绕如何证明真心、守住爱情承诺或责问对方背信展开。
- 分节写作（音乐特征）：多节歌词共用或变化复用一套音乐框架。仅有分段、诗节或反复句不足以认定。
- 十四行诗（文学特征）：歌词采用十四行诗的分行与诗节组织，按原诗判断，演唱中的词句反复不另计行数。
- 黎明（自然）：破晓、晨光或人格化的晨曦构成诗中的主要景象，或用来比拟人物的光彩。
- 角色歌（文学特征）：歌词出自小说或戏剧，由其中某个角色演唱或以其口吻写成，如歌德小说中的迷娘与竖琴师。
- 亲情（主题）：以父母、子女或兄弟姐妹之间的感情为重要内容。与「爱情」不同，这里指家人之间。
- 忧伤（情绪）：以哀愁、悲伤或郁郁不乐为主要情绪。与「失恋」「绝望」不同，不要求出于爱情落空，也不到放弃希望的程度。
- 劳动者（人物）：以铁匠、园丁、纺纱女、牧人等从事劳作的人为叙述者或主要人物。
- 慰藉（情绪）：从自然、信仰、回忆或他人那里得到安慰，或呼求这样的安慰。
- 秋天（自然）：歌词描绘秋季的落叶、秋色或收获，常借以写衰落与将尽。
- 叙事诗（文学特征）：诗歌讲述一个有人物和情节的故事，如叙事谣曲。只有抒情场景而没有情节的不标。
- 民歌歌词（文学特征）：歌词出自民歌或民歌集，或由诗人译自民歌，如《少年的魔号》。曲调由作曲家新写；旋律取自民间曲调的另标「民歌改编」。
- 时光流逝（主题）：感叹岁月流逝、人生短暂或往昔不再。专写年轻时代的另标「青春」。
- 传信（主题）：托鸟、风、流水、月亮或花把心意、问候带给远方的人或故乡。
- 月光（自然）：以月亮或月光为重要意象或呼告对象。
- 小夜曲（主题）：夜里到恋人窗前或门前歌唱、求爱或求见。按歌词情景判断，不只看标题。
- 雨（自然）：以雨、雨声或雨滴为重要意象。以狂风暴雨为主的另标「风」。
- 夏天（自然）：歌词描绘夏季的景象或夏夜。
- 湖泊（自然）：以湖水、湖上泛舟或湖畔为重要场景或意象。
- 童年（主题）：回忆童年，或渴望回到儿时。以孩童本人为叙述者或人物的另标「孩童」。

## 本批作品

| 编号 | 所属 | 序号 | 原题 | 中文题 | 诗人 |
|---|---|---|---|---|---|
| amalia | — | — | Amalia | 阿玛莉娅 | Friedrich von Schiller |
| andenfruhlingd283 | — | — | An den Frühling | 致春天 | Friedrich von Schiller |
| andenfruhlingd587 | — | — | An den Frühling | 致春天 | Friedrich von Schiller |
| anemma | — | — | An Emma | 致艾玛 | Friedrich von Schiller |
| dasgeheimnisd250 | — | — | Das Geheimnis | 秘密 | Friedrich von Schiller |
| dasgeheimnisd793 | — | — | Das Geheimnis | 秘密 | Friedrich von Schiller |
| dasmadchenausderfremded117 | — | — | Das Mädchen aus der Fremde | 异乡的少女 | Friedrich von Schiller |
| dasmadchenausderfremded252 | — | — | Das Mädchen aus der Fremde | 异乡的少女 | Friedrich von Schiller |
| deralpenjager | — | — | Der Alpenjäger | 阿尔卑斯山的猎人 | Friedrich von Schiller |
| derfluchtling | — | — | Der Flüchtling | 逃亡者 | Friedrich von Schiller |
| derjunglingambached192 | — | — | Der Jüngling am Bache | 溪边的少年 | Friedrich von Schiller |
| derjunglingambached30 | — | — | Der Jüngling am Bache | 溪边的少年 | Friedrich von Schiller |
| derjunglingambached638 | — | — | Der Jüngling am Bache | 溪边的少年 | Friedrich von Schiller |
| derpilgrim | — | — | Der Pilgrim | 朝圣者 | Friedrich von Schiller |
| dertaucher | — | — | Der Taucher | 潜水者 | Friedrich von Schiller |
| desmadchensklaged191 | — | — | Des Mädchens Klage | 少女的哀歌 | Friedrich von Schiller |
| desmadchensklaged389 | — | — | Des Mädchens Klage | 少女的哀歌 | Friedrich von Schiller |
| dieburgschaft | — | — | Die Bürgschaft | 担保 | Friedrich von Schiller |
| dieentzuckunganlaurad390 | — | — | Die Entzückung an Laura | 为劳拉着迷 | Friedrich von Schiller |
| dieentzuckunganlaurad577 | — | — | Die Entzückung an Laura | 为劳拉着迷 | Friedrich von Schiller |
| dieerwartung | — | — | Die Erwartung | 期待 | Friedrich von Schiller |
| diehoffnung | — | — | Die Hoffnung | 希望 | Friedrich von Schiller |
| dievierweltalter | — | — | Die vier Weltalter | 世界的四个时代 | Friedrich von Schiller |
| dithyrambe | — | — | Dithyrambe | 酒神颂 | Friedrich von Schiller |
| elysium | — | — | Elysium | 极乐之境 | Friedrich von Schiller |
| hektorsabschied | — | — | Hektors Abschied | 赫克托耳的告别 | Friedrich von Schiller |
| hoffnung | — | — | Hoffnung | 希望 | Friedrich von Schiller |
| klagederceres | — | — | Klage der Ceres | 刻瑞斯的哀歌 | Friedrich von Schiller |
| lauraamklavier | — | — | Laura am Klavier | 钢琴前的劳拉 | Friedrich von Schiller |
| leichenfantasie | — | — | Leichenfantasie | 葬礼幻想 | Friedrich von Schiller |
| liedesistsoangenehm | — | — | Lied (Es ist so angenehm) | 歌（多么惬意） | Friedrich von Schiller |
| punschliedimnordenzusingen | — | — | Punschlied. Im Norden zu singen | 潘趣酒之歌（在北方唱） | Friedrich von Schiller |
| sehnsucht | — | — | Sehnsucht | 渴望 | Friedrich von Schiller |
| theklaeinegeisterstimmed595 | — | — | Thekla (Eine Geisterstimme) | 泰克拉（幽灵之声） | Friedrich von Schiller |
| theklaeinegeisterstimmed73 | — | — | Thekla (Eine Geisterstimme) | 泰克拉（幽灵之声） | Friedrich von Schiller |
