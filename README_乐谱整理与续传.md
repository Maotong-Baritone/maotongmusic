

## 声乐方向与大批下架（2026-11-04，最新授权）

用户在首批试下架后授权继续大量下架纯器乐并从云端删除，随后明确“乐队分部也删掉”。本轮587份（含241份器乐分谱）已下架并逐个核验R2对象删除，释放1,204,651,395字节；加上前23份，累计610份、1,690,337,109字节。当前5447份乐谱、25份文献；保留大型声乐总谱、钢琴声乐谱、钢琴伴奏、人声分谱和混合研究/声乐曲集，9份资料已调整到现有声乐或曲集分类。主页改为三个声乐入口组、12个分类，移除五个纯器乐分类入口，站名保持“征集网站名字中”。本地原件与完整元数据均保留在回收站，恢复上线需重新上传核验R2。详细清单、清理回执与恢复方法见 [声乐方向调整报告](output/instrumental_delisting/2026-11-04/report.md)。不要按历史导入清单或旧dist补回这610份；方向下架不记作版权排除。本节为最新授权，下面的“试下架”段落仅记录前一阶段。

## 纯器乐试下架（2026-11-04，历史阶段）

用户授权先试下架一部分纯器乐，并明确保留大型声乐作品。首批23份（英皇小提琴考级及伴奏16份，另7份纯钢琴/小提琴曲集）已完成公开目录同步与核验；当前6034份乐谱、25份文献。未入本批的乐谱资料全部保持原样，声乐总谱、声乐伴奏及混合曲集保留。本地原文件移入可恢复回收站。用户随后明确授权云端删除：本批23个R2对象已全部删除并逐个核验不存在，共释放485,685,714字节；恢复时需从本地重新上传。详细清单、恢复方法与发布和清理回执见 [试下架报告](output/instrumental_delisting_trial/2026-11-04/report.md)。不要按旧导入清单重新补回这23份，也不要把本轮授权扩展为删除全部器乐。以下2026-11-02的导入优先级继续适用，涉及本批已发布条目的旧限制以本次明确授权为准。

## 最新续传优先级（2026-11-02，用户确认）

今后以声乐作品为主，先忽略纯器乐作品。本轮“大批上传”同步改为优先独唱、重唱、合唱、宗教声乐、声乐总谱及人声分谱；纯器乐作品及其分谱先跳过，保留原有待审状态，不能记为版权排除或删除已发布条目。继续执行原有公版、版本去重、实际谱面及语言著录、整批校验与增量发布规则；不足一批不混入疑点或纯器乐文件。原6000条目标已达到，当前目标是补充合格声乐文件；待审候选数不等于最终可上传数量。原自动化保持暂停，本轮依明确请求手动续传。
# 乐谱整理规则与续传交接

整理日期：2026-09-03。适用项目：猫瞳音乐乐谱库。

这份文件保存此前用户确认的整理偏好和已采用的执行流程，供新聊天接手。第 1–4 节是长期规则，第 5–7 节是当前实现与进度；进度会变化，续传前必须重新核实。

阅读本文件不代表立即开始上传。以用户本次请求为准：只讨论、审查或整理文档时，不下载、发布或修改自动化。后续新要求优先；本文不替代工具权限、版权检查或必要的用户确认。

## 新聊天怎么使用

可以直接把下面这段发给新聊天；如果只想检查进度，把“继续上传”改成“只核查进度，先不执行”：

> 请完整阅读项目根目录的 `README_乐谱整理与续传.md`，再读 `imports/johannes_brahms/CONTINUATION.md` 和相关批次的 `publication.json`。按已经确认的整理规则继续上传剩余合格的勃拉姆斯乐谱。先核对实际目录、审核清单、Git 状态、线上发布状态以及原任务的续传自动化，避免重复上传或两个任务同时发布。常规合格批次无需重新逐批问我；存在新分类、未解决的谱面/版权疑点或超出既有范围的问题时暂缓并说明。单曲、乐章、分册必须使用准确的独立标题，保留作品号，声部中文简写，分类标签不重复；每批同步首页更新，完成线上核验后再报告上线。不要把未提交的其他开发文件顺带发布，也不要绕过站点或工具的安全限制。

不要假设新聊天已经读过旧聊天；请明确让它阅读这些文件。

## 1. 用户已经确认的条目整理规则

### 1.1 标题、作品号与所属作品

