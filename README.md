# cuotimiao（错题喵）

桌面宠物形态的错题本：把题目图片拖到桌宠身上（或直接手动录入）→ 识别题干与答案 → 补充自己的注意点 → 入库；
之后可以用自然语言查询、修改，并按间隔重复复习。

## 项目演示

> 截图基于 `python -m app.seed` 的演示数据。

<table>
  <tr>
    <td width="34%" align="center"><img src="docs/images/01-pet-menu.png" alt="桌宠和悬停菜单" /><br /><sub>桌宠 · 悬停菜单：科目 / 录入 / 错题 / 归档 / 总结</sub></td>
    <td width="66%" align="center"><img src="docs/images/02-mistake-book.png" alt="错题本" /><br /><sub>错题本 · 章节 tab、日期筛选、进度、摘要、删除</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/03-mistake-detail.png" alt="题目详情" /><br /><sub>题目详情 · 页面导航、整题与答案解析</sub></td>
    <td align="center"><img src="docs/images/06-record-dialog.png" alt="录入题目" /><br /><sub>录入题目 · 上传 / 截图 / 手动录入，先确认科目章节</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/04-archive.png" alt="已掌握归档" /><br /><sub>归档 · 点过「我明白啦」的题目，样式与错题本一致</sub></td>
    <td align="center"><img src="docs/images/05-analysis.png" alt="错题分析" /><br /><sub>错题分析 · 统计卡跳转、近 7 天复习、随机复习</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/08-recognition-review.png" alt="识别确认" /><br /><sub>识别确认 · 题干 / 选项 / 答案可改，确认后才入库</sub></td>
    <td align="center"><img src="docs/images/07-chat.png" alt="Agent 聊天" /><br /><sub>Agent 聊天 · 检索错题、讲思路、工具轨迹与题卡</sub></td>
  </tr>
</table>

## 功能

### 桌宠与交互

- 待机呼吸、眨眼、视线跟随鼠标；模型等比缩放、底部对齐。
- 打包后窗口透明、无边框、无背景，桌面上只显示桌宠；拖动桌宠即移动整个窗口（浏览器预览显示白底，属于浏览器默认背景）。
- 悬停桌宠出现功能条：`科目 | 录入 | 错题 | 归档 | 总结`。
- 点击桌宠展开 / 收起 Agent 聊天窗；拖入图片或双击桌宠打开录入框。

### 科目与章节

- 内置数学 / 语文 / 英语 / 物理 / 化学，支持新增自定义科目。
- 科目下分章节：默认章节随科目创建，可在错题本、录入框或聊天中新建。
- 从菜单进入错题 / 归档 / 总结时，自动带上桌宠当前科目，其他筛选条件重置；页面内切换科目不影响桌宠状态。

### 录入与识别

- 点击「录入」打开可拖拽、无遮罩的录入框：虚线区上传图片，底部为 `取消 | 截图 | 手动录入 | 开始识别`。
- 截图走 `getDisplayMedia`，结果直接预览在录入框内；也可以跳过后手动填写。
- 同一时间只处理一道题：提交后桌宠进入「题目处理中」，新的识别被拦截；正常结束、异常或 30 秒超时后自动解锁。
- 识别完成先打开「确认题目信息」页，题干、选项、我的答案、正确答案、解析都能修改，点「确定加入错题本」才真正入库。
- 自动区分选择题 / 简答题 / 综合题：选择题支持多选，我的答案与正确答案重合显示蓝色「选择正确」，错选红色、漏选绿色。
- 综合题由一段共用材料对应多个子问题，每个子问题有独立的题干、我的答案、正确答案和解析；录入时可增删子问题。
- 无法判断某段答案是「我的作答」还是「正确答案」时留空并提示，不猜测。
- 原始图片识别后立即删除（`VISION_KEEP_ORIGINAL=false`）。

### 错题本与归档

- 错题本只显示未掌握的题目：章节 tab 带数量，支持起止日期与 `昨天 / 今天 / 本周 / 本月` 快捷筛选（按录入时间）。
- 卡片展示科目 / 章节 / 知识点标签、进度、题干、我的答案与正确答案；内容过长自动省略，点整块卡片进入详情页。
- 卡片右上角有删除按钮，二次确认文案为「确认删除这道题吗？」，软删除后立即刷新列表、章节数和统计。
- 点「我明白啦」立即归档并移出错题本；归档按掌握时间筛选，卡片与章节样式和错题本一致。
- 进度规则：待巩固 → 录入摘要后「在进步」→ 点「我明白啦」后「已掌握」。
- 摘要按条保存、带录入时间、可手动编辑；详情页是页面导航而非遮罩，关闭后回到上一个列表或当前复习卡。
- 列表里的综合题子问题横向滑动切换，详情页完整平铺。

