# 猫瞳音乐乐谱库

这是一个静态乐谱分享网站，并附带仅供本机使用的后台管理工具。

## 乐谱整理与新聊天交接

继续 IMSLP 乐谱整理、审核或批量上传前，请先阅读 [乐谱整理规则与续传交接](README_乐谱整理与续传.md)。其中记录了用户确认的标题/作品号、单乐章、中文声部、分类去重、审核与首页更新规则，以及当前进度和新聊天提示词。勃拉姆斯的最新执行断点另见 [续传交接](imports/johannes_brahms/CONTINUATION.md)。

## 文件夹说明

音乐著作、论文、史料与译释使用独立的 [音乐文献页](literature.html)，书目保存在
`literature.json`，不混入乐谱目录和作曲者字段。分类与续传规则见
[音乐文献整理说明](README_音乐文献.md)。

目录、最新上传、手机卡片及乐谱详情中的作曲家姓名可以点击，打开该作曲家的全部乐谱。
作曲家页面使用 `?composer=<标识>#mainContentArea`，支持刷新、分享和浏览器返回。
点击姓名会清除原来的搜索、分类、语言、编制和收藏限制；进入后仍可继续筛选。
姓名显示、作曲家候选列表、人数统计及精确筛选共用 `js/app.js` 中的作曲家索引。
`COMPOSER_NAME_GROUPS` 记录已核实的同人异名；不要只凭相同姓氏合并作曲家。
共同作曲署名分别提供入口，配伴奏者保留署名但不自动当作作曲者，机构、多人曲集及待核署名保留原资料。
这层姓名归并保留 `data.json` 的原始署名，新增或修正别名时应补充行为测试。

乐谱搜索默认按相关度排序，无搜索词时按最新收录排序；用户仍可选择收录时间、曲名或作曲家排序。
`Op./Opus`、`K./KV`、`BWV`、`D.` 等数字目录号从标题及所属作品中精确匹配，不使用简介里的页码、来源编号或网址命中。
普通关键词按曲名、所属作品、作曲家、编制、简介区分权重，保留重音不敏感、省音与轻微拼写容错。
`js/app.js` 的 `normalizeVoiceType` 统一中英文声部别名的检索和显示；原始 `voice_types` 与语言著录保持不变。
相关回归检查位于 `tests/test_catalog_search.py`。

补充中文标题前请阅读 [双语标题规范（试行）](README_双语标题规范.md)。该规范参考本站既有双语标题，规定原文、中文、编号和版本的位置，以及暂译、别名和译名依据的记录方式；首批 12 个作品先保留在独立的本地试样页，尚未改写正式目录。

- `index.html`、`contact.html`、`css/`、`js/app.js`：网站页面与样式。
- `data.json`、`logs.json`：乐谱资料与更新记录。
- `site-config.json`：公开站点配置，包括乐谱存储地址与对象键策略。
- `storage-manifest.json`：PDF 迁移清单（对象键、文件大小和 SHA-256）。
- `scores/`：新谱与按需恢复的 PDF 工作副本。已发布乐谱可从 R2 预览并备份到独立磁盘，见 [乐谱归档与恢复](README_大型乐谱备份.md)。
- `lyrics/`：歌词与译文数据。
- `img/`：网站图片。
- `admin_tool.py`、`启动管理工具.bat`：本地后台管理工具。
- `submission_store.py`、`db/schema.sql`：投稿审核数据库与结构定义。
- `validate_library.py`：检查资料记录与 PDF 文件是否一致。
- `backup/`：本地备份、删除回收站及待确认文件，不上传到网站。

## 初次使用

1. 建议先创建独立运行环境并安装依赖：

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. 将 `.env.example` 复制为 `.env`，设置后台用户名、密码和密钥。

3. 双击 `启动管理工具.bat` 启动本地后台，浏览器会自动打开登录页；双击 `start_server.bat` 预览网站。