- 沿用网站已有的简洁命名方式，保留可靠的原文作品名，不擅自给全部作品另造中文译名。
- 勃拉姆斯的标题必须带作品号，如 `Op. 116`；有具体曲号时带 `No. 1` 等。没有 Op. 号而有 `WoO`、`Anh.` 等目录编号时保留实际编号，不编造 Op. 号。
- 完整作品用总标题。独立单曲、乐章、选段、分册用实际内容的独立标题；“所属作品”字段保留总标题以便归组。
- 多首选段注明编号范围；不完整片段注明范围/片段编号；上下册或 Book I / Book II 不得同名。不能仅凭文件名中的数字猜乐章号。
- 长题辞、诗句、出版说明、校订说明放详情，不挤进标题或灰色标签。
- 完整作品的多个不同版本、分谱、钢琴缩编谱要能区分实际版本和文件范围，不能全部写成无法辨认的同名条目。

| 文件实际内容 | 标题示例 | 所属作品 |
| --- | --- | --- |
| Op.116 全部七首 | `7 Fantasien, Op. 116` | 完整作品无需重复总名 |
| Op.116 第一首独立文件 | `No. 1 Capriccio. Presto energico, Op. 116` | `7 Fantasien, Op. 116` |
| Op.35 第一册 | `Variations on a Theme by Paganini, Op. 35, Book I` | `Variations on a Theme by Paganini, Op. 35` |
| Op.35 第二册 | `Variations on a Theme by Paganini, Op. 35, Book II` | 同上 |

### 1.2 调性

- 有可靠依据才填写；不明时留空并记录疑点，不凭印象补齐。
- 使用现有中文写法，如 `C大调`、`降B大调`、`升f小调`、`d小调`、`a小调`，调性单列。
- 单曲写本曲调性，不能继承整套作品的调性。跨多个调性的曲集不要强行套一个调。
- 移调谱、高低声版本必须核对当前 PDF；常见原调不一定是这份谱子的调。
- 页面说明、标题和实际谱面有冲突时核实，详情写明差异和依据，不能悄悄修改原谱。

### 1.3 声部与编制：中文、简短、与这份文件相符

- `piano` 写“钢琴”；独奏钢琴谱可写“钢琴独奏”；声乐加钢琴写“声乐、钢琴”。
- 重唱写“二重唱、钢琴”“四重唱”等，或写清实际声部；不堆砌不必要的说明。
- 分谱写“小提琴分谱”等，钢琴缩编/伴奏文件按实际内容写“钢琴谱”等；总谱用“小提琴、管弦乐”“管弦乐总谱”等简写。
- 不在列表灰色标签中罗列“2支长笛、2支双簧管、4支圆号……”这种长编制。确有价值的完整配器放详情。
- 区分原作编制和当前 PDF 的实际编制，不能给钢琴改编谱贴一整串原作管弦乐编制。
- 简短不等于丢失必要区分：独奏/四手联弹/双钢琴、总谱/分谱/缩编谱等仍需准确表达。

### 1.4 分类、子分类和语言

- 优先沿用网站已有分类；确需新增分类时告诉用户，不自行扩充分类体系。
- 一级分类已经是“艺术歌曲”，后面不要再显示灰色“艺术歌曲”。法国艺术歌曲也不要额外标“香颂”；法语写在语言字段。
- 不新增“声乐重唱”分类。艺术歌曲的二重唱、四重唱等仍归“艺术歌曲”，靠中文编制说明几重唱或声部。
- 真正的合唱作品、宗教声乐、歌剧重唱等仍按实际内容放入现有相应分类，不把所有多人演唱都归艺术歌曲。
- 子分类保留有用的曲式信息，例如“器乐独奏”下面的“变奏曲”“奏鸣曲”，不是删除所有灰色分类标签。
- 无歌词的器乐作品，歌词语言字段留空，不写“无歌词”；网页若用 `-` 表示空值，不把它当成歌词语言存入。

当前后台允许的一级分类（以 `admin_tool.py` 中 `ALLOWED_CATEGORIES` 的实际定义为准）：歌剧咏叹调、歌剧重唱、宗教声乐作品、艺术歌曲、音乐剧选段、合唱作品、音乐会咏叹调/世俗康塔塔、声乐套曲、乐谱书/曲集、器乐独奏、器乐分谱、室内乐、歌剧总谱、管弦乐/交响曲、协奏曲总谱、宗教声乐作品总谱、其他。

### 1.5 完整曲集、目录与原文件

- 完整 PDF 保留来源原始字节，不自动拆谱、重排、删封面或广告；另有独立单曲 PDF 时，按独立标题收录。
- 多乐章/多首完整文件的详情补充内容目录及实际 PDF 起始页，便于寻找单个乐章。
- PDF 页码与谱面印刷页码分开说明；注意封面、校订报告、前言以及两个乐章同页开始的情况。
- 原谱误标时保留原文件，网站元数据使用核实后的信息并注明。例如已发布 Op.119 No.3 的 PDF 标题误写 A Minor，实际核实为 C大调，详情已说明。
- 来源文件本身经过滤处理时如实记录，不能称为“未经处理原始扫描”。已发布 Op.24 来源文件名含 `filter`，详情已标明，下载后未改动字节。

