# 曲目库标签批次

声乐曲目库的作品按批录入并打标签。每批以一部套曲、一个作品号或一个选题为单位，建议 15–30 首。

只有第 2 步需要 AI 额度，而且 AI 只读一个 5 KB 左右的文件。其余几步都是本地脚本，不花额度。

工具是 `tools/repertoire_batch.py`，测试在 `tests/test_repertoire_batch.py`。以下命令都在仓库根目录、用 PowerShell 运行。

## 1. 导出（不花额度）

```powershell
& .\.venv\Scripts\python.exe tools\repertoire_batch.py export --batch imports\repertoire_tags\batch-002-名称 --composer "Robert Schumann" --match "Op\. 39\b" --period romantic
```

- `--composer` 填作曲家的原文名，与乐谱库著录斜杠前的部分一致。
- `--match` 是在曲名和作品出处里查找的正则。
- `--period` 是统一著录的时期，不确定就不填。一批里几部套曲时期不同时，再加 `--period "套曲名=20th-late"` 单独指定这一部及其各首，可以写多次。
- `--poet "原名 / 中文名"`：整批同一位诗人、而著录没写全时，由审核人写明，例如 `--poet "Wilhelm Müller / 威廉·米勒"`。一批里有几部套曲、诗人各不相同时，写成 `--poet "套曲名=原名 / 中文名"`，只管这一部和其中各首，可以写多次。著录里写的是另一位诗人时，导出会停下报错。

脚本按作品号和原题，把同一首歌的不同调、不同声部版本合并成一首作品。整套谱会成为上级作品，单曲按下列依据挂到套曲之下：

- 有作品号时，`Op. 48 No. 7` 挂到 `Op. 48`，同时关联整套谱（标为曲集收录）。
- 没有作品号时，按单曲著录的「作品出处」（如 Songs of Travel）挂到同名套曲；只有整套谱自带的曲目表里列着这首歌，才关联整套谱。
- 整套谱没有单曲、但简介里逐行列出曲目（`1. Love Sight` 或 `Infant Joy no.1`）时，按曲目表拆出各首，只关联整套谱，曲序取自曲目表。两份整套谱的曲序不一致会报错。

已经关联过的谱件会自动跳过。若跳过的是曲目库里已有、还没有上级的单曲（如 V0.1 样本 The vagabond），导入时只给它补上所属套曲，其余字段不动。

生成的文件：

- `batch.json`：作品、版本和谱件的分组结果。
- `ai_input.md`：给 AI 的任务说明、标签表和作品清单。

## 2. AI 给候选标签（唯一花额度的一步）

新开一个对话，可以选较便宜的模型，只发这一句：

> 请读 imports/repertoire_tags/batch-002-名称/ai_input.md，按其中要求写出同目录的 suggestions.json。不要读其他文件。

AI 只能从现有标签表里选。表里缺、而本批至少两首用得上的概念，可以提议新标签，最多 8 个。不熟悉的歌会整条留空，不硬猜。

## 3. 生成审核表（不花额度）

```powershell
& .\.venv\Scripts\python.exe tools\repertoire_batch.py sheet --batch imports\repertoire_tags\batch-002-名称
```

如果 AI 用了标签表里没有的标签，这一步会报错，不会生成审核表。

## 4. 人工审核

用 Excel 或 WPS 打开下面两个文件，改完仍然保存为 CSV。存成 UTF-8 最好，GBK 也能读。

`review.csv` 每行一首作品：

- 同意建议：在「确认」列填 `y`。
- 不同意：在「改后核心标签」「改后次要标签」写你要的标签，用「、」分隔。填了这两列就以它们为准。
- 暂时不收：整行留空，这次不会导入。

`new_tags.csv` 每行一个新标签：

- 「确认」填 `y` 或 `n`。被否决的新标签会从各首里自动去掉。
- 风格标签必须在「百科条目」填音乐百科的条目 id，例如 `german-lied`。

## 5. 预览和写入

```powershell
& .\.venv\Scripts\python.exe tools\repertoire_batch.py import --batch imports\repertoire_tags\batch-002-名称 --out tmp\repertoire-batch-002\data
& .\.venv\Scripts\python.exe tools\repertoire_batch.py import --batch imports\repertoire_tags\batch-002-名称 --write
```

- 第一条写到副本，只看效果。第二条写入 `repertoire/data`。
- 只加 `--assume-yes` 时，会把没填的确认都当作同意，只用于预览，不能和 `--write` 一起用。

写入前，脚本会用网站自己的 `RepertoireCore` 检查每一条谱件关联，核对作曲家、原题和作品号。只要有一条不通过，就整批不写。

写入只在各列表末尾追加新记录，不改动原有内容。新作品一律标为「待审核」，并带上 `batch_id`，需要撤回时可以按它查找。年份、简介、来源、音域和难度先留空，之后按需补。

## 6. 上线（须当次授权）

上线仍按 `AGENTS.md` 的约定，等当次授权后再部署。第一批的上线步骤：

1. 用 `git archive HEAD` 导出一份干净副本到 `tmp/`，只把本次发布的文件复制进去，在副本里运行 `tools/build_pages.py`。不在工作区直接重建共享的 `dist/`。
2. 比对副本的 `dist/` 与 HEAD，确认只改动了预期的文件；在工作区跑全套测试。副本缺少 `output/` 下的本地文件，双语标题等 14 项测试在副本里会报找不到文件，属正常。
3. 用临时索引（`GIT_INDEX_FILE`）只提交这些文件，不带入工作区其他未完成的改动；推送 `main` 后，GitHub Pages 自动部署。
4. 正式站是 `https://maotong.me/maotongmusic/`（`maotong.me` 根目录是个人主页）。用曲目库页面的 `RepertoirePage.state.index` 核对全部谱件链接为「可用」。

## 批次记录

| 批次 | 内容 | 状态 |
|---|---|---|
| batch-001-dichterliebe | 舒曼《诗人之恋》Op. 48：整套加 16 首，48 份谱，新增 6 个标签 | 2026-12-18 已上线（提交 a8506bb），作品均为「待审核」 |
| batch-002-schoene-muellerin | 舒伯特《美丽的磨坊女》D. 795：整套加 20 首，23 份谱 | 2026-12-18 已上线，新增 7 个标签，作品均为「待审核」。诗人经用户确认，用 `--poet` 统一著录为 Wilhelm Müller |
| batch-003-vaughan-williams | 沃恩·威廉姆斯《旅行之歌》（整套加 2 首单曲，原有的 The vagabond 挂入）、《生命之屋》6 首、Ten Blake Songs 10 首：21 首作品，21 条谱件关联，新增 8 个标签（「调式写法」为可选）。风格按套曲分别标：《旅行之歌》英国田园乐派；《生命之屋》晚期浪漫主义、英国音乐复兴；Ten Blake Songs（1957，时期 20th-late）只标调式写法 | 2026-12-18 已上线，作品均为「待审核」 |
| batch-004-butterworth | 巴特沃斯《什罗普郡小伙子》A Shropshire Lad：整套加 6 首，2 份整套谱，14 条谱件关联，新增 1 个标签（「青春」）。用到第三批的「对话体」「田园景象」，须在第三批之后导入 | 2026-12-18 已上线，作品均为「待审核」 |