后台默认使用 `127.0.0.1:5000`，可通过 `.env` 中的 `ADMIN_PORT` 修改端口。如不希望启动时自动打开浏览器，将 `AUTO_OPEN_BROWSER` 设为 `0`。

## 本地投稿审核原型

站内用户投稿的云端接收、本地审核及部署方式见 [用户投稿说明](README_用户投稿.md)。以下 `/submit` 页面仍保留为本地原型。

启动管理工具后：

- 投稿页面：`http://127.0.0.1:5000/submit`
- 管理员登录：`http://127.0.0.1:5000/login`
- 投稿审核：登录后打开 `http://127.0.0.1:5000/submissions`
- 乐谱管理：登录后打开 `http://127.0.0.1:5000/manage`，列表默认每页 50 条。
- 批量上传：登录后打开 `http://127.0.0.1:5000/batch-upload`，一次选择多份 PDF，先填写整批默认资料，再逐份修改曲名、作曲家、所属作品、调性和编制。
- 删除恢复：登录后打开 `http://127.0.0.1:5000/trash`。
- 维护仪表盘：登录后打开 `http://127.0.0.1:5000/dashboard`。
- 资料健康明细：登录后打开 `http://127.0.0.1:5000/catalog-health`。仪表盘中的缺失 PDF、未引用文件、未填作品及未填简介数量均可点击查看具体记录和相对路径。
- 重复检查：登录后打开 `http://127.0.0.1:5000/duplicates`，可在同页展开 PDF 对照，并将确认重复的乐谱移入回收站。

在乐谱管理页勾选当前页的记录后，可批量修改分类或语言。批量分类会同步移动 PDF；任何一项失败时会取消整批操作并恢复已移动的文件。

批量上传默认每次最多 30 份 PDF、总大小不超过 500 MB，可在 `.env` 中通过 `BATCH_UPLOAD_MAX_FILES` 和 `BATCH_UPLOAD_MAX_MB` 调整。曲名默认从文件名生成；作曲家、所属作品、调性和编制既可作为整批默认值一键填写，也可逐份覆盖，还能复制上一份资料。歌词可在发布后单独编辑。系统会先校验和暂存全部 PDF，再一次性发布，任何一份失败都会取消整批导入。

投稿 PDF 会先保存到本地私有目录 `private_uploads/`，投稿资料保存在 `submissions.db`。这两个位置均已排除在 Git 之外。管理员通过投稿后，PDF 才会移动到 `scores/`，资料才会写入 `data.json` 并在公开网站显示。

当前原型用于本机开发和流程验证，不应直接暴露到公网。正式上线前还需要接入用户登录、国内对象存储、限流、验证码和文件安全扫描。

## 发布前检查

### 版本留言本机试点

用原有管理员账号登录后，在后台顶部「投稿审核」旁进入「版本留言试点」。如果后台在功能加入前就已启动，先关闭原来的后台窗口，再双击 `启动管理工具.bat`。展开「打开试点乐谱」，任选一份后点详情里的「版本留言」。试点使用本机曲库；留言按具体谱本的 `public_id` 分开，通过审核后才公开在本机预览中。

- 管理员在「已公开」中可以**隐藏**留言。需要重新公开时，进入「已隐藏」送回待审，再审核通过。
- 管理员可以**永久删除**待审、已公开、已隐藏或驳回的留言。留言者也可以打开提交后保存的私密链接，确认撤回。两种操作都会清除昵称和正文。数据库保留留言编号、谱本编号、令牌摘要、时间和删除状态，便于确认删除及安全重试。
- 本机试点数据保存在私有上传目录下的 `comments-preview.sqlite3`。网站留言使用独立的云端队列。配置和发布步骤见 [网站版本留言](cloud/comments/README.md)。

### 日常资料更新：同步网站

后台上传、修改、删除或恢复乐谱后，点击顶部 **☁️ 同步网站**。出现“网站已同步”后，刷新公开网站即可看到最新目录；无需打开 GitHub，也不需要重新部署网页。