## 2. 审核方式：先确认规则，再集中处理疑点

用户不希望逐页审核上百页候选。已采用“代表性规则样例 → 按作品/版本分组 → 集中处理疑点 → 必要时逐文件编辑”的流程。

- 样例用于确认整理风格，不等于批准全部文件；“无警告”也不等于已经核对谱面。
- 分组批量修改仅适用于确实共享信息的文件。不同调性、乐器声部、改编者或文件范围不能机械套用同一字段。
- 暂缓保留记录，不删除；版本分组不合并、不删除 PDF。
- 只读批次报告应能看见：拟用标题、所属作品、调性、分类/子分类、中文编制、语言、文件范围/页数、来源链接/文件号、版本与许可、疑点及拟修改内容。
- 大规模变更规则时，先展示代表性样例和影响范围，避免发布后再大规模返工。
- 用户已确认当前风格并授权继续常规合格批次，不需每批重复询问。未解决的谱面疑点、新分类、特殊许可、排除项或冲突不因“都可以上传”而自动通过。

本地审核入口及各按钮含义见 [勃拉姆斯预审说明](imports/johannes_brahms/README.md)。审核修改的主清单是 `manifest.json`；`review_catalog.csv` 只是导出快照，修改 CSV 不会写回审核页面。

## 3. 下载、版本筛选与谱面检查

以下为已采用的执行流程；继续时保持这些质量检查，不把它们当成仅凭元数据就能跳过的步骤。

1. 优先在作品中选一份清晰完整版本，再补有用的独立单曲。不要把同版的重复扫描全部上传。
2. 依据 IMSLP 文件号、稳定的站内 `public_id` 和内容 SHA256 排查重复；不同调性/编制/版本不能只因同名就合并。
3. 作曲家本人改编可在核实后按实际版本整理；第三方或未确认改编保持当前待审/排除规则，不能批量解除限制。
4. 使用匿名正常流程，遵守站点等待时间、频率限制与许可条件。只用实际观察到且正常放行的下载地址；不猜隐藏地址，不绕过登录、付费、验证码、版权检查或工具安全停止。
5. 下载至隔离暂存目录，保留实际来源地址、文件号、文件名、出版/编订信息、许可说明、页数、文件大小和 SHA256。确认下载物真的是 PDF，而非网页或缩略图。
6. 解析文件结构并渲染所有页。清晰、元数据明确的单曲先查看全部页面接触表，重点放大首尾页和任何异常页；合集、手稿、模糊扫描、版本冲突或疑点文件再逐页放大核查。始终检查完整性、标题/册号/单曲范围、各乐章起始页、调性和实际编制，并保留检查记录。
7. 元数据有错时记录修改前后值、依据、备份与并发校验，只修改本批明确的条目；不全局覆盖用户已经编辑过的资料。

## 4. 发布流程与完成标准

“下载完成”“已批准”“已上传 R2”“本地目录已写入”“网站已上线”是不同状态，不能混报。

1. 先读当前交接、审核清单及发布回执，核对本地/线上和 Git 状态；确认没有另一个任务同时写库或发布。
2. 若上批已写目录但尚未完成部署/验证，先收尾该批，再进行下一批正式目录写入。
3. 每次选择明确、有界的小批文件号；完成暂存核查、只读报告和发布预览，再执行正式写入。
4. 备份相关清单、公开 JSON 和数据库。仅上传本批文件；遇远端同键不同内容停止处理，不覆盖冲突对象。
5. 逐份公开下载并比对 SHA256，通过后同步 `scores/`、`data.json`、`storage-manifest.json`、本地数据库，以及首页 `logs.json`。
6. 每个新增发布批次要有独立首页更新记录，数量按实际新增文件/条目计算；不要混用作品数、文件数和 PDF 页数。这是此前哈恩上传遗漏后用户特别要求的事项。
7. 检查旧目录、旧动态和原投稿未被改坏，运行适当测试和目录/存储一致性检查。
8. 按既有授权，只提交本批新 PDF 及必要的 `data.json`、`logs.json`、`storage-manifest.json`；正常推送 main，等待 GitHub Pages 部署成功。不能把未提交的其他开发工作顺带提交，不能强推或重置用户改动。
9. 比对线上 JSON，检查列表/搜索、单曲或册号标题、调性、中文标记、详情、预览/下载和首页动态；完成后才在本批 `publication.json` 设置 `website_status=verified_live`。
10. 更新续传交接并报告实际新增数量。失败或等待时保存准确断点，不宣称完成，不盲目重新上传整个批次。