### 复习与统计

- 统计卡：今日新增、历史问题数、已掌握；点击可跳到对应错题 / 归档，并带上科目与章节。
- 近 7 天复习周报；随机复习只抽未掌握的题目，卡片样式与错题本 / 归档一致，不展示题目原图。
- 复习卡支持左右切换、查看答案、展开摘要、点「我明白啦」。

### Agent 聊天

- 聊天窗支持工具调用轨迹、Markdown 回复和打字机效果；支持新增对话与抽屉式历史会话，会话和消息持久化。
- Agent 可以查询科目、统计、错题列表和题目详情，返回的题目以卡片展示，点「查看详情」跳转；已删除的题目会提示失效。
- 对话录入：Agent 先确认科目与章节再录入；信息缺失时追问，不默认套用当前科目；科目 / 章节不存在时先询问，同意后才创建；最后给出「请确认这道错题」卡片，点「确认录入」才写库。
- 人工确认基于 LangGraph `interrupt`，服务重启后仍能继续。
- 输入框支持粘贴 / 拖拽图片：先确认是否识别，识别框与确认页在聊天窗旁并排打开，不遮挡聊天窗。

### 其他

- 统一配色：科目绿、章节灰、知识点蓝；按钮与摘要样式在错题本 / 归档 / 分析 / 详情中保持一致。
- 桌宠状态：待机 / 思考 / 开心 / 困惑 / 睡觉。

科目、章节、错题、摘要、归档、统计、识别、聊天全部通过 `backend/` 的 HTTP 接口完成，前端不包含 mock 数据源；聊天会话与消息保存在 PostgreSQL 的 `chat_sessions` / `chat_messages` 表。

## 架构

```
┌─ Tauri 壳（Rust，只负责窗口）──────────────┐
│  透明 / 置顶 / 托盘 / 拖拽 / 点击穿透       │
│  ┌─ WebView（Vue 3 + TS）──────────────┐  │
│  │  Live2D 桌宠 · 气泡 · 错题面板       │  │
│  └──────────────┬─────────────────────┘  │
└─────────────────┼────────────────────────┘
                  │ HTTP / SSE
                  ▼
        ┌──────────────────────────┐
        │ Python 服务端（独立部署） │
        │ FastAPI · PostgreSQL     │
        │ pgvector · DeepSeek OCR  │
        │ Agent · FSRS（后续）      │
        └──────────────────────────┘
```

- **业务全部走 HTTP**，前端不通过 Tauri IPC 传业务数据。
- **Rust 只管窗口行为**：拖拽、托盘、置顶、点击穿透。
- **Python 服务独立生命周期**，Rust 不负责启动和监控。

## 技术栈

| 层 | 选型 |
| --- | --- |
| 桌面壳 | Tauri 2（Rust），透明无边框窗口 |
| 前端 | Vue 3 + TypeScript + Vite，pixi.js + pixi-live2d-display（Live2D） |
| 后端 | Python 3.11 + FastAPI + SQLAlchemy 2 + Alembic |
| 数据库 | PostgreSQL 16 + pgvector |
| 识别 | DeepSeek OCR 预提取 + 视觉模型结构化输出 |
| Agent | DeepSeek 工具调用 + LangGraph（人工确认检查点） |

## 目录

```
src/            前端（Vue 3 + TS）
  pet/          Live2D 桌宠、气泡、悬停功能条
  chat/         Agent 聊天窗（点击桌宠显示 / 收起）
  panels/       错题本、归档、错题分析、录入题目（科目章节归类）
  ui/           浮窗定位与通用浮窗组件
  desktop/      截图封装
  data/         类型、日期 / 题型工具、接口数据 store
  api/          HTTP 请求封装（统一响应、错误处理、DTO 映射）
src-tauri/      Rust 壳
backend/        Python 服务端（科目 / 错题 / 统计 / 识别 / 聊天）
scripts/        Windows 构建环境安装脚本
docs/images/    README 演示截图
```

## 环境要求

- Node.js 22（`.nvmrc` 已固定）
- Python 3.11+
- Rust stable（仅在 `tauri dev` 或打包时需要）

## 开发

```bash
npm install
npm run dev          # 浏览器预览：http://localhost:1420
npm run tauri dev    # 桌面窗口预览（需要 Rust）
```

前端默认连接 `http://127.0.0.1:8100/api/v1`，可用环境变量覆盖：

