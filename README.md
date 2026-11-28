# cuotimiao（错题喵）

桌面宠物形态的错题本：把题目图片拖到桌宠身上 → 识别题干和答案（也可以跳过识别直接手动录入） → 补充自己的注意点 → 入库；
之后可以用自然语言查询、修改，并按间隔重复复习。

## 项目演示

> 截图使用 `python -m app.seed` 的演示数据，不是真实用户数据。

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
    <td align="center"><img src="docs/images/05-analysis.png" alt="错题分析" /><br /><sub>错题分析 · 统计卡可跳转、近 7 天复习、随机复习</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/08-recognition-review.png" alt="识别确认" /><br /><sub>识别确认 · 题干 / 选项 / 我的答案 / 正确答案可改，确认后才入库</sub></td>
    <td align="center"><img src="docs/images/07-chat.png" alt="Agent 聊天" /><br /><sub>Agent 聊天 · 检索错题、讲思路、工具轨迹与题卡</sub></td>
  </tr>
</table>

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

- **业务 100% 走 HTTP**，前端不通过 Tauri IPC 传业务数据
- **Rust 只管窗口行为**（拖拽、托盘、置顶、点击穿透）
- **Python 服务独立生命周期**，Rust 不负责启动和监控

## 目录

```
src/            前端（Vue 3 + TS）
  pet/          Live2D 桌宠、气泡、悬停功能条
  chat/         Agent 聊天窗（点击桌宠显示 / 收起）
  panels/       错题本、归档、错题分析、录入题目（科目章节归类）
  ui/           浮窗定位与通用浮窗组件
  desktop/      截图封装
  data/         类型、日期/题型工具、接口数据 store
  api/          HTTP 请求封装（统一响应、错误处理、DTO 映射）
src-tauri/      Rust 壳
backend/        Python 服务端（FastAPI + PostgreSQL，已实现科目 / 错题 / 统计 / 识别）
```

## 当前进度

浏览器里已经能跑起来一个桌宠，业务数据已接入 `backend/`：