详情简介采用简短的结构化信息：保留来源、版本/出版者、编者、文件范围或页码、编制、语言和已发现的异常。普通文件不反复写“原PDF未改、逐页连续、标题相符”等低信息量句子；只有确有缺页、误标、合集定位或版本疑点时增加详细说明。

## 5. 当前进度快照（2026-09-21）

本节依据实际目录和四十三份批次回执更新；接手时继续核对是否已有新批次。

- 网站：[猫瞳音乐乐谱库](https://maotong.me/maotongmusic/)，PDF仍使用 `https://scores.maotong.me`。
- 本地正式目录 3,731 条；勃拉姆斯本轮批准 322 份，线上回执确认 322 份。最近一批状态 `verified_live`。
- 预审161个作品页、3,486个去重候选；待审 2,024、排除 1,138、暂缓 2、批准 322。待审数包含重复版本，不等于待上传文件数。
- 原始submissions.db保留1条原投稿；旧目录、旧动态、旧存储记录及原投稿均已与批次备份核对。
- 哈恩已有此前成果，不从头重发，不编造累计数量。

| 批次 | 份数 | 状态及回执 |
| --- | ---: | --- |
| Op.116 | 8 | [verified_live](imports/johannes_brahms/staging/op116/publication.json) |
| Opp.117–119 | 10 | [verified_live](imports/johannes_brahms/staging/opp117-119/publication.json) |
| Opp.10、76、79 | 11 | [verified_live](imports/johannes_brahms/staging/opp10-76-79/publication.json) |
| Opp.1、2、4、5 | 4 | [verified_live](imports/johannes_brahms/staging/opp1-2-4-5/publication.json) |
| Opp.9、21、24、35 | 6 | [verified_live](imports/johannes_brahms/staging/variations-op9-21-24-35/publication.json) |
| WoO 4、5、6 与 Opp.18b、39 | 5 | [verified_live](imports/johannes_brahms/staging/woo4-6-op18b-39/publication.json) |
| WoO 5 No.2、Op.39 No.15 | 2 | [verified_live](imports/johannes_brahms/staging/woo5-op39-singles/publication.json) |
| 管风琴 WoO 7–10、Op.122 | 5 | [verified_live](imports/johannes_brahms/staging/organ-woo7-10-op122/publication.json) |
| 5 Studies, Anh.1a/1 | 4 | [verified_live](imports/johannes_brahms/staging/studies-anh1a1/publication.json) |
| 3 Duets, Op.20 | 1 | [verified_live](imports/johannes_brahms/staging/three-duets-op20/publication.json) |
| 4 Duets, Op.28 | 2 | [verified_live](imports/johannes_brahms/staging/four-duets-op28/publication.json) |
| 4 Duets, Op.61 | 1 | [verified_live](imports/johannes_brahms/staging/four-duets-op61/publication.json) |
| 5 Duets, Op.66 | 1 | [verified_live](imports/johannes_brahms/staging/five-duets-op66/publication.json) |
| 4 Ballades and Romances, Op.75 | 1 | [verified_live](imports/johannes_brahms/staging/four-ballades-romances-op75/publication.json) |
| 3 Quartets, Op.31 | 1 | [verified_live](imports/johannes_brahms/staging/three-quartets-op31/publication.json) |
| 3 Quartets, Op.64 | 1 | [verified_live](imports/johannes_brahms/staging/three-quartets-op64/publication.json) |
| Op.14完整谱及低声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op14-complete-and-singles/publication.json) |
| Op.32高声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op32-high-voice-singles/publication.json) |
| Op.57高声部单曲 | 8 | [verified_live](imports/johannes_brahms/staging/op57-high-voice-singles/publication.json) |
| Op.58高声部单曲 | 8 | [verified_live](imports/johannes_brahms/staging/op58-high-voice-singles/publication.json) |
| Op.59高声部单曲 | 8 | [verified_live](imports/johannes_brahms/staging/op59-high-voice-singles/publication.json) |
| Op.63高声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op63-high-voice-singles/publication.json) |
| Op.69高声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op69-high-voice-singles/publication.json) |
| Op.70与Op.71高声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op70-op71-high-voice-singles/publication.json) |
| Op.85与Op.106高声部单曲 | 11 | [verified_live](imports/johannes_brahms/staging/op85-op106-high-voice-singles/publication.json) |
| Op.43与Op.72高声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op43-op72-high-voice-singles/publication.json) |
| Op.48高声部与Op.107声乐钢琴单曲 | 12 | [verified_live](imports/johannes_brahms/staging/op48-op107-singles/publication.json) |
| Op.86与Op.96高声部单曲 | 10 | [verified_live](imports/johannes_brahms/staging/op86-op96-high-voice-singles/publication.json) |
| Op.94高声部与Op.95声乐钢琴单曲 | 12 | [verified_live](imports/johannes_brahms/staging/op94-op95-peters-singles/publication.json) |
| Op.19与Op.105高声部单曲 | 10 | [verified_live](imports/johannes_brahms/staging/op19-op105-high-voice-singles/publication.json) |
| Op.3与Op.7高声部单曲 | 12 | [verified_live](imports/johannes_brahms/staging/op3-op7-high-voice-singles/publication.json) |
| Op.46与Op.47高声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op46-op47-high-voice-singles/publication.json) |
| Op.49与Op.84高声部单曲 | 10 | [verified_live](imports/johannes_brahms/staging/op49-op84-high-voice-singles/publication.json) |
| Op.97与Op.121高声部单曲 | 10 | [verified_live](imports/johannes_brahms/staging/op97-op121-high-voice-singles/publication.json) |
| Op.32低声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op32-low-voice-singles/publication.json) |
| Op.57低声部单曲 | 8 | [verified_live](imports/johannes_brahms/staging/op57-low-voice-singles/publication.json) |
| Op.58低声部单曲 | 8 | [verified_live](imports/johannes_brahms/staging/op58-low-voice-singles/publication.json) |
| Op.59低声部单曲 | 8 | [verified_live](imports/johannes_brahms/staging/op59-low-voice-singles/publication.json) |
| Op.63低声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op63-low-voice-singles/publication.json) |
| Op.69低声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op69-low-voice-singles/publication.json) |
| Op.71与Op.72低声部单曲 | 10 | [verified_live](imports/johannes_brahms/staging/op71-op72-low-voice-singles/publication.json) |
| Op.85与Op.86低声部单曲 | 12 | [verified_live](imports/johannes_brahms/staging/op85-op86-low-voice-singles/publication.json) |
| Op.94与Op.95低声部单曲 | 12 | [verified_live](imports/johannes_brahms/staging/op94-op95-low-voice-singles/publication.json) |
| Op.46与Op.47低声部单曲 | 9 | [verified_live](imports/johannes_brahms/staging/op46-op47-low-voice-singles/publication.json) |