```bash
VITE_API_BASE_URL=https://api.example.com/api/v1 npm run dev
```

后端：

```bash
cd backend
docker compose up -d db
cp .env.example .env
# 填 DEEPSEEK_API_KEY

uv venv .venv
source .venv/bin/activate
uv pip install -e ".[dev]"

alembic upgrade head
python -m app.seed

uvicorn app.main:app --reload --host 127.0.0.1 --port 8100
```

详见 `backend/README.md`。

### 截图与平台差异

截图实现集中在 `src/desktop/screenshot.ts`，失败提示按平台区分：

- **macOS**：首次截图需在「系统设置 → 隐私与安全性 → 屏幕录制」授权；
- **Windows**：由浏览器 / WebView 弹出屏幕或窗口选择框。

如果目标 WebView 不支持 `getDisplayMedia`，把 `captureScreen()` 换成 Rust 侧截图命令即可（macOS 用 ScreenCaptureKit，Windows 用 Windows.Graphics.Capture），上层预览与识别流程不用改。

### 桌面窗口

`src-tauri/tauri.conf.json` 中主窗口为 `transparent: true` + `decorations: false`，页面 `html / body / #app` 也是透明的，因此打包后只显示桌宠和打开的面板。

- 窗口没有标题栏，拖动桌宠时调用 Tauri 的 `startDragging()` 移动整个窗口；
- `dragDropEnabled: false`：关闭 Tauri 自带的文件拖放拦截，让网页的 HTML5 拖拽在 Windows 上也能用；
- 关闭应用：任务栏右键关闭，或聚焦窗口后 `Alt + F4`；
- 窗口大小为 420×640，桌宠周围的透明区域仍属于应用窗口，会接收鼠标点击。

## 部署

### 后端

服务器代码放在 `/srv/cuotimiao/app`，Nginx `:80` 反代 `127.0.0.1:8100`，PostgreSQL 只监听 `127.0.0.1:5432`，公网只放行 22（SSH）和 80（HTTP）。

- systemd 运行 `uvicorn app.main:app --host 127.0.0.1 --port 8100 --workers 1`；
- `.env` 中设 `APP_ENV=prod`，`DATABASE_URL` 密码里的 `@` 要写成 `%40`；
- 桌面客户端构建时 API 地址填 `http://<服务器IP>/api/v1`（不带 `:8100`）。

### Web 版前端

`npm run build:web` 会加载 `.env.web`，把 API 基址设为相对路径 `/api/v1`，页面与接口同源，不涉及 CORS。

```bash
npm run build:web
ssh root@<服务器IP> "install -d -o cuotimiao -g cuotimiao -m 755 /srv/cuotimiao/web"
rsync -avz --delete dist/ root@<服务器IP>:/srv/cuotimiao/web/
```

服务器上的 Nginx 站点（静态页面 + API 反代，替换原配置后执行 `nginx -t && systemctl reload nginx`）：

```nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;

    client_max_body_size 12m;
    root /srv/cuotimiao/web;
    index index.html;

    access_log /var/log/nginx/cuotimiao.access.log;
    error_log  /var/log/nginx/cuotimiao.error.log;

    location = /health {
        proxy_pass http://127.0.0.1:8100;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /api/v1/ {
        proxy_pass http://127.0.0.1:8100;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 10s;
        proxy_read_timeout 120s;
        proxy_send_timeout 120s;
    }

    # 需要时挡住接口文档
    location ~ ^/(docs|redoc|openapi\.json)$ {
        return 404;
    }

    location /assets/ {
        expires 7d;
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
        add_header Cache-Control "no-cache";
    }
}
```

配置完成后访问 `http://<服务器IP>/` 即是网页版。若安全组把 80 限制为客户端出口 IP，则只有该 IP 能访问。

> 服务端目前没有应用层鉴权，来源 IP 完全依赖安全组 / 防火墙，不要长期对 `0.0.0.0/0` 开放。

## 打包

Windows 安装包必须在 Windows 上构建（macOS / Linux 不能直接产出 `.exe`）。整个桌面端只是一个 HTTP 客户端，构建机上**不需要** Python、PostgreSQL 或后端代码，后端保持服务器上的部署即可。

### 构建机环境

| 依赖 | 要求 | 用途 |
| --- | --- | --- |
| Windows | 10 1809+ / 11，64 位 | 构建与运行 |
| Node.js | 22 LTS（≥ 22.12，Vite 8 要求） | 前端构建 |
| Rust | stable MSVC 工具链（≥ 1.85，`edition 2024`） | 编译 Tauri 壳 |
| Visual Studio Build Tools | 2022，「使用 C++ 的桌面开发」工作负载（MSVC v143 + Windows SDK） | 提供 `link.exe` |
| WebView2 Runtime | Win11 自带；Win10 装 Evergreen Runtime | 运行界面 |
| Git | 可选 | 拉取源码 |

