# 错题喵后端

Python + FastAPI + PostgreSQL 16 + pgvector。

这一期实现科目、章节、错题、摘要、归档、统计、同步识别和 Agent 聊天；RAG 暂不实现。访问控制放在网络层（阿里云安全组 / 防火墙），后端不再做 IP 白名单。

## 技术栈

- Python 3.11+
- FastAPI
- SQLAlchemy 2.0
- Alembic
- PostgreSQL 16
- pgvector（首个 migration 启用，后续做错题向量用）
- LangGraph（Agent 编排与人工确认）
- pytest

## 目录

```text
backend/
  app/
    main.py                 # FastAPI 入口
    core/                   # 配置、数据库、时间、响应、异常
    api/                    # 路由
    services/               # 业务逻辑
    models.py               # SQLAlchemy 模型
    schemas.py              # Pydantic 模型
    question.py             # 题型识别、选项字母解析
    seed.py                 # 种子数据脚本
    seed_data.py            # 种子数据内容
  alembic/                  # 数据库迁移
  tests/                    # pytest
  docker-compose.yml        # PostgreSQL + pgvector
```

## 启动

```bash
cd backend
docker compose up -d db
cp .env.example .env

# 编辑 .env，填 DEEPSEEK_API_KEY

uv venv .venv
source .venv/bin/activate
uv pip install -e ".[dev]"

alembic upgrade head
python -m app.seed

uvicorn app.main:app --reload --host 127.0.0.1 --port 8100
```

文档：

- Swagger: `http://127.0.0.1:8100/docs`
- ReDoc: `http://127.0.0.1:8100/redoc`
- 健康检查: `http://127.0.0.1:8100/health`

前端默认连接 `http://127.0.0.1:8100/api/v1`，可以在启动前端时用 `VITE_API_BASE_URL` 覆盖。

## 生产部署

生产环境用 Nginx 统一入口：公网 80 → `127.0.0.1:8100`，PostgreSQL 只绑 `127.0.0.1:5432`，公网只需要放行 22 / 80。一键脚本和分步操作见 [`../deploy/README.md`](../deploy/README.md)。

## 统一返回

所有业务接口统一返回：

```json
{
  "code": 0,
  "msg": "ok",
  "data": {}
}
```

- `code = 0` 成功
- 业务错误 `1xxxx`
- 参数错误 `42200`
- 识别超时 `13002`
- 聊天会话不存在 `15001`
- 聊天超时 `15004`
- 聊天没有待确认操作 `15006`
- 服务器错误 `50000`

成功、参数错误、未授权、冲突等仍使用对应 HTTP 状态码；前端以 `code === 0` 判断成功。

## 访问控制

后端不再做 IP 白名单，`ALLOWED_IPS` / `IP_ALLOWLIST_ENABLED` / `TRUST_PROXY` 这几个配置已经移除，留在 `.env` 里也会被忽略。

访问限制放到网络层，按部署环境选一种：

- **阿里云 ECS**：安全组入方向只放行 `22`（SSH）和 `8100`（后端 API），并把来源填成自己的公网 IP 或固定出口网段，例如 `1.2.3.4/32`；不要用 `0.0.0.0/0`。
- **自建服务器 / 家用网络**：用 `ufw` / `firewalld` 做同样的事，只允许可信来源访问 `8100`。
- **PostgreSQL**：`5432` 只绑 `127.0.0.1`，不要对公网开放。

`/health` 和其他接口一样直接暴露给被放行的来源，不再有应用层拦截。

> 目前应用层没有 token。安全组 / 防火墙是唯一门禁，规则变更后记得清理旧 IP。

## 接口

### 健康检查

```http
GET /health
```

### 科目

```http
GET  /api/v1/subjects
POST /api/v1/subjects
GET  /api/v1/subjects/{subjectId}/chapters
POST /api/v1/subjects/{subjectId}/chapters
```

### 错题

```http
GET    /api/v1/mistakes
GET    /api/v1/mistakes/{id}
POST   /api/v1/mistakes
PATCH  /api/v1/mistakes/{id}
DELETE /api/v1/mistakes/{id}
PUT    /api/v1/mistakes/{id}/summaries
POST   /api/v1/mistakes/{id}/master
POST   /api/v1/mistakes/{id}/reviews
```

题目类型 `type`：

| 值 | 说明 |
|---|---|
| `short` | 简答题，答案在 `myAnswer` / `correctAnswer` |
| `choice` | 选择题，`options` 存选项，答案存选项字母 |
| `composite` | 综合题，一个材料对应多个子问题，子问题在 `subQuestions` |

综合题的每个子问题都有自己的 `analysis`，顶层 `analysis` 固定为空字符串。

综合题示例：