最近第四十四批一次新增9份、共34页Op.46与Op.47的Peters低声部移调版独立歌曲谱。全部页面已自动解析、渲染并通览接触表，首尾、标题、速度、德语和低声部、钢琴编制均已核对；九份公开PDF哈希、简洁详情、预览和首页动态已验证。Op.116另3份完整版本仍仅暂存。

最近批次部署提交 `a8d879f1e340816fa925946ec9a9dee554586de3`，Pages run `35631452388`。最近批次线上时间以回执为准。208项测试通过；严格目录与存储检查均通过。全局审核字段catalog_and_storage_published不等同于单批线上状态，以publication.json为准。

### 断点与下一步

当前受支持CUA浏览器可以可靠读取URL及正常等待后的可见下载链接，先前旧工具的识别问题已通过正常受支持流程解决。作者归属存疑的Anh.IV/2两份候选已暂缓，未下载或发布。

后续按用户确认的效率规则，继续把明确公版、元数据清楚且无重复疑点的实际文件合并成每批约8–12份，并且整批只部署一次。Op.46与Op.47低声部九份已完成线上核验；下一轮继续筛选其他清晰候选，`4 Quartets, Op.92` 的完整版本及独立声部分谱仍按复杂项目逐份判断。普通清晰单曲按全部页面接触表加首尾页重点检查，疑点文件再逐页放大。艺术歌曲类别必须继续使用显式类别和编制白名单。详见 [CONTINUATION.md](imports/johannes_brahms/CONTINUATION.md)。若最新批次还未verified_live，先收尾再写下一批目录。

## 6. 新任务接手与现有自动化

- 当前任务用户已明确回复“同意”，并在2026-09-04要求将间隔缩短为每10分钟；授权自动下载、上传、更新目录数据库并发布网站，全部合格作品完成并验证后停止。之前的审批阻塞已解决。详见 [审批解决记录](imports/johannes_brahms/automation-resume-block-20260903.json) 和 [用户授权记录](imports/johannes_brahms/automation-consent-record.json)。授权时累计46份已上线，此后按最新批次回执继续，无需重复询问同一授权。
- 现有每10分钟计划“勃拉姆斯乐谱逐批续传”，ID `automation`，已从原任务迁移到本任务 `01a068a2-4df2-7162-9c46-577b73d96e20`；当前保存状态 `ACTIVE`，以实时工具查询为准。
- 主动发布期间暂停以避免并发，交接完成后恢复同一计划。不要创建重复计划或替换为后台循环/系统定时器。
- 用户已授权每10分钟检查并处理下一批常规合格文件。全部完成且线上验证通过后停用；只剩必须由用户决定的例外则暂停并报告。
- 无变化保持安静；新增批次上线、失败/需要用户操作、全部完成时通知。
- 本地任务依赖电脑开机、联网、应用运行且不睡眠。

