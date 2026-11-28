from __future__ import annotations

import json
import logging
from typing import Any

import httpx
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import Settings, get_settings
from app.core.errors import BusinessError
from app.core.time import format_local, local_today, now_utc
from app.models import Chapter, ChatMessage, ChatSession, Mistake, Subject
from app.schemas import (
    ChatMessageOut,
    ChatSendIn,
    ChatSendOut,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionOut,
    ChatSessionUpdate,
    ChatToolTraceOut,
)
from app.services import mistakes as mistake_service
from app.services import stats as stats_service
from app.services import subjects as subject_service

logger = logging.getLogger(__name__)

DEFAULT_TITLE = "新的对话"
FALLBACK_REPLY = "我这边没组织好语言，换个问法再问我一次吧～"

SYSTEM_PROMPT = (
    "你是「错题喵」，一只住在用户桌面上的错题本助手，性格温和、有点可爱，但回答要务实。\n"
    "你可以调用工具查询用户的科目、章节、错题、统计和题目详情。"
    "工具返回的数据是唯一事实来源，绝对不要编造不存在的错题、统计或章节。\n"
    "回答使用简体中文，简洁、口语化，可以用少量 Markdown 列表。"
    "不要一次倾倒太多题目，先给结论，再给 1~3 个最相关的例子。\n"
    "如果用户问复习计划，结合待复习数量、章节分布和已掌握情况给出可执行的建议。\n"
    "如果用户问某道题，先用工具找到它，再结合题干、我的答案、正确答案和题目解析讲解。\n"
    "如果工具没有查到数据，就如实说明，并建议用户先录入错题。\n"
    "不要输出工具调用的原始 JSON，也不要说“根据工具返回”这类话。"
)

CHAT_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_subjects",
            "description": "列出用户所有的科目和章节。需要确认科目名称或章节名称时使用。",
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_stats",
            "description": "查询某个科目（可选某个章节）的错题统计，包括总数、待复习、已掌握、今日新增和本周复习次数。",
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "subjectName": {
                        "type": "string",
                        "description": "科目名称。不传则使用用户当前选中的科目。",
                    },
                    "chapterName": {
                        "type": "string",
                        "description": "章节名称，可选。",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_mistakes",
            "description": "按科目、章节、关键词或掌握状态检索错题。返回题目 ID、题干摘要、我的答案和正确答案。",
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "subjectName": {
                        "type": "string",
                        "description": "科目名称。不传则使用用户当前选中的科目。",
                    },
                    "chapterName": {
                        "type": "string",
                        "description": "章节名称，可选。",
                    },
                    "keyword": {
                        "type": "string",
                        "description": "在题干、知识点、答案里搜索的关键词，可选。",
                    },
                    "status": {
                        "type": "string",
                        "enum": ["active", "mastered", "all"],
                        "description": "active=未掌握，mastered=已归档，all=全部。默认 active。",
                    },
                    "limit": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 10,
                        "description": "返回条数，默认 5。",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_mistake_detail",
            "description": "读取一道错题的完整内容，包括题干、选项、我的答案、正确答案、题目解析和摘要。",
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "mistakeId": {
                        "type": "integer",
                        "description": "错题 ID，来自 search_mistakes 的结果。",
                    }
                },
                "required": ["mistakeId"],
            },
        },
    },
]

TOOL_LABELS = {
    "list_subjects": "查看科目",
    "get_stats": "读取统计",
    "search_mistakes": "检索错题",
    "get_mistake_detail": "调出错题详情",
}