```json
{
  "type": "composite",
  "stem": "甲公司 2024 年发生如下业务……",
  "options": [],
  "subQuestions": [
    {
      "stem": "（1）判断该合同属于哪类履约义务。",
      "myAnswer": "某一时段内",
      "correctAnswer": "某一时段内履行的履约义务",
      "analysis": "客户在企业履约的同时即取得并消耗利益。"
    }
  ],
  "myAnswer": "",
  "correctAnswer": "",
  "analysis": ""
}
```

简答题 / 选择题的 `analysis` 是整道题的解析，可以为空字符串。

列表参数：

| 参数 | 说明 |
|---|---|
| `subjectId` | 科目 ID |
| `chapterId` | 章节 ID |
| `status` | `active` / `mastered` / `all` |
| `createdFrom` / `createdTo` | 录入日期筛选 |
| `understoodFrom` / `understoodTo` | 掌握日期筛选 |
| `sort` | `createdAt_desc` / `understoodAt_desc` |
| `limit` / `offset` | 分页 |

### 统计

```http
GET /api/v1/stats?subjectId=&chapterId=
```

返回：

- `todayNew`：当天新增，包含已掌握
- `total`：历史总数，包含已掌握
- `active` / `mastered`
- `pending` / `progressing`
- `weekReviewed` / `weekly`：本周一到周日复习次数
- `note`

### 识别

```http
POST /api/v1/recognitions
Content-Type: multipart/form-data
```

字段：

| 字段 | 说明 |
|---|---|
| `subjectId` | 科目 ID |
| `chapterId` | 章节 ID |
| `image` | 题目图片 |

同步返回识别结果，不做轮询。

### Agent 聊天

会话和消息都保存在数据库，不再依赖浏览器 localStorage。

```http
GET    /api/v1/chat/sessions
POST   /api/v1/chat/sessions
GET    /api/v1/chat/sessions/{id}
PATCH  /api/v1/chat/sessions/{id}
DELETE /api/v1/chat/sessions/{id}
POST   /api/v1/chat/sessions/{id}/messages
POST   /api/v1/chat/sessions/{id}/resume
```

发送消息：

```json
{
  "text": "帮我看看今天该复习什么？",
  "subjectId": 1
}
```

返回：

```json
{
  "session": {
    "id": 1,
    "title": "帮我看看今天该复习什么？",
    "subjectId": 1,
    "preview": "今天会计只有 1 道待复习的题……",
    "messageCount": 2,
    "createdAt": "2026-11-28T19:30:31+08:00",
    "updatedAt": "2026-11-28T19:30:36+08:00"
  },
  "userMessage": { "id": 1, "role": "user", "text": "……", "tools": [] },
  "assistantMessage": {
    "id": 2,
    "role": "assistant",
    "text": "……",
    "tools": [
      { "name": "get_stats", "label": "读取统计", "detail": "会计 · 待复习 1 道", "status": "done" }
    ],
    "cards": [
      {
        "id": 4,
        "subjectId": 1,
        "subject": "会计",
        "chapter": "合并报表",
        "topic": "合并报表",
        "stem": "一个公园",
        "type": "composite",
        "understood": false
      }
    ],
    "pendingAction": null
  }
}
```

`cards` 是本次工具检索到的错题，前端渲染成题卡并支持「查看详情」跳到错题详情页。历史消息里引用的错题如果被删除，前端会提示失效。

### 人工确认录入

`create_mistake` 工具用 LangGraph 的 `interrupt` 做人工确认：模型整理好题目后不会直接写入，而是返回 `pendingAction`。

```json
{
  "kind": "create_mistake",
  "status": "pending",
  "draft": {
    "subjectId": 1,
    "subject": "会计",
    "chapterId": 1,
    "chapter": "合并报表",
    "createChapter": false,
    "topic": "合并报表",
    "stem": "……",
    "type": "short",
    "options": [],
    "subQuestions": [],
    "myAnswer": "……",
    "correctAnswer": "……",
    "analysis": "……"
  }
}
```

用户确认或取消：

```http
POST /api/v1/chat/sessions/{id}/resume
```

```json
{ "approved": true }
```

- `approved=true` 才真正创建错题；`approved=false` 只结束这次录入。
- 科目和章节必须由 Agent 从对话里明确拿到；缺任意一项时工具只返回错误，不会默认使用当前科目。
- 前端确认卡片可以补全 / 修改科目和章节，确认时通过 `draft` 回传 `subjectName`、`chapterName`，后端按用户看到的内容严格写入（新章节名不会被模糊匹配到已有章节）。
- 可以在 `draft` 里传修改后的字段，后端会重新校验。
- 会话重新加载时，历史消息的 `pendingAction.status` 会变成 `approved` 或 `canceled`。
- 检查点保存在 `CHAT_CHECKPOINT_PATH`（默认 `data/chat_checkpoints.sqlite`），服务重启后仍能继续确认。

Agent 会根据问题自动调用工具：