- 待机呼吸 / 眨眼 / 视线跟随鼠标；模型等比缩放、底部对齐；整体高度为早期版本的一半
- 打包成桌面应用后窗口完全透明、没有标题栏和背景，桌面上只看到桌宠本身；拖动桌宠会带着整个窗口在桌面上移动（浏览器里预览时是白色，属于浏览器默认底色，不是应用背景）
- 点击桌宠显示 / 收起 Trae 风格 Agent 聊天窗（工具步骤、Markdown 回复、打字机效果）；支持「新增对话」和左侧抽屉式历史会话，会话与消息写入后端数据库，DeepSeek Agent 可自动查询科目、统计、错题列表和题目详情
- 聊天输入框支持拖入或粘贴题目图片：会先问「识别这张图片为题目吗」，选「否」不做任何事，选「是」会在聊天窗旁边打开录入窗口（不遮挡聊天窗）并带入图片，选好科目章节点「开始识别」即可；识别完成后确认页同样在聊天窗旁边打开，聊天不会被关闭或覆盖；窗口太窄时会自动寻找放得下的一侧
- 聊天里的错题列表会显示成题卡，点「查看详情」直接跳到该题的详情页；已删除的题卡会提示失效
- 聊天录入错题：在对话里补齐科目、章节、题干、答案和解析后，Agent 会先给出一张「请确认这道错题」的卡片；卡片里可以直接核对 / 修改科目和章节，点「确认录入」才真正写入，点「取消」不会入库。科目或章节没说清时 Agent 会先追问，不会默认套用当前科目；如果科目或章节还不存在，会先问你要不要新建，同意后才调用新建工具，再继续录入。人工确认使用 LangGraph `interrupt`，服务重启后仍能继续确认
- 鼠标悬停桌宠 → 脚下出现功能条：科目、录入、错题、归档、总结
- 科目 → 章节二级分类：内置科目带默认章节，错题本可按章节筛选、显示章节数量，并可直接新建章节；错题本右上角的科目按钮也能直接下拉切换科目
- 切换科目：内置数学/语文/英语/物理/化学，可在菜单里新增自定义科目并写入数据库；新增科目后可在错题本或上传框里补章节
- 从菜单进入：错题 / 归档 / 总结都会带上桌宠当前脚下的学科，章节、时间等其他条件保持默认；进入页面后再切换学科不会影响桌宠
- 错题本：按科目 + 章节列出还在巩固的错题，我的答案 / 正确答案 / 可展开摘要；每张题卡右上角有删除按钮，二次确认后软删除并立即刷新列表、章节数和统计；点过「我明白啦」的题目会从错题本移出、进入归档，列表数量和章节数量立即刷新；每条摘要单独记录录入时间；列表里的题干和答案过长会省略，直接点整块错题卡片进入「题目详情」页，详情页可继续编辑摘要、点「我明白啦」；点完后自动回到刷新后的列表，详情页顶部只保留关闭按钮，点它只退回当前列表，不会收起整个面板
- 时间筛选：错题本 / 归档在章节 tab 下面增加了开始-结束日期和「昨天 / 今天 / 本周 / 本月」快捷按钮；错题本按录入时间筛选，归档按掌握时间筛选，章节数量、「全部」数量和列表会一起变化
- 已掌握归档：所有点过「我明白啦」的错题集中展示；右上角是归档页自己的学科下拉，章节 tab 和题块样式与错题本一致，切换学科后 tab 和列表一起变化；每次打开默认跟随桌宠脚下的学科，进来之后互不影响；同样点整块卡片进入详情页，摘要仍可继续编辑
- 题型识别：根据识别内容自动区分选择题与简答题；简答题保持「我的答案 / 正确答案」样式，选择题会把全部选项列出来，并标红「我的选择」、标绿「正确答案」；多选题支持连点多个字母，和正确答案重合的选项显示为蓝色「选择正确」；确认页也可以直接修改选项和点字母标记答案
- 学科互不影响：桌宠脚下菜单的学科只由菜单自己切换；错题本 / 归档里的学科下拉、上传/识别确认等页面操作都不会改动桌宠菜单的学科
- 统一配色：科目用绿色标签、章节用灰色标签、知识点用蓝色标签；摘要区、我明白啦等按钮在错题本 / 归档 / 数据分析 / 详情页中保持一致
- 录入题目：点击菜单「录入」或拖图都会先打开可拖拽的「录入题目」框；截图必须在框里再点「＋」才真正调用屏幕捕获，也可以点「手动录入」跳过识别，直接填写题干和答案
- 后台处理：点「开始识别」后窗口关闭、桌宠进入处理中，整个过程不刷步骤消息；识别完成后打开「确认题目信息」页，题干、我的答案、正确答案、知识点都可以修改，点「确定加入错题本」后才会真正生成错题
- 截图：网页版走 `getDisplayMedia`，Windows / macOS 都可用；截图结果直接预览在「录入题目」框里
- 进度规则：新错题「待巩固」→ 录入摘要后「在进步」→ 点「我明白啦」后「已掌握」
- 同一时间只处理一道题：识别 / 截图提交后进入「题目处理中」，期间新的拖图或截图会被拦截并提示；正常结束、异常报错或 30 秒超时后自动解锁；识别成功后会停留在确认页，确认或取消前不会开始新的识别
- 错题分析：今日新增、历史问题数、已掌握、近 7 天周报 + 随机复习（只抽还在巩固的题，左右切换、答案、可展开摘要、我明白啦），随机复习卡片与错题本 / 归档的题块样式一致，不再重复展示题目图片；点题目区域可进入该题的「题目详情」页，关闭详情回到当前复习卡片；三个统计卡都可以点击跳转：今日新增 → 错题（科目 + 章节 + 今天），历史问题数 → 错题（科目 + 章节），已掌握 → 归档（科目 + 章节）；统计数字与实际错题保持一致
- 拖动、双击、把图片拖到桌宠身上打开「录入题目」框，走真实识别流程
- 状态：待机 / 思考 / 开心 / 困惑 / 睡觉

科目、章节、错题、摘要、归档、统计、识别、Agent 聊天全部走 `backend/` 的 HTTP 接口；前端不再包含 mock 数据源。聊天会话和消息保存在 PostgreSQL 的 `chat_sessions` / `chat_messages` 表。