网站从 `site-config.json` 的 `catalogSource.manifestUrl` 读取 R2 上的最新版本。一个版本包含乐谱目录、完整更新日志、文献目录和歌词译文。同步程序校验引用的 PDF、上传并公开核验完整版本后，才切换最新版本指针。失败时本地修改保留，尚未切换的线上版本继续可用。本地 PDF 存在时仍校验本地文件。归档谱按存储清单校验 R2 对象，后续可复用已校验且未变化的记录。

同步只公开这些既有公开资料，不会上传数据库、账号、密钥或备份。后台仍仅在本机运行，R2 写入凭据只保存在本机 `.env`。旧的发布版本保存在 R2，本地回执位于已忽略的 `backup/website_sync/`；删除乐谱会移入本地回收站，旧 PDF 不会被该按钮永久删除。

命令行也可运行 `python website_sync.py --execute`；不带 `--execute` 只显示本地同步状态，不写云端。云端已有其他发布者的新版本时会停止覆盖，先核对本地资料再继续。

下面的网页构建和 Git 发布流程用于修改界面、功能及公开静态资源；普通曲库资料增删改使用上面的同步按钮。启用此功能时需先完成一次 R2 目录初始化，再发布网页读取方式的改动。

```powershell
python validate_library.py --strict
python tools/validate_literature.py
python tools/build_pages.py
```

检查通过后，将生成的 `dist/` 与源文件一起提交并推送到 Git。
GitHub Pages 使用 `.github/workflows/deploy-pages.yml`，发布来源设为 **GitHub Actions**。
该流程只检出 `dist/` 并上传这个目录；提交 `dist/` 或发布流程的变更后自动部署，
也可在 Actions 中手动运行。发布前会检查必需资源、公开路径白名单、PDF 排除及文件大小。
Cloudflare Pages 当前未配置构建命令，直接发布仓库中的 `dist/`；
发布目录由 `wrangler.toml` 固定为 `dist`。以后每次修改公开目录，
都要先运行 `python tools/build_pages.py` 并提交更新后的 `dist/`。
该目录只包含公开网页资源，PDF 继续由 `scores.maotong.me` 对应的 R2 存储桶提供，
不会进入两边的网页部署包，也不会触发 Cloudflare Pages 的 25 MiB 单文件限制。
`scores/`、后台代码及备份继续保留在本地或仓库中，不作为网页部署资源。
超过GitHub单文件限制的个别原PDF只保留本地和对象存储备份；其精确排除路径、
指纹与新克隆恢复方法见 [大型乐谱备份与恢复](README_大型乐谱备份.md)。

## 对象存储迁移准备

网站现在通过 `site-config.json` 统一生成 PDF 地址。默认配置仍读取本地 `scores/`，无需对象存储账号，现有网站行为不变。单条目录记录如包含 `storage_key` 会优先使用该键；否则按全局 `keyStrategy` 生成。

扫描全部目录记录和 PDF、计算文件大小与 SHA-256，并生成确定性的迁移清单：

```powershell
.\.venv\Scripts\python.exe tools\build_storage_manifest.py
```

确认现有清单与当前文件完全一致（该命令只检查，不写文件）：

```powershell
.\.venv\Scripts\python.exe tools\build_storage_manifest.py --check
```

清单采用 `scores/<public_id 前两位>/<public_id>.pdf` 作为稳定对象键，与乐谱分类和本地文件名无关，并汇总内容重复的 PDF 数量。将来批量上传并核对哈希后，只需把 `site-config.json` 中的 `baseUrl` 改为对象存储或 CDN 的 HTTPS 根地址，并将 `keyStrategy` 改为 `public_id_sharded`。访问密钥只应保存在本地环境变量中，不得写入站点配置或提交到 Git。

### 安全演练同步

`sync_object_storage.py` 默认只预演，不会写入目标，也永远不会删除目标中的文件。先用本地目录模拟对象存储，并只检查清单前 3 项：