def _clip(text: str, limit: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else f"{text[:limit]}…"


def _message_out(message: ChatMessage) -> ChatMessageOut:
    tools = [
        ChatToolTraceOut(
            name=str(item.get("name") or ""),
            label=str(item.get("label") or "调用工具"),
            detail=str(item.get("detail") or ""),
        )
        for item in (message.tools or [])
        if isinstance(item, dict)
    ]
    return ChatMessageOut(
        id=message.id,
        role="assistant" if message.role == "assistant" else "user",
        text=message.content or "",
        tools=tools,
        createdAt=format_local(message.created_at) or "",
    )


def _active_messages(session: ChatSession) -> list[ChatMessage]:
    return sorted(
        [item for item in session.messages if not item.is_deleted],
        key=lambda item: (item.created_at, item.id),
    )


def _session_out(session: ChatSession) -> ChatSessionOut:
    messages = _active_messages(session)
    last = messages[-1] if messages else None
    preview = "还没有消息"
    if last:
        preview = _clip(last.content or "", 48) or "还没有消息"
    return ChatSessionOut(
        id=session.id,
        title=session.title or DEFAULT_TITLE,
        subjectId=session.subject_id,
        preview=preview,
        messageCount=len(messages),
        createdAt=format_local(session.created_at) or "",
        updatedAt=format_local(session.updated_at) or "",
    )


def _get_session_model(db: Session, session_id: int) -> ChatSession:
    session = db.scalar(
        select(ChatSession)
        .where(ChatSession.id == session_id, ChatSession.is_deleted.is_(False))
        .options(selectinload(ChatSession.messages))
    )
    if not session:
        raise BusinessError(15001, "会话不存在", 404)
    return session


def list_sessions(db: Session, limit: int = 60) -> list[ChatSessionOut]:
    sessions = db.scalars(
        select(ChatSession)
        .where(ChatSession.is_deleted.is_(False))
        .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        .limit(limit)
        .options(selectinload(ChatSession.messages))
    ).all()
    return [_session_out(item) for item in sessions]


def get_session(db: Session, session_id: int) -> ChatSessionDetail:
    session = _get_session_model(db, session_id)
    out = _session_out(session)
    return ChatSessionDetail(
        **out.model_dump(),
        messages=[_message_out(item) for item in _active_messages(session)],
    )


def create_session(db: Session, payload: ChatSessionCreate) -> ChatSessionOut:
    subject_id = payload.subjectId
    if subject_id:
        subject_service.get_subject(db, subject_id)
    session = ChatSession(
        title=payload.title or DEFAULT_TITLE,
        subject_id=subject_id,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return _session_out(session)


def update_session(db: Session, session_id: int, payload: ChatSessionUpdate) -> ChatSessionOut:
    session = _get_session_model(db, session_id)
    session.title = payload.title
    session.updated_at = now_utc()
    db.commit()
    db.refresh(session)
    return _session_out(session)


def delete_session(db: Session, session_id: int) -> int:
    session = _get_session_model(db, session_id)
    now = now_utc()
    session.is_deleted = True
    session.deleted_at = now
    session.updated_at = now
    for message in session.messages:
        if message.is_deleted:
            continue
        message.is_deleted = True
        message.deleted_at = now
        message.updated_at = now
    db.commit()
    return session.id


# ---------- Agent 工具 ----------


def _resolve_subject(db: Session, name: str | None) -> Subject | None:
    name = (name or "").strip()
    if not name:
        return None
    subjects = db.scalars(
        select(Subject)
        .where(Subject.is_deleted.is_(False))
        .order_by(Subject.sort_order, Subject.id)
    ).all()
    for subject in subjects:
        if subject.name == name:
            return subject
    for subject in subjects:
        if name in subject.name or subject.name in name:
            return subject
    return None


def _resolve_chapter(db: Session, subject: Subject | None, name: str | None) -> Chapter | None:
    name = (name or "").strip()
    if not name or not subject:
        return None
    chapters = db.scalars(
        select(Chapter)
        .where(
            Chapter.subject_id == subject.id,
            Chapter.is_deleted.is_(False),
        )
        .order_by(Chapter.sort_order, Chapter.id)
    ).all()
    for chapter in chapters:
        if chapter.name == name:
            return chapter
    for chapter in chapters:
        if name in chapter.name or chapter.name in name:
            return chapter
    return None


def _default_subject(db: Session, session: ChatSession) -> Subject | None:
    if session.subject_id:
        subject = db.scalar(
            select(Subject).where(
                Subject.id == session.subject_id,
                Subject.is_deleted.is_(False),
            )
        )
        if subject:
            return subject
    subjects = db.scalars(
        select(Subject)
        .where(Subject.is_deleted.is_(False))
        .order_by(Subject.sort_order, Subject.id)
    ).all()
    return subjects[0] if len(subjects) == 1 else None


def _tool_list_subjects(db: Session, _: dict, __: ChatSession) -> tuple[Any, ChatToolTraceOut]:
    subjects = subject_service.list_subjects(db)
    data = [
        {
            "id": item.id,
            "name": item.name,
            "chapters": [{"id": chapter.id, "name": chapter.name} for chapter in item.chapters],
        }
        for item in subjects
    ]
    return data, ChatToolTraceOut(
        name="list_subjects",
        label=TOOL_LABELS["list_subjects"],
        detail=f"{len(data)} 个科目",
    )


def _tool_get_stats(db: Session, args: dict, session: ChatSession) -> tuple[Any, ChatToolTraceOut]:
    subject = _resolve_subject(db, args.get("subjectName")) or _default_subject(db, session)
    if not subject:
        return (
            {"error": "没有找到科目，请先确认用户想查哪个科目，或者先新增科目。"},
            ChatToolTraceOut(
                name="get_stats",
                label=TOOL_LABELS["get_stats"],
                detail="未找到科目",
            ),
        )
    chapter = _resolve_chapter(db, subject, args.get("chapterName"))
    if args.get("chapterName") and not chapter:
        return (
            {"error": f"科目「{subject.name}」下没有找到章节「{args.get('chapterName')}」。"},
            ChatToolTraceOut(
                name="get_stats",
                label=TOOL_LABELS["get_stats"],
                detail="未找到章节",
            ),
        )
    stats = stats_service.get_stats(db, subject.id, chapter.id if chapter else None)
    data = {
        "subject": subject.name,
        "chapter": chapter.name if chapter else None,
        **stats.model_dump(),
    }
    detail = f"{subject.name}"
    if chapter:
        detail += f" · {chapter.name}"
    detail += f" · 待复习 {stats.active} 道"
    return data, ChatToolTraceOut(
        name="get_stats",
        label=TOOL_LABELS["get_stats"],
        detail=detail,
    )


def _tool_search_mistakes(
    db: Session, args: dict, session: ChatSession
) -> tuple[Any, ChatToolTraceOut]:
    subject = _resolve_subject(db, args.get("subjectName")) or _default_subject(db, session)
    if args.get("subjectName") and not subject:
        return (
            {"error": f"没有找到科目「{args.get('subjectName')}」。"},
            ChatToolTraceOut(
                name="search_mistakes",
                label=TOOL_LABELS["search_mistakes"],
                detail="未找到科目",
            ),
        )
    chapter = None
    if args.get("chapterName"):
        if not subject:
            return (
                {"error": "按章节检索时需要先指定科目。"},
                ChatToolTraceOut(
                    name="search_mistakes",
                    label=TOOL_LABELS["search_mistakes"],
                    detail="缺少科目",
                ),
            )
        chapter = _resolve_chapter(db, subject, args.get("chapterName"))
        if not chapter:
            return (
                {"error": f"科目「{subject.name}」下没有找到章节「{args.get('chapterName')}」。"},
                ChatToolTraceOut(
                    name="search_mistakes",
                    label=TOOL_LABELS["search_mistakes"],
                    detail="未找到章节",
                ),
            )

    try:
        limit = int(args.get("limit") or 5)
    except (TypeError, ValueError):
        limit = 5
    limit = max(1, min(limit, 10))

    status = str(args.get("status") or "active")
    if status not in {"active", "mastered", "all"}:
        status = "active"

    conditions = [
        Mistake.is_deleted.is_(False),
        Subject.is_deleted.is_(False),
        Chapter.is_deleted.is_(False),
    ]
    if subject:
        conditions.append(Mistake.subject_id == subject.id)
    if chapter:
        conditions.append(Mistake.chapter_id == chapter.id)
    if status == "active":
        conditions.append(Mistake.understood.is_(False))
    elif status == "mastered":
        conditions.append(Mistake.understood.is_(True))

    keyword = str(args.get("keyword") or "").strip()
    if keyword:
        pattern = f"%{keyword}%"
        conditions.append(
            or_(
                Mistake.stem.ilike(pattern),
                Mistake.topic.ilike(pattern),
                Mistake.my_answer.ilike(pattern),
                Mistake.correct_answer.ilike(pattern),
            )
        )

    mistakes = (
        db.scalars(
            select(Mistake)
            .join(Subject, Mistake.subject_id == Subject.id)
            .join(Chapter, Mistake.chapter_id == Chapter.id)
            .where(*conditions)
            .order_by(Mistake.created_at.desc(), Mistake.id.desc())
            .limit(limit)
            .options(joinedload(Mistake.subject), joinedload(Mistake.chapter))
        )
        .unique()
        .all()
    )

    data = [
        {
            "id": item.id,
            "subject": item.subject.name,
            "chapter": item.chapter.name,
            "topic": item.topic,
            "type": item.type,
            "stem": _clip(item.stem, 160),
            "myAnswer": _clip(item.my_answer, 120),
            "correctAnswer": _clip(item.correct_answer, 160),
            "understood": item.understood,
            "createdAt": format_local(item.created_at),
        }
        for item in mistakes
    ]
    scope = subject.name if subject else "全部科目"
    if chapter:
        scope += f" · {chapter.name}"
    detail = f"{scope} · 匹配 {len(data)} 条"
    return data, ChatToolTraceOut(
        name="search_mistakes",
        label=TOOL_LABELS["search_mistakes"],
        detail=detail,
    )


def _tool_get_mistake_detail(
    db: Session, args: dict, _: ChatSession
) -> tuple[Any, ChatToolTraceOut]:
    try:
        mistake_id = int(args.get("mistakeId"))
    except (TypeError, ValueError):
        return (
            {"error": "mistakeId 必须是整数。"},
            ChatToolTraceOut(
                name="get_mistake_detail",
                label=TOOL_LABELS["get_mistake_detail"],
                detail="参数错误",
            ),
        )
    try:
        mistake = mistake_service.get_mistake(db, mistake_id)
    except BusinessError:
        return (
            {"error": f"没有找到 ID 为 {mistake_id} 的错题。"},
            ChatToolTraceOut(
                name="get_mistake_detail",
                label=TOOL_LABELS["get_mistake_detail"],
                detail=f"#{mistake_id} 不存在",
            ),
        )
    data = mistake.model_dump()
    data["stem"] = _clip(data.get("stem") or "", 1200)
    detail = f"#{mistake_id} · {mistake.topic or mistake.chapter}"
    return data, ChatToolTraceOut(
        name="get_mistake_detail",
        label=TOOL_LABELS["get_mistake_detail"],
        detail=detail,
    )


TOOL_HANDLERS = {
    "list_subjects": _tool_list_subjects,
    "get_stats": _tool_get_stats,
    "search_mistakes": _tool_search_mistakes,
    "get_mistake_detail": _tool_get_mistake_detail,
}


def _execute_tool(
    db: Session, name: str, args: dict, session: ChatSession
) -> tuple[Any, ChatToolTraceOut]:
    handler = TOOL_HANDLERS.get(name)
    if not handler:
        return (
            {"error": f"未知工具：{name}"},
            ChatToolTraceOut(name=name or "unknown", label="未知工具", detail="已跳过"),
        )
    return handler(db, args, session)


# ---------- DeepSeek Agent ----------


def _content_text(content: Any) -> str:
    if isinstance(content, list):
        return "".join(
            str(part.get("text", "")) if isinstance(part, dict) else str(part) for part in content
        ).strip()
    return str(content or "").strip()


def _chat_completion(
    settings: Settings,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    base = settings.deepseek_base_url.rstrip("/").removesuffix("/v1")
    url = f"{base}/chat/completions"
    payload: dict[str, Any] = {
        "model": settings.deepseek_chat_model,
        "messages": messages,
        "temperature": 0.6,
        "max_tokens": 2400,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    if not settings.deepseek_chat_thinking:
        payload["thinking"] = {"type": "disabled"}

    attempts = [payload]
    fallback = {key: value for key, value in payload.items() if key != "thinking"}
    if fallback != payload:
        attempts.append(fallback)

    headers = {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }
    last_error = ""
    for index, body in enumerate(attempts):
        try:
            with httpx.Client(timeout=settings.chat_timeout_seconds) as client:
                response = client.post(url, headers=headers, json=body)
        except httpx.TimeoutException as exc:
            raise BusinessError(15004, "聊天超时，请稍后再试", 504) from exc
        except httpx.HTTPError as exc:
            raise BusinessError(15003, "聊天服务不可用，请稍后再试", 503) from exc

        if response.status_code in (400, 422) and index == 0 and len(attempts) > 1:
            last_error = response.text[:500]
            continue
        if response.status_code in (401, 403):
            raise BusinessError(15003, "DeepSeek API Key 无效或无权限", 503)
        if response.status_code == 429:
            raise BusinessError(15003, "聊天服务繁忙，请稍后再试", 503)
        if response.status_code >= 400:
            raise BusinessError(
                15003,
                f"聊天服务调用失败（{response.status_code}）",
                503,
                {"detail": response.text[:500]},
            )
        try:
            data = response.json()
        except ValueError as exc:
            last_error = response.text[:500]
            if index == 0 and len(attempts) > 1:
                continue
            raise BusinessError(15005, "聊天服务返回内容异常", 502) from exc
        try:
            return data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise BusinessError(15005, "聊天服务返回结构异常", 502) from exc

    raise BusinessError(
        15005,
        "聊天服务没有返回有效结果",
        502,
        {"detail": last_error},
    )


def _clean_tool_calls(tool_calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned = []
    for call in tool_calls:
        function = call.get("function") or {}
        cleaned.append(
            {
                "id": call.get("id") or "",
                "type": "function",
                "function": {
                    "name": function.get("name") or "",
                    "arguments": function.get("arguments") or "{}",
                },
            }
        )
    return cleaned


def _system_prompt(subject_name: str | None) -> str:
    if subject_name:
        context = f"用户当前选中的科目是「{subject_name}」。没有特别说明科目时，优先查这个科目。"
    else:
        context = "用户当前没有选中科目，需要先确认要查哪个科目。"
    return (
        f"{SYSTEM_PROMPT}\n"
        f"今天是 {local_today().isoformat()}。{context}\n"
        "可用的工具：list_subjects、get_stats、search_mistakes、get_mistake_detail。"
    )


def _run_deepseek_agent(
    db: Session,
    settings: Settings,
    session: ChatSession,
    subject_name: str | None,
    history: list[ChatMessage],
    text: str,
) -> tuple[str, list[ChatToolTraceOut]]:
    messages: list[dict[str, Any]] = [{"role": "system", "content": _system_prompt(subject_name)}]
    for item in history:
        if item.role in {"user", "assistant"} and item.content:
            messages.append({"role": item.role, "content": item.content})
    messages.append({"role": "user", "content": text})

    traces: list[ChatToolTraceOut] = []
    rounds = max(1, settings.chat_max_tool_rounds)

    for _ in range(rounds):
        message = _chat_completion(settings, messages, CHAT_TOOLS)
        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            content = _content_text(message.get("content"))
            return content or FALLBACK_REPLY, traces

        clean_calls = _clean_tool_calls(tool_calls)
        messages.append(
            {
                "role": "assistant",
                "content": _content_text(message.get("content")),
                "tool_calls": clean_calls,
            }
        )
        for call in clean_calls:
            name = call["function"]["name"]
            raw_args = call["function"]["arguments"]
            try:
                args = json.loads(raw_args) if raw_args else {}
                if not isinstance(args, dict):
                    args = {}
            except json.JSONDecodeError:
                args = {}
            result, trace = _execute_tool(db, name, args, session)
            traces.append(trace)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "name": name,
                    "content": json.dumps(result, ensure_ascii=False, default=str),
                }
            )

    # 工具轮次用完，强制模型基于已有结果给出最终回答
    message = _chat_completion(settings, messages, None)
    content = _content_text(message.get("content"))
    return content or FALLBACK_REPLY, traces


def _mock_agent(db: Session, session: ChatSession, text: str) -> tuple[str, list[ChatToolTraceOut]]:
    subject = _default_subject(db, session)
    if subject:
        stats = stats_service.get_stats(db, subject.id, None)
        reply = (
            f"（本地模拟）收到啦：{_clip(text, 30)}\n\n"
            f"「{subject.name}」现在有 {stats.active} 道待复习、"
            f"{stats.mastered} 道已掌握，今天新增 {stats.todayNew} 道。\n\n"
            "配置 DEEPSEEK_API_KEY 后，我就能真的帮你检索错题和讲题了。"
        )
        trace = ChatToolTraceOut(
            name="get_stats",
            label=TOOL_LABELS["get_stats"],
            detail=f"{subject.name} · 待复习 {stats.active} 道",
        )
        return reply, [trace]

    reply = (
        f"（本地模拟）收到啦：{_clip(text, 30)}\n\n"
        "现在还没有科目。先新增一个科目、录入几道错题，我就能帮你整理了。"
    )
    return reply, []


def send_message(
    db: Session,
    session_id: int,
    payload: ChatSendIn,
    settings: Settings | None = None,
) -> ChatSendOut:
    settings = settings or get_settings()
    session = _get_session_model(db, session_id)

    if payload.subjectId:
        subject_service.get_subject(db, payload.subjectId)
        session.subject_id = payload.subjectId

    subject = (
        db.scalar(
            select(Subject).where(
                Subject.id == session.subject_id,
                Subject.is_deleted.is_(False),
            )
        )
        if session.subject_id
        else None
    )
    subject_name = subject.name if subject else None

    history = list(
        reversed(
            db.scalars(
                select(ChatMessage)
                .where(
                    ChatMessage.session_id == session.id,
                    ChatMessage.is_deleted.is_(False),
                )
                .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
                .limit(max(2, settings.chat_history_limit))
            ).all()
        )
    )

    provider = (settings.chat_provider or "deepseek").strip().lower()
    if provider == "mock" or not settings.deepseek_api_key:
        reply, traces = _mock_agent(db, session, payload.text)
    elif provider == "deepseek":
        reply, traces = _run_deepseek_agent(
            db, settings, session, subject_name, history, payload.text
        )
    else:
        raise BusinessError(15003, f"不支持的聊天服务：{provider}", 500)

    now = now_utc()
    user_message = ChatMessage(
        session_id=session.id,
        role="user",
        content=payload.text,
        tools=[],
        meta={},
    )
    assistant_message = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=reply,
        tools=[item.model_dump() for item in traces],
        meta={},
    )
    db.add_all([user_message, assistant_message])

    if not session.title or session.title == DEFAULT_TITLE:
        session.title = _clip(payload.text, 18)
    session.updated_at = now
    db.flush()

    session.messages.extend([user_message, assistant_message])
    db.commit()
    db.refresh(session)

    return ChatSendOut(
        session=_session_out(session),
        userMessage=_message_out(user_message),
        assistantMessage=_message_out(assistant_message),
    )
