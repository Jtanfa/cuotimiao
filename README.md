# cuotimiao（错题喵）

桌面宠物形态的错题本：把题目图片拖到桌宠身上 → 识别题干和答案 → 补充自己的注意点 → 入库；
之后可以用自然语言查询、修改，并按间隔重复复习。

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
        │ FastAPI · SQLite · RAG   │
        │ OCR/VLM · Agent · FSRS   │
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
  panels/       错题本、错题分析、添加题目（科目章节归类）
  ui/           浮窗定位与通用浮窗组件
  desktop/      桌面背景、截图封装
  data/         科目 / 错题 / 统计 mock 数据
  api/          全部 HTTP 请求封装（待建）
src-tauri/      Rust 壳
backend/        Python 服务端（待建）
```

## 当前进度

浏览器里已经能跑起来一个纯视觉、零后端的桌宠：

- 待机呼吸 / 眨眼 / 视线跟随鼠标；模型等比缩放、底部对齐；整体高度为早期版本的一半
- 点击桌宠显示 / 收起 Trae 风格 Agent 聊天窗（工具步骤、错题卡片、打字机回复）；支持「新增对话」和左侧抽屉式历史会话，会话记录保存在本地
- 鼠标悬停桌宠 → 脚下出现功能条：科目、错题本、归档、数据分析、截图
- 科目 → 章节二级分类：内置科目带默认章节，错题本可按章节筛选、显示章节数量，并可直接新建章节
- 切换科目：内置数学/语文/英语/物理/化学，可在菜单里新增自定义科目（本次会话内有效）；新增科目后可在错题本或上传框里补章节
- 错题本：按科目 + 章节列出错题，我的答案 / 正确答案 / 可展开摘要；每条摘要单独记录录入时间
- 已掌握归档：所有点过「我明白啦」的错题集中展示，可按科目筛选，摘要仍可继续编辑
- 上传归类：点击截图或拖图都会先打开可拖拽的「添加题目」框；截图必须在框里再点「＋」才真正调用屏幕捕获，选好科目/章节后开始识别
- 后台处理：点「开始识别」后窗口关闭、桌宠进入处理中，整个过程不刷步骤消息，处理完后再给一次完成提示
- 截图：网页版走 `getDisplayMedia`，Windows / macOS 都可用；截图结果直接预览在「添加题目」框里
- 进度规则：新错题「待巩固」→ 录入摘要后「在进步」→ 点「我明白啦」后「已掌握」
- 同一时间只处理一道题：识别 / 截图提交后进入「题目处理中」，期间新的拖图或截图会被拦截并提示；正常结束、异常报错或 30 秒超时后自动解锁
- 错题分析：今日新增、历史问题数、近 7 天周报 + 随机复习卡片（左右切换、题目图片、答案、可展开摘要、我明白啦）
- 拖动、双击、把图片拖到桌宠身上打开「添加题目」框，走假识别流程
- 状态：待机 / 思考 / 开心 / 困惑 / 睡觉

聊天内容目前是本地 mock（`src/chat/useChatSessions.ts`），错题与统计是 `src/data/mock.ts`，接后端时分别替换 `send()` 和数据源即可。

### 截图在桌面端的适配

网页版实现集中在 `src/desktop/screenshot.ts`，失败提示也按平台区分：

- **macOS**：首次截图需要在「系统设置 → 隐私与安全性 → 屏幕录制」里授权；
- **Windows**：由浏览器/WebView 弹出屏幕或窗口选择框。

打包成 Tauri 后，如果目标 WebView 不支持 `getDisplayMedia`，把 `captureScreen()` 换成 Rust 侧截图命令即可（macOS 用 ScreenCaptureKit，Windows 用 Windows.Graphics.Capture），上层预览 / 识别流程不用改。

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

## 打包

必须在 Windows 环境执行（本机为 Intel Mac，Windows VM 为 x64）：

```powershell
npm ci
npm run tauri build
```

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
