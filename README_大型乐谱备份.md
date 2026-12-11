# 大型乐谱的原文件备份与恢复

网页部署包仅含公开网页资源，PDF 由 R2 提供。新谱先在 `scores/` 整理，发布后可将 PDF 归档到独立磁盘。Git 保存目录、对象键、文件大小和 SHA-256。后台预览优先使用现有的工作副本，归档谱直接在 R2 打开。

## 归档已发布乐谱

先运行备份命令。工具核对线上目录和 R2 对象，再按 `scores/` 原目录结构复制并校验 PDF，目录和清单快照保存在备份根目录的 `snapshots/`。关闭本地后台后，可用第二条命令复核备份并清理已归档的工作副本。未上传或尚未公开的文件继续保存在 `scores/`。

```powershell
.\.venv\Scripts\python.exe -X utf8 tools\archive_scores.py E:\maotongmusic-archive
.\.venv\Scripts\python.exe -X utf8 tools\archive_scores.py E:\maotongmusic-archive --evict
```

`validate_library.py --strict` 接受清单匹配的归档谱。加上 `--require-local` 可检查整套本地 PDF 是否齐全。对某份谱需要本地文件时，可从备份复制或用下述工具从 R2 恢复。已从 R2 删除的下架谱请从回收站备份恢复。

## 按需恢复单份 PDF

以《舒曼常用艺术歌曲教学曲选》为例，原 PDF 为 164,875,875 字节，保存在用户来源文件夹、本地 `scores/` 和 R2。

- public_id：`2ba98d71-a3f3-56c0-9a9d-6c8c07254d99`
- 本地目录：`scores/乐谱书/曲集/2ba98d71-a3f3-56c0-9a9d-6c8c07254d99.pdf`
- SHA-256：`1f8a6abe57b58620a2d9128898e289d9aa8f83558e26eaf8e5dbbfbe904f02af`

需要在本机恢复该文件时，执行下面的命令。

```powershell
.\.venv\Scripts\python.exe -X utf8 tools\restore_score.py 2ba98d71-a3f3-56c0-9a9d-6c8c07254d99
```

恢复工具只处理指定条目，核对完整文件大小、PDF文件头和SHA-256后才写入正式路径，
不会覆盖不同内容的已有文件，也不需要存储账户凭据。原PDF可由网站正常下载。

多国选集确有不同歌词语言时，使用“多语种”选项；书中只有中文导读或译释，
并不据此把单一原词语言改为多语种。不同声部、移调及选编版本继续分别著录。
