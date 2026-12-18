# 标签候选：batch-002-schoene-muellerin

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

## 本批作品

| 编号 | 所属 | 序号 | 原题 | 中文题 | 诗人 |
|---|---|---|---|---|---|
| d795 | — | — | Die schöne Müllerin | 美丽的磨坊女 | Wilhelm Müller |
| d795no1 | d795 | 1 | Das Wandern | 流浪 | Wilhelm Müller |
| d795no2 | d795 | 2 | Wohin? | 何处去？ | Wilhelm Müller |
| d795no3 | d795 | 3 | Halt! | 停步！ | Wilhelm Müller |
| d795no4 | d795 | 4 | Danksagung an den Bach | 感谢小溪 | Wilhelm Müller |
| d795no5 | d795 | 5 | Am Feierabend | 工余 | Wilhelm Müller |
| d795no6 | d795 | 6 | Der Neugierige | 疑问 | Wilhelm Müller |
| d795no7 | d795 | 7 | Ungeduld | 焦急 | Wilhelm Müller |
| d795no8 | d795 | 8 | Morgengruß | 清晨的问候 | Wilhelm Müller |
| d795no9 | d795 | 9 | Des Müllers Blumen | 磨工之花 | Wilhelm Müller |
| d795no10 | d795 | 10 | Tränenregen | 泪雨 | Wilhelm Müller |
| d795no11 | d795 | 11 | Mein! | 我的！ | Wilhelm Müller |
| d795no12 | d795 | 12 | Pause | 休止 | Wilhelm Müller |
| d795no13 | d795 | 13 | Mit dem grünen Lautenbande | 绿色的琴带 | Wilhelm Müller |
| d795no14 | d795 | 14 | Der Jäger | 猎人 | Wilhelm Müller |
| d795no15 | d795 | 15 | Eifersucht und Stolz | 嫉妒与骄傲 | Wilhelm Müller |
| d795no16 | d795 | 16 | Die liebe Farbe | 可爱的颜色 | Wilhelm Müller |
| d795no17 | d795 | 17 | Die böse Farbe | 可憎的颜色 | Wilhelm Müller |
| d795no18 | d795 | 18 | Trockne Blumen | 枯萎的花 | Wilhelm Müller |
| d795no19 | d795 | 19 | Der Müller und der Bach | 磨工与小溪 | Wilhelm Müller |
| d795no20 | d795 | 20 | Des Baches Wiegenlied | 小溪的摇篮曲 | Wilhelm Müller |
