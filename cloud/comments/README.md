# 网站版本留言

2026-11-05 已在三份试点乐谱上线。正式域名的真实验证码和浏览器提交已验证，验收留言经后台通过、隐藏并永久删除，私密链接随后显示已删除。公开目录仍使用此次上线前的乐谱和文献版本。 [GitHub Pages 发布记录](https://github.com/Maotong-Baritone/maotongmusic/actions/runs/42063535379)

乐谱库 `https://maotong.me/maotongmusic/` 的详情按谱本 `public_id` 显示文字留言。首次试点是舒伯特《纺车旁的格丽卿》和勃拉姆斯《摇篮曲》的降 E 大调、F 大调两份谱。正式站只读已发布目录指针 `website/current.json` 中的 `comment_score_ids`，后台同步网站时按当前曲库生成此字段。移除谱本并同步后，旧页面的留言读写也会关闭。已发出的私密管理链接仍可用于撤回。

访客以昵称提交纯文字，待审留言只进入后台。验证 Turnstile 的站点、操作和一次性凭据后，按 UTC 日限制每个网络地址 8 次、全站 120 次，另有每分钟的请求限流。数据库只记录按日变化的地址摘要，定时清理过期计数。私密管理链接中的凭据保存在片段中，数据库只保存其摘要。

本机后台从「投稿审核」旁的「版本留言试点」进入。配置云端审核密钥后，默认显示「网站留言」，也可切换到「本机试点留言」。两者分别存储，旧试点数据和链接继续留在本机。隐藏可送回待审，永久删除或作者撤回会清除在线数据库中的昵称和正文。数据库恢复点按 Cloudflare D1 的留存窗口到期，恢复备份前应核对并重新应用删除记录。 [D1 Time Travel 文档](https://developers.cloudflare.com/d1/reference/time-travel/)

## 发布顺序

1. 用现有 Cloudflare 账号创建独立 D1 `maotongmusic-comments`，将实际数据库 ID 写入 `cloud/comments/wrangler.jsonc`。从 `cloud/comments` 运行 `wrangler d1 migrations apply maotongmusic-comments --remote`。
2. 创建允许 `maotong.me` 的独立 Turnstile widget，将公开 site key 写入 `TURNSTILE_SITE_KEY`。用 `wrangler secret put` 配置 `TURNSTILE_SECRET`、随机 `ADMIN_TOKEN`、独立随机 `RATE_SECRET`。后两项各至少 32 个字符，管理员令牌使用字母、数字、下划线或连字符。配置和发布过程使用现有 Cloudflare 免费资源。
3. 运行 `wrangler deploy`，将留言 Worker 绑定到 `comments.maotong.me`。先验证管理员接口，确认无密钥时返回 401、凭据正确时能读取待审队列。
4. 将 `ADMIN_TOKEN` 同值写入本机 `.env` 的 `COMMENTS_CLOUD_ADMIN_TOKEN`，确认 `COMMENTS_CLOUD_URL=https://comments.maotong.me`，重启管理工具。在本机后台打开「网站留言」，确认能读取队列。请将三项 Worker 密钥保存在各自的私有配置中。
5. 按现有 Pages 流程发布前端。若本机另有未发布资料，以当前线上发布包为底，合入 `index.html`、`score-comment.html`、`css/style.css`、`site-config.json` 的 `scoreComments` 字段及 `js/app.js`、`js/catalog-source.js`、`js/score-comments.js` 的留言改动，保留线上静态目录数据。随后从项目根目录运行 `website_sync.py --publish-comment-scope`，按已上线的曲库更新试点范围。上线后用一条明确标记的测试留言走完提交、待审、公开、隐藏和作者撤回，随后清理测试内容。

暂停新留言可清空 Worker 的 `TURNSTILE_SITE_KEY` 并重新部署，已审核留言和私密管理链接仍可使用。调整试点范围时，更新 `website_sync.py` 中的 `COMMENT_PILOT_IDS` 后运行 `website_sync.py --publish-comment-scope`。

## 本地验证

先在 `cloud/submissions` 运行 `npm ci` 安装仓库已有的 Cloudflare 开发工具，再从项目根目录运行 `node --test cloud/comments/test/worker.test.mjs`。测试使用临时 D1 和模拟的公开指针、验证码响应。云端部署前需用真实域名和真实 widget 验收。