## 7. 文件位置、实现边界与保护要求

| 文件/目录 | 用途 |
| --- | --- |
| [README.md](README.md) | 项目通用使用说明；其中历史迁移说明不替代当前配置 |
| [CONTINUATION.md](imports/johannes_brahms/CONTINUATION.md) | 最新批次进度、候选、断点与下一步 |
| [勃拉姆斯预审说明](imports/johannes_brahms/README.md) | 审核页面操作方式、导入范围 |
| `imports/johannes_brahms/manifest.json` | 审核主清单、来源、人工编辑、决定与稳定 ID |
| `imports/johannes_brahms/review_catalog.csv` | 生成的导出快照，不是审核数据库 |
| `imports/johannes_brahms/staging/<批次>/` | 原 PDF、暂存清单、`inspection.json`、只读 `review.html`、`publication.json` |
| `data.json` / `logs.json` | 正式目录 / 首页动态 |
| `storage-manifest.json` / `site-config.json` | 存储键及哈希 / 实际公开存储配置 |
| `submissions.db` | 本地数据库；保留原投稿，禁止公开提交 |
| `backup/import_publications/` | 本地发布恢复材料，禁止公开提交 |

实现注意：

- `tools/publish_brahms_op116.py` 已参数化 `PublicationBatch`，但默认仍为首批 8 份，默认类别仅器乐独奏；不要盲跑默认脚本来发布新批次。
- `tools/brahms_late_piano_batch.py` 的来源检查要求批次显式允许的类别与编制、无警告、明确 Public Domain 和 eligible。默认仅器乐独奏/钢琴独奏；管风琴和艺术歌曲批次均用具体白名单限定，下载与发布都检查，73项相关勃拉姆斯测试通过。其他新类型仍须有界适配并测试，不能删除限制来强行上传声乐、室内乐或总谱。
- 后续批次封装分别在 `tools/brahms_piano_continuation.py`、`tools/brahms_early_piano_batch.py`、`tools/brahms_variations_batch.py`；复用前核对文件号和批次范围，不重复执行已完成批次。
- `tools/render_brahms_late_piano.py`、`tools/report_brahms_late_piano.py` 用于渲染和报告，报告需区分完整作品、单曲、选段/分册。
- 通用存储同步工具的执行模式可能覆盖不同内容对象，不可用未经预览的全量同步代替本批有限发布。
- 工作区有大量未提交的后台/预审开发文件；保留它们。`scores/` 仍保留本地及 Git 中的 PDF，不擅自清理或做存储迁移。
- 不打印或复制 `.env`、凭证、令牌、私有数据库和备份到聊天、README、Git 或网站。不要为了检查而导入真实环境的 `admin_tool.py`，它可能触发同步；测试须使用隔离的临时绝对数据库路径。
- 不擅自重启/关闭用户正在使用的后台服务。工具、依赖路径和登录状态会变化，新聊天应检查当前环境，不照抄旧聊天内部会话句柄。

在项目根目录可先进行以下检查；测试仍须遵守隔离数据库要求：

```powershell
git status --short
git rev-parse HEAD
.\.venv\Scripts\python.exe -X utf8 validate_library.py --strict
.\.venv\Scripts\python.exe -X utf8 tools/build_storage_manifest.py --check
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

维护约定：每批结束更新 `CONTINUATION.md` 和本批回执；本文件的进度快照如需更新，连同日期更新。长期整理规则有新决定时更新第 1–4 节并注明变化，不把候选建议写成用户已经批准的规则。


## 2026-10-31：当前增量发布方式

用户要求继续更新时只部署新增内容。现行前端通过 `https://scores.maotong.me/website/current.json` 读取目录快照：目录批次只上传本批新PDF及必要的JSON快照/指针，旧PDF不重传，不触发Pages整站部署；需要保留全部旧目录、动态、存储和原投稿。只有前端静态资源修改才更新dist；不要把scores或根项目数GB文件打包进dist。每批仍单独一次范围受限的Git提交推送，避免混入其他任务的现存脏文件内容。详见CONTINUATION第83/84批及相应incremental-sync.json。第83/84批共25份90页均已verified_live。


