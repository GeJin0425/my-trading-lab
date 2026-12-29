# Cloudflare 看板同步

[GR50 首页](https://gejingr50.pages.dev/) · [CR18 趋势版](https://gejingr50.pages.dev/cr18/) · [UR30](https://gejingr50.pages.dev/ur30/)

在 `master` 上修改 `trading_lab/gr50`、`trading_lab/trend` 或 `trading_lab/ur30` 后，[Publish Trading Lab](https://github.com/GeJin0425/my-trading-lab/actions/workflows/cr18-pages.yml) 会重新构建并同步。手动运行和定时更新走同一流程。新增静态文件时，请同时调整工作流里的文件白名单和复制步骤。只修改现有看板的 HTML、CSS、JS、策略逻辑时无需改 Cloudflare。

1. 原构建先生成 GitHub Pages 公共文件。build.py 只从该目录读取三个看板的文件，重写站内链接，将样式、图标、脚本与当次数据嵌入各自的 HTML。版本号来自该次构建的运行编号和尝试次数。产物与校验清单位于 `boards-v1/`。
2. GitHub Pages 部署成功后，独立的 `sync` 任务请求 Cloudflare 检查更新。请求无上传内容，服务端仅从固定 GitHub Pages 地址读取发布清单和三个文件。校验版本及 SHA-256 后，每个看板分别替换其专用 KV 值。访问者直接从 Cloudflare 读取，无需连接 GitHub。不同节点的更新可能有短暂延迟。
3. 任务逐个读取正式网址，确认三个页面的实际版本。某个看板缺失时，该看板保留上次成功版本，验证会报错。上游沿用了历史数据时，请以页面标注的收盘日为准。

## 检查与恢复

若 GitHub Pages 成功但 `sync` 失败，检查 [清单](https://gejin0425.github.io/my-trading-lab/boards-v1/manifest.json) 和失败的任务日志。临时错误可在最新一次发布中重跑失败的任务。若需要修复代码或退回历史页面，请把修复或回退提交到 master，生成一个更新的发布编号。旧运行编号不能覆盖新发布。

Cloudflare Pages 项目 `gejingr50` 的生产环境绑定 `BOARDS`，对应独立 KV 空间 `gejingr50-boards`。每次同步只更换静态内容。若要改同步服务本身，需另行发布 worker.mjs 为 Pages 的 `_worker.js`，并在 `_routes.json` 中包含 `/`、`/cr18/`、`/ur30/`、`/sync`。保留三个带日期提示的静态备用页面与原有重定向。工作流无需 Cloudflare API 密钥。

在 trading_lab 目录可执行 `python3 -m unittest discover -s pages_sync` 和 `node --test pages_sync/test_worker.mjs`。