前端默认连接 `http://127.0.0.1:8100/api/v1`，可以用 `VITE_API_BASE_URL` 覆盖：

```bash
VITE_API_BASE_URL=https://api.example.com/api/v1 npm run dev
```

### 截图在桌面端的适配

网页版实现集中在 `src/desktop/screenshot.ts`，失败提示也按平台区分：

- **macOS**：首次截图需要在「系统设置 → 隐私与安全性 → 屏幕录制」里授权；
- **Windows**：由浏览器/WebView 弹出屏幕或窗口选择框。

打包成 Tauri 后，如果目标 WebView 不支持 `getDisplayMedia`，把 `captureScreen()` 换成 Rust 侧截图命令即可（macOS 用 ScreenCaptureKit，Windows 用 Windows.Graphics.Capture），上层预览 / 识别流程不用改。

### 桌面窗口（无背景）

`src-tauri/tauri.conf.json` 里主窗口是 `transparent: true` + `decorations: false`，页面 `html / body / #app` 也是透明的，所以打包后只显示桌宠和打开的面板，不显示渐变背景或白色底板。

- 窗口没有标题栏，拖动桌宠时调用 Tauri 的 `startDragging()` 移动整个窗口（浏览器预览不支持，自动退回页面内拖拽）；
- `dragDropEnabled: false`：关掉 Tauri 自带的文件拖放拦截，让 Windows 上也能用网页的 HTML5 拖拽把图片拖到桌宠 / 聊天框；
- 关闭应用：从任务栏右键关闭，或聚焦窗口后 `Alt + F4`；
- 窗口大小仍是 420×640（聊天、错题本等面板要在这个范围内展开），所以桌宠周围的透明区域仍然属于应用窗口，会接收鼠标点击。

## 环境要求

- Node.js 22（`.nvmrc` 已固定）
- Python 3.11+
- Rust stable（仅在需要本机跑 `tauri dev` 或打包时）

## 开发

```bash
npm install
npm run dev          # 浏览器预览：http://localhost:1420
npm run tauri dev    # 桌面窗口预览（需要 Rust）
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

## 部署

### 后端

服务器代码在 `/srv/cuotimiao/app`（git clone），Nginx `:80` 反代 `127.0.0.1:8100`，PostgreSQL 只监听 `127.0.0.1:5432`，安全组只放行 22（SSH）和 80（HTTP），不要开 8100 / 5432。

- systemd 跑 `uvicorn app.main:app --host 127.0.0.1 --port 8100 --workers 1`；
- `.env` 里 `APP_ENV=prod`，`DATABASE_URL` 密码里的 `@` 要写成 `%40`；
- 桌面客户端构建时 API 地址用 `http://120.79.177.105/api/v1`（不带 `:8100`）。

### Web 版前端

`npm run build:web` 会加载 `.env.web`，把 API 基址设成相对路径 `/api/v1`，页面和接口同源，不涉及 CORS。

```bash
npm run build:web
ssh root@120.79.177.105 "install -d -o cuotimiao -g cuotimiao -m 755 /srv/cuotimiao/web"
rsync -avz --delete dist/ root@120.79.177.105:/srv/cuotimiao/web/
```

服务器上的 Nginx 站点（静态页面 + API 反代，替换原配置后 `nginx -t && systemctl reload nginx`）：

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

打开 `http://120.79.177.105/` 即是网页版。安全组把 80 限制在自己的 IP 时，只有你能访问。

## 打包

必须在 Windows 环境执行（本机为 Intel Mac，Windows VM 为 x64）：

```powershell
npm ci
$env:VITE_API_BASE_URL="http://120.79.177.105/api/v1"
npm run tauri build
```

`VITE_API_BASE_URL` 是构建时写死的，不传就会连 `127.0.0.1:8100`。

产物：`src-tauri/target/release/bundle/nsis/*.exe`

## 注意

`node_modules`、`src-tauri/target`、`.venv` 都是平台相关的，**不要跨 Mac / Windows 共享**。
同步源码时排除这些目录：

```bash
rsync -av --delete \
  --exclude node_modules --exclude target \
  --exclude .venv --exclude __pycache__ --exclude dist \
  ./ vm:~/cuotimiao/
```