2026-10-31续记：第85/86批新增22份器乐分谱、34页均已verified_live，目录/数据库5916条、动态234条。仅新增PDF4,735,873字节和两份必要JSON快照/指针，旧PDF重传0份、Pages部署0次；详见CONTINUATION最新两节及对应回执。保留已有历史storage未引用条目，不擅自删除。


2026-10-31续记：第87批Ave Maria Op.12独立器乐分谱10份15页已verified_live，目录/数据库5926条、动态235条；仅新增PDF1,015,314字节与必要JSON快照/指针，旧PDF重传0份、Pages部署0次。最新断点见CONTINUATION第87批和batch87回执。


2026-10-31续记：第88批Op.17两圆号与竖琴、Op.91中提琴原版分谱4份18页（含3页馆藏前置页）已verified_live；目录/数据库5930、动态236。仅新增PDF2,266,566字节及5,835,567字节JSON快照和275字节指针，旧PDF重传0份、Pages部署0次。Op.17正文从PDF2开始、实际页脚6134与来源组10595已区分；详见CONTINUATION第88批和batch88回执。


2026-10-31续传断点：第89批仅暂选Op.120两首奏鸣曲4份独立分谱，未实时核验/下载/上传。浏览器与JS工具均在初始化时报找不到路径，正式重置后仍失败；见CONTINUATION第89节和batch89 source-checkpoint.json。当前曲库5930份、第88批verified_live不变；恢复工具后先续此候选批，并再次核对另一任务与同步状态。


2026-10-31续记：第89批Op.120两首奏鸣曲的单簧管/中提琴原版分谱4份30页已verified_live，浏览器工具故障已恢复；覆盖上一条“未核验/下载”历史断点。目录/数据库5934、动态237；新PDF2,102,530字节、JSON快照5,840,461字节及275字节指针，旧PDF重传0份、Pages部署0次。唯一范围受限提交a5c41e4898699698d5e05fef3ec78eab57e13f24已推送，实际预览/下载及独立动态通过；详见CONTINUATION第89批与batch89回执，不重复本批操作。原自动化仍PAUSED，剩余候选未完。


2026-11-01续记：第90批Op.80木管独立分谱10份28页已verified_live，目录/数据库5944、动态238。28页全数解析渲染，清晰单乐章分谱逐份看全页接触表并放大首尾；实际谱面为B&H Orchester-Bibliothek3208、Wiesbaden–Leipzig–Paris未标年份重印。新PDF6,570,816字节、JSON快照5,851,352字节及275字节指针，旧PDF重传0份、Pages部署0次。十份网页预览/下载和独立动态通过；唯一提交d517145d1c08517c2c39f6fd138618ad0c1aa992已推送，保留所有其他用户改动。详见CONTINUATION第90批与batch90回执，不重复操作；剩余候选未完，本轮未改变原自动化。


2026-11-01续记：第91批Op.80铜管及定音鼓分谱12份25页已verified_live；目录/DB5956、动态239、文献25、投稿1。新PDF4,753,798字节及必要JSON快照/指针一次上传，超时恢复未重复上传。旧PDF重传0、Pages部署0。唯一提交187da38c9d4bc6bdf3798b11575acff26cd4fc7a已推送；详见CONTINUATION第91批及回执。用户新目标至少6000条，尚差44，继续有界候选批；不重复本批。


2026-11-01续记：第92批12份47页已verified_live，目录/DB5968、动态240、文献25、投稿1。新PDF7,444,630字节和必要JSON快照/指针，仅本批增量提交1021ef0b4e8ae24da931903da4669ef59cc1050e已推送；旧PDF重传0、Pages部署0。详见CONTINUATION第92批及回执，不重复操作。目标至少6000条尚差32条。


2026-11-01续记：第93批12份56页已verified_live，目录/DB5980、动态241、文献25、投稿1。新PDF3,530,317字节和必要JSON快照/指针，仅本批增量提交b2d6c8c42f49ded7c36dcaa42c9334da44fc4915已推送；旧PDF重传0、Pages部署0。详见CONTINUATION第93批及回执，不重复操作。目标至少6000条尚差20条。


2026-11-01续记：第94批12份47页已verified_live，目录/DB5992、动态242、文献25、投稿1。新PDF3,165,434字节和必要JSON快照/指针，仅本批增量提交c9851d3ffc56da51a7578ab6861efa81105376e7已推送；旧PDF重传0、Pages部署0。详见CONTINUATION第94批及回执，不重复操作。目标至少6000条尚差8条。