可以用 winget 一次装齐（可选）：

```powershell
winget install OpenJS.NodeJS.LTS
winget install Rustlang.Rustup
winget install Microsoft.VisualStudio.2022.BuildTools `
  --override "--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
winget install Microsoft.EdgeWebView2Runtime
```

也可以直接运行仓库里的安装脚本（缺少管理员权限时会自动提权），它会安装 Rust、VS Build Tools 和 WebView2，并检查 Node 版本：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-windows.ps1
# 已装 WebView2、只想补 Rust 和 C++ 工具链时
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-windows.ps1 -SkipWebView2
```

装完确认工具链指向 MSVC（不要用 GNU 工具链）：

```powershell
rustup default stable-msvc
node -v      # v22.x
rustc -V     # 1.85 以上
```

### 构建步骤

1. 在 Windows 上获取源码。可以直接 `git clone`，也可以从 macOS 同步，但**不要**带 `node_modules`、`src-tauri/target`、`dist`、`.venv`（见文末「说明」）。
2. 安装前端依赖：

   ```powershell
   npm ci
   ```

3. 指定后端地址并构建。`VITE_API_BASE_URL` 在构建时写死进产物：

   ```powershell
   $env:VITE_API_BASE_URL="http://<服务器IP>/api/v1"
   npm run tauri build
   ```

   `tauri build` 会先执行 `npm run build`（`vue-tsc` 类型检查 + `vite build`），再编译 Rust 并打安装包。

4. 只出 NSIS 安装包（跳过 MSI / WiX，构建更快）：

   ```powershell
   npm run tauri build -- --bundles nsis
   ```

5. 产物：

   ```text
   src-tauri/target/release/bundle/nsis/*.exe   # NSIS 安装包
   src-tauri/target/release/bundle/msi/*.msi    # MSI（targets: all 时才有）
   ```

   `VITE_API_BASE_URL` 不传时默认连 `http://127.0.0.1:8100/api/v1`。

### 安装与验证

- 在目标机器上运行安装包，桌面上只出现透明无边框的桌宠。
- 打开「错题」「总结」等面板，能加载出科目和题目，说明 API 地址正确且后端可达。
- 先在浏览器访问 `http://<服务器IP>/health`，确认这台机器能通；如果安全组按 IP 放行，需要把**这台 Windows 机器的出口 IP** 加进去。

目标机器只需要 Windows 10/11 + WebView2 Runtime，不需要 Node、Rust 或 Python。

### 常见问题

- **`link.exe not found` / 链接失败**：没装 C++ 工作负载，或 Rust 用了 GNU 工具链。装好 Build Tools 后执行 `rustup default stable-msvc`，必要时在「x64 Native Tools Command Prompt」里构建。
- **`cargo` / `rustc` 找不到**：多半是当前终端还是旧 PATH，重开终端即可；仍不行就把 `%USERPROFILE%\.cargo\bin` 加入用户 PATH。如果 UAC 提权时换了另一个管理员账户，Rust 会装到那个账户下，需要切回当前账户重跑安装脚本。
- **安装后白屏、面板请求失败**：检查构建时的 `VITE_API_BASE_URL`（协议、端口、`/api/v1` 后缀），以及服务器 `/health` 是否可达。
- **首次构建卡住或失败**：Tauri 会联网下载 NSIS / WiX 到 `%LOCALAPPDATA%\tauri`，需要外网；离线环境可预先放好，或只构建 NSIS。
- **MSI 打包失败**：直接用 `--bundles nsis`，NSIS 的兼容性更好。
- **SmartScreen 提示未知发布者**：安装包未签名，属于正常现象；正式分发可加代码签名证书。
- **目标机器没网**：默认 WebView2 安装器需要联网下载。可在 `tauri.conf.json` 的 `bundle.windows.webviewInstallMode` 改成 `offlineInstaller`，代价是安装包增大约 100 MB。
- **只想换后端地址**：环境变量只在构建时生效，改地址必须重新打包，不能装完后在界面里改。

## 说明

`node_modules`、`src-tauri/target`、`.venv` 都是平台相关的，**不要跨 macOS / Windows 共享**。同步源码时排除这些目录：

```bash
rsync -av --delete \
  --exclude node_modules --exclude target \
  --exclude .venv --exclude __pycache__ --exclude dist \
  ./ <windows-host>:~/cuotimiao/
```
