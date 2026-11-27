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
  pet/          Live2D 桌宠、气泡
  chat/         Agent 聊天窗（点击桌宠弹出）
  desktop/      桌面背景（浏览器预览用）
  panel/        错题本、详情、复习、统计
  api/          全部 HTTP 请求封装
src-tauri/      Rust 壳
backend/        Python 服务端（待建）
```

## 当前进度

浏览器里已经能跑起来一个纯视觉、零后端的桌宠：

- 待机呼吸 / 眨眼 / 视线跟随鼠标
- 点击桌宠 → 弹出 Trae 风格 Agent 聊天窗（工具步骤、错题卡片、打字机回复）
- 拖动、双击、把图片拖到桌宠身上走假识别流程
- 状态：待机 / 思考 / 开心 / 困惑 / 睡觉

聊天内容目前是本地 mock（`src/chat/useMockAgent.ts`），接后端时替换 `send()` 即可。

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