```powershell
.\.venv\Scripts\python.exe tools\sync_object_storage.py --local-dir tmp\object-storage-smoke --limit 3
```

确认计划后，显式加入 `--execute` 才会真正复制。复制完成后重复运行时，大小和 SHA-256 均一致的文件会自动跳过：

```powershell
.\.venv\Scripts\python.exe tools\sync_object_storage.py --local-dir tmp\object-storage-smoke --limit 3 --execute
```

### 同步到 S3 兼容对象存储

当前首选 Cloudflare R2。建议先在 R2 创建 `maotongmusic-scores` 存储桶，再创建仅限该桶的 **Object Read & Write** API Token。Secret Access Key 只显示一次，请直接保存在本机 `.env`，不要粘贴到聊天、`site-config.json` 或 Git：

```dotenv
SCORE_STORAGE_BUCKET=maotongmusic-scores
SCORE_STORAGE_R2_ACCOUNT_ID=<Cloudflare Account ID>
SCORE_STORAGE_REGION=auto
SCORE_STORAGE_ACCESS_KEY_ID=
SCORE_STORAGE_SECRET_ACCESS_KEY=
```

R2 的 API endpoint 会由 Account ID 自动生成为 `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`。如将来迁移到其他 S3 兼容服务，可不填 `SCORE_STORAGE_R2_ACCOUNT_ID`，改填 `SCORE_STORAGE_ENDPOINT_URL` 和对应区域。

先执行只读预演。该步骤会检查远端对象，但不会上传或覆盖：

```powershell
.\.venv\Scripts\python.exe tools\sync_object_storage.py --limit 3
```

小规模预演无误后先上传 3 份并校验。全量同步默认使用 8 个并发任务，可通过 `--workers` 调整：

```powershell
.\.venv\Scripts\python.exe tools\sync_object_storage.py --limit 3 --execute
.\.venv\Scripts\python.exe tools\sync_object_storage.py --execute --workers 8
```

同步可安全地中断和重跑。远端对象只有在文件大小及上传时记录的 SHA-256 元数据均一致时才会被跳过；不一致的对象会在 `--execute` 模式下重新上传。工具不会执行远端删除。

首次测试可临时启用 R2 的 `r2.dev` Public Development URL；它有速率限制，只用于抽查。本站正式下载域名为 `https://scores.maotong.me`，已连接到 `maotongmusic-scores` 存储桶，可使用 Cloudflare 缓存和访问控制。

后台发布新 PDF 时会在检测到完整 R2 凭据后自动同步：先按 `public_id_sharded` 规则上传对象，再通过文件大小和 SHA-256 元数据校验，校验成功后才写入公开目录。管理页的 R2 状态列可以手动重新校验或重试单份文件。将 `SCORE_STORAGE_AUTO_SYNC=0` 可临时恢复为仅保存本地文件；设为 `1` 时若配置不完整，发布会停止并显示错误。

全量同步成功并通过网页抽查之前，不要修改 `site-config.json`，也不要删除本地或 Git 中的 PDF。确认 R2 公开 HTTPS 域名可用后，再将 `baseUrl` 设为该域名，并将 `keyStrategy` 改为 `public_id_sharded`。切换后一段时间仍保留本地 PDF，确认线上稳定后再单独处理 Git 中的历史文件。

## 备份策略

后台每次保存前会自动备份 `data.json`，默认只保留最近 10 份，可在 `.env` 中通过 `BACKUP_KEEP_COUNT` 调整。阶段备份、删除回收站和待确认文件不会被自动清理。

后台保存目录时会串行化写入，并在 `data.json`、`logs.json` 或 SQLite 镜像更新失败时尝试自动回滚。删除的 PDF、歌词和完整乐谱资料会一起保存在回收站，可从后台恢复。

旧的爬虫、批量下载及上传脚本已从当前目录移除；如果以后确实需要，可以从 Git 历史中恢复。
