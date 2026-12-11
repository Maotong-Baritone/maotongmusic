# 用户乐谱投稿

第一版沿用现有 Cloudflare 托管：独立 Worker 与静态投稿页、D1 投稿记录、独立私有 R2 桶；管理员仍在本机审核。无需注册账号，不会自动公开用户文件。

## 当前上线状态（2026-11-04）

正式入口及首页“分享乐谱”导航已上线。真实验证码、上传、R2 校验、本地隔离接收、审核状态回传及匿名访问拒绝均已验证。合成测试稿已驳回，未写入正式曲库。首页发布提交为 `af71b8e9f7740e6727c18d739233f9316f60dd6e`；Worker 当前版本为 `fc617abe-0da0-4a78-a49b-cfd787e53d41`。回执见 `output/user_submissions/`。

本次会话的 Wrangler 登录配置保存在已忽略的 `tmp/wrangler-config/`。再次使用 CLI 时，将 `XDG_CONFIG_HOME` 指向这个目录，或重新运行官方 Wrangler 登录；不要将其内容复制进源码或部署包。

## 用户流程

入口为 `https://upload.maotong.me/`，首页导航提供“分享乐谱”。称呼、联系邮箱、曲名、作曲家、来源／版本及分享授权必填，分类与原文演唱语言可选。仅接受 PDF，单份上限 50MB；默认每个 IP／邮箱每天最多申请5次上传、全站每天100次。当前限制按 UTC 日期计数，申请失败或中途取消可能仍计入次数。

客户端计算 SHA-256，先提交资料并完成 Turnstile 服务端核验，再使用短时令牌将 PDF 流式写入 Worker 绑定的私有 R2 桶。Worker 不把完整 PDF 读入内存。R2 校验文件 SHA-256，服务端检查声明大小、PDF 文件头与结束标记；本地接收时再用 PDF 解析器检查可读性、加密与嵌入附件。此流程不等同于专业恶意软件扫描。

投稿令牌有256位随机熵，数据库仅保存其哈希。查询链接将令牌放在 URL fragment 中，通过 Authorization 请求头查询；公开接口只返回审核状态和意见，不返回联系资料或 PDF。链接应由投稿人私下保管。

未完成的上传一小时后到期，已接收的文件及联系资料保存90天；定时任务到期后删除云端私有文件并清理联系资料，再保留30天的到期提示。已导入本机的审核记录及文件由现有本地备份管理，不会随云端清理而删除。

## 管理员流程

1. 在本机 `.env` 配置 `SUBMISSION_CLOUD_URL=https://upload.maotong.me` 和 `SUBMISSION_CLOUD_ADMIN_TOKEN`，后者须与 Worker 的 `ADMIN_TOKEN` secret 一致。重启本地后台。
2. 登录后台 → 投稿审核 → **接收云端投稿／同步审核状态**。每次最多接收20份；有更多投稿时再次点击。
3. PDF 先写入本地 `private_uploads/`，核对大小、SHA-256 与可读性，SQLite 记录落盘后才确认接收。重复点击不会产生重复记录；网络中断时可重试。
4. 打开投稿详情查看 **本地预审**。接收后后台会排队抽查谱页，整理页数、曲库候选和有谱面依据的字段建议。已有待审稿可点 **生成预审**，识别结束后刷新详情。进入 **核对／修改乐谱资料** 后，可逐项填入建议，再保存并审核。语言遵循 AGENTS.md，附译词不计入作品语言。
5. 通过并保存到曲库后，仍需点击 **同步网站** 发布。驳回或恢复待审核也会更新投稿人的查询状态。状态同步失败时本地操作保留，下次接收时重试。