2026-11-02续记：第95批8份41页已verified_live，目录/DB6000、动态243、文献25、投稿1。新PDF2,760,850字节和必要JSON快照/指针，仅本批增量提交3e1c91e2174bac0af108d13a9fd54b4c892ee4a3已推送；旧PDF重传0、Pages部署0。详见CONTINUATION第95批及回执，不重复操作。目标至少6000条尚差0条。


2026-11-02续记：第96批8份45页已verified_live，目录/DB6008、动态244、文献25、投稿1。新PDF2,729,567字节和必要JSON快照/指针，仅本批增量提交5d33802e28ef211d7120705f91709bdbfd67a401已推送；旧PDF重传0、Pages部署0。详见CONTINUATION第96批及回执，不重复操作。勃拉姆斯累计708份文件，当前索引待审1546个、暂缓3个；原6000条目标已达到。


2026-11-02续记：第97批8份43页已verified_live，目录/DB6016、动态245、文献25、投稿1。新PDF3,766,386字节和必要JSON快照/指针，仅本批增量提交851c7cb7e5a8557442b1fed2484b3b1fe21cd4be已推送；旧PDF重传0、Pages部署0。详见CONTINUATION第97批及回执，不重复操作。勃拉姆斯累计716份文件，当前索引待审1538个、暂缓3个；原6000条目标已达到。


2026-11-02续记：第98批11份61页已verified_live，目录/DB6027、动态246、文献25、投稿1。新PDF4,987,633字节和必要JSON快照/指针，仅本批增量提交67ca12e9c04ec3d6c20ef3bb4b44a21c0491345e已推送；旧PDF重传0、Pages部署0。详见CONTINUATION第98批及回执，不重复操作。勃拉姆斯累计727份文件，当前索引待审1527个、暂缓3个；原6000条目标已达到。


2026-11-02续记：第99批11份91页已verified_live，目录/DB6038、动态247、文献25、投稿1。新PDF12,321,792字节和必要JSON快照/指针，仅本批增量提交bd8d12e9dad657d7ae87f00e2a3e084142c1565c已推送；旧PDF重传0、Pages部署0。详见CONTINUATION第99批及回执，不重复操作。原6000条目标已达到；后续声乐优先、纯器乐暂缓，勃拉姆斯738份，全部索引待审1515（含器乐）、暂缓4。


2026-11-02续记：第100批8份171页已verified_live，目录/DB6046、动态248、文献25、投稿1。新PDF25,060,416字节和必要JSON快照/指针，仅本批增量提交505b3795f1844d42fb18676af018de35992f9e8a已推送；旧PDF重传0、Pages部署0。详见CONTINUATION第100批及回执，不重复操作。原6000条目标已达到；后续声乐优先、纯器乐暂缓，勃拉姆斯746份，索引待审1507（含器乐）、暂缓4。


2026-11-03续记：第101批8份73页已verified_live，目录/DB6054、动态249、文献25、投稿1。新PDF33,109,596字节和必要JSON快照/指针，仅本批增量提交53ca168ef8a05860fef4b519d7cd67dda700c6bb已推送；旧PDF重传0、Pages部署0。详见CONTINUATION第101批及回执，不重复操作。原6000条目标已达到；后续声乐优先、纯器乐暂缓，勃拉姆斯754份，待审1499（含器乐）、暂缓4。


2026-11-19续记：按用户要求撤回第102批7份勃拉姆斯声乐手稿（25页）。本批目录/数据库记录和一条首页动态已撤回，7个R2原PDF均核验删除，公开链接返回404，本地原件留档。现有7123份乐谱、勃拉姆斯536份、文献27份、原投稿6条、首页动态353条。此批Git提交、推送和Pages部署均未发生。后续优先收录清晰的公版声乐印刷谱，难辨手稿跳过。


2026-11-19续记：第103批按印刷谱优先的流程发布5份勃拉姆斯声乐谱，共93页、10,298,214字节。线上共7128份乐谱，其中勃拉姆斯541份。仅同步新PDF和R2目录增量；三个公开JSON已按本批增量提交并推送，未触发Pages部署。详见CONTINUATION第103批及发布回执。


2026-11-19续记：第104批上线7份公版声乐首版（186页，38,701,786字节），四套二重唱、两套四重唱及《月夜》WoO 21。线上7135份，其中勃拉姆斯548份。逐份核验公开哈希、预览响应，网页抽查三种谱型。旧谱零重传，Pages零部署。详见第104批交接。


2026-12-10续记：第105批已上线11份勃拉姆斯公版声乐谱，共336页、57,154,478字节。含《凯旋之歌》总谱及声乐钢琴谱、《爱之歌圆舞曲》上下册和7份其他声乐谱。线上7146份，其中勃拉姆斯559份。旧谱零重传，Pages零部署。详见第105批交接。