| 工具 | 作用 |
|---|---|
| `list_subjects` | 查看科目和章节 |
| `get_stats` | 查询科目 / 章节统计 |
| `search_mistakes` | 按科目、章节、关键词、掌握状态检索错题 |
| `get_mistake_detail` | 读取一道错题的完整内容 |
| `create_mistake` | 整理并录入错题，必须经过用户确认 |
| `create_subject` | 用户同意后新建科目；已存在时返回 exists |
| `create_chapter` | 用户同意后在某科目下新建章节；已存在时返回 exists |

录入时如果科目或章节还不存在，Agent 会先说明情况并询问是否新建，得到明确同意后才调用 `create_subject` / `create_chapter`，然后继续录入；不会在用户没同意时自动创建。章节也可以在确认卡片里点「＋ 新建」直接新建。

聊天配置：

```env
CHAT_PROVIDER=deepseek
DEEPSEEK_CHAT_MODEL=deepseek-flash
DEEPSEEK_CHAT_THINKING=false
CHAT_TIMEOUT_SECONDS=90
CHAT_HISTORY_LIMIT=20
CHAT_MAX_TOOL_ROUNDS=4
CHAT_CHECKPOINT_PATH=data/chat_checkpoints.sqlite
```

- Agent 调用由 LangGraph `StateGraph` 编排：模型 → 工具 → 模型，循环直到给出最终回答。
- 录入工具会触发 `interrupt`，把草稿返回给前端；用户确认后从检查点恢复。
- 复用 `DEEPSEEK_API_KEY`，与识别共用同一个 Key。
- `CHAT_PROVIDER=mock` 或没有配置 Key 时，使用本地模拟回复，方便开发。
- 每个会话最多带最近 `CHAT_HISTORY_LIMIT` 条消息作为上下文。
- 工具最多连续调用 `CHAT_MAX_TOOL_ROUNDS` 轮，然后强制模型给出最终回答。
- 删除会话为软删除，同时软删除该会话下的消息。

## DeepSeek OCR

默认流程：

```text
图片
  → DeepSeek OCR API 预提取文字
  → deepseek-flash 视觉模型输出结构化 JSON
  → 后端校验 / 归一化
  → 确认页
```

配置：

```env
RECOGNITION_PROVIDER=deepseek
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_API_KEY=
DEEPSEEK_VISION_MODEL=deepseek-flash
DEEPSEEK_OCR_ENABLED=true
DEEPSEEK_OCR_PURPOSE=text_recognition
DEEPSEEK_THINKING=false
```

说明：

- OCR 使用 `POST https://api.deepseek.com/v1/tools/ocr`。
- 结构化使用 `POST https://api.deepseek.com/chat/completions`，模型 `deepseek-flash`。
- OCR 失败不会阻断识别，会直接使用视觉模型，并在 `warnings` 里提示。
- 没有配置 `DEEPSEEK_API_KEY` 或 `RECOGNITION_PROVIDER=mock` 时，自动走数据库里的模拟样例，方便本地开发。
- 原图默认在识别结束后删除，`recognition_jobs` 只保留哈希、大小、模型、耗时、原始 JSON 和结果。
- 如需保留原图，设置 `VISION_KEEP_ORIGINAL=true`。

### 答案回填规则

- 题干和选项总是尽量回填。
- 学生作答和正确答案都能判断：两个都填。
- 只有学生作答：只填我的答案，正确答案留空并提示。
- 只有正确答案：只填正确答案，我的答案留空并提示。
- 只识别到一处答案但无法判断来源：两个答案都留空，检测到的答案放 `detectedAnswer`，`answerSource=unknown`，并返回 warning。
- 多选返回 `AC` / `ABD` 这样的字母串。
- 一个材料下面有多个小问（如（1）（2）（3）、要求1/要求2、①② 或“要求”页签）时，识别为 `composite`：`stem` 放共用材料，`subQuestions` 按顺序存每道小问的题干、我的答案、正确答案和题目解析。
- 图片里有“题目解析 / 答案解析 / 解析 / 考点”时：简答题、选择题写进顶层 `analysis`；综合题写进对应小问的 `analysis`，顶层留空。没有就留空，不生成解析。
- 识别结果不会直接入库，必须经过确认页 `POST /api/v1/mistakes`。

## 识别任务表

`recognition_jobs` 用于：

- 审计每次识别
- 保存模型原始 JSON
- 通过部分唯一索引保证同时只有一个 `processing` 任务
- 30 秒超时
- 后续切换异步 OCR / RAG 时不用改表

## 测试

```bash
cd backend
source .venv/bin/activate
pytest
```

测试使用内存 SQLite，不依赖本地 PostgreSQL；正式运行使用 PostgreSQL。

## 常用命令

```bash
# 迁移
alembic upgrade head

# 回滚一个版本
alembic downgrade -1

# 重新灌种子数据（会清空业务表）
python -m app.seed --force

# 代码检查
ruff check app tests
```