本地预审最多抽查首两页、中间一页和末页。扫描件识别使用私有投稿目录下 `.tessdata` 中的 [Tesseract 语言数据](https://github.com/tesseract-ocr/tessdata_fast)，例如 `ita.traineddata`。缺少数据时仍会读取 PDF 自带文字。预审仅保存草稿，保留人工确认收录的步骤，运行中无需 Codex 或模型 API。

编辑页的 **一键填入整理建议** 按站内姓名和已登记别名核对作曲家，同时统一曲名、所属作品里的双语分隔和作品号格式。若作曲家有多个候选，可对照谱面后选用。填入结果可在保存前继续修改。

审核通过的记录会将 `submitter_name` 作为公开署名写入曲库；网站在乐谱详情、目录与最新收录卡片中展示。邮箱仍仅保存在私有投稿记录，不进入公开目录。投稿表单明确说明姓名或昵称会公开。历史已通过投稿的署名可用 `python tools/backfill_submitter_credit.py` 预览，确认后加 `--execute` 回填；程序按投稿与目录的双重身份匹配，只补署名，保留现有作品资料。

主站“用户投稿”入口使用 `?view=submissions#mainContentArea`，按公开目录中的非空 `submitter_name` 集中展示已收录投稿。支持原有搜索、分类、语言、编制与排序；清除搜索或筛选后仍保留投稿视图，点击“乐谱库”返回全部资料。待审核、驳回和未发布的投稿不会进入公开目录。

单份 PDF 上限为 95 MiB（99,614,720 字节，约 100 MB），云端配置、表单校验和本地接收保持一致。上传使用原始 PDF 请求体并流式写入 R2，给 Free 域名的 100 MB 单次请求上限留余量，不需要升级 Workers 套餐。`UPLOAD_MAX_MB` 和本地 `SUBMISSION_MAX_MB` 的单位沿用 MiB；如本机 `.env` 显式设置了旧值，需要同步调整。

云端与本机管理员密钥均不得写进网页、公开配置、Git 或聊天。公开曲库与云端待审区使用不同存储桶。

### 后台连接云端失败

Windows 错误10013表示后台进程的网络访问被运行环境拒绝，并不说明电脑断网。由 Codex 等工具启动后台时，不能将继承受限网络环境的进程留作实际后台；需要从具有正常网络访问的环境启动，并通过正在运行的后台完成一次实际接收验证，不能仅以另一个进程的联网测试代替。用户直接双击项目中的“启动管理工具.bat”即可正常启动。重启后需重新登录。

2026-11-04 已修复此前受限后台的启动方式，并通过实际后台完成云端接收1份投稿；记录见 `output/user_submissions/network_fix_verification.json`。文件仍在私有待审核区，正式目录未改动。

## 开发与部署

源代码在 `cloud/submissions/`；前端为 `public/`，正式入口为 `src/worker.js`。`test/preview.mjs` 仅用于本地视觉测试，包含测试验证码注入，不能作为部署入口。

```powershell
cd cloud/submissions
npm ci
npm test
node test/preview.mjs
```

正式部署前在同一 Cloudflare 账号下创建 D1 数据库 `maotongmusic-submissions` 与私有 R2 桶 `maotongmusic-submissions-private`，不启用桶的公开 URL 或自定义下载域名。将数据库 ID 写入 `wrangler.json`，执行 D1 migrations。创建仅允许 `upload.maotong.me` 的 Turnstile widget，将公开 site key 写入 vars、secret key 写入 Worker secret `TURNSTILE_SECRET`。生成独立的随机管理员连接密钥，作为 Worker secret `ADMIN_TOKEN`，同值写入本机 `.env` 的 `SUBMISSION_CLOUD_ADMIN_TOKEN`。

Worker 使用免费套餐，不应自动升级 Workers Paid。D1、R2 和操作次数遵循账号现有计费，私有文件占用也计入 R2 总用量；验证码采用免费 Turnstile。配置缺少任一密钥时，接收接口关闭，不能用测试密钥开放真实投稿。

```powershell
npx wrangler d1 migrations apply maotongmusic-submissions --remote
npx wrangler deploy
```

Worker 配置通过 Custom Domain 连接 `upload.maotong.me`。先验证真实域名的投稿与本地接收，再发布首页导航更新。主网站继续采用现有 `dist/` 发布流程，不迁移曲库和下载域名。部署记录与公开回执可放在 `output/user_submissions/`，不包含任何令牌和联系资料。
