from __future__ import annotations

import json
import logging
import operator
import os
import sqlite3
import threading
from dataclasses import dataclass
from typing import Annotated, Any, TypedDict
from uuid import uuid4

import httpx
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import Settings, get_settings
from app.core.errors import BusinessError
from app.core.time import format_local, local_today, now_utc
from app.models import Chapter, ChatMessage, ChatSession, Mistake, Subject
from app.question import clean_option_text, option_keys
from app.schemas import (
    ChatMessageOut,
    ChatMistakeCardOut,
    ChatMistakeDraftOut,
    ChatPendingActionOut,
    ChatResumeIn,
    ChatSendIn,
    ChatSendOut,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionOut,
    ChatSessionUpdate,
    ChatToolTraceOut,
    MistakeCreate,
    SubQuestionIn,
)
from app.services import mistakes as mistake_service
from app.services import stats as stats_service
from app.services import subjects as subject_service

logger = logging.getLogger(__name__)

DEFAULT_TITLE = "新的对话"
FALLBACK_REPLY = "我这边没组织好语言，换个问法再问我一次吧～"

SYSTEM_PROMPT = (
    "你是「错题喵」，一只住在用户桌面上的错题本助手，性格温和、有点可爱，但回答要务实。\n"
    "你可以调用工具查询用户的科目、章节、错题、统计和题目详情，也可以帮用户录入错题。"
    "工具返回的数据是唯一事实来源，绝对不要编造不存在的错题、统计或章节。\n"
    "回答使用简体中文，简洁、口语化，可以用少量 Markdown 列表。"
    "不要一次倾倒太多题目，先给结论，再给 1~3 个最相关的例子。\n"
    "如果用户问复习计划，结合待复习数量、章节分布和已掌握情况给出可执行的建议。\n"
    "如果用户问某道题，先用工具找到它，再结合题干、我的答案、正确答案和题目解析讲解。\n"
    "如果工具没有查到数据，就如实说明，并建议用户先录入错题。\n"
    "当用户想录入错题时，先通过对话补齐科目、章节、题干、我的答案、正确答案；"
    "选择题还要选项，综合题还要每个小问的题干、答案和解析。信息不全就先追问，不要猜。"
    "科目和章节尤其不能猜：用户没有明确说科目或章节时，必须先问清楚再录入，"
    "不要默认使用用户当前选中的科目。"
    "如果用户说的科目不存在，先告诉用户，并询问是否要新建这个科目；"
    "用户明确同意后调用 create_subject，再继续录入。"
    "如果用户说的章节不存在，先告诉用户，并询问是新建章节还是选已有章节；"
    "用户明确同意新建后调用 create_chapter，再继续录入。"
    "没有得到用户明确同意时，绝对不能调用 create_subject 或 create_chapter。"
    "整理好后要在回复里把科目和章节一起复述给用户，再调用 create_mistake，"
    "系统会弹出确认卡片，只有用户确认后才会真正写入。"
    "错题的特点就是我的答案和正确答案不一致，这是正常的，不要因为两个答案不同就停下来追问。"
    "用户明确给出题型时按用户的题型录入；简答题答案即使是字母也按原文保存，不要擅自改成选择题。"
    "工具返回 status=created 时，说明用户已经确认并录入成功，直接告诉用户结果，不要再要求确认。"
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
    {
        "type": "function",
        "function": {
            "name": "create_mistake",
            "description": (
                "把一道错题录入错题本。只有在题干、我的答案、正确答案都明确后才调用；"
                "选择题还需要选项和字母答案，综合题需要每个小问的题干、答案和解析。"
                "调用前必须先在对话里向用户复述并确认科目和章节，subjectName 和 chapterName 都要明确传入，"
                "不能省略、不能猜。"
                "调用后系统会先把整理结果交给用户确认，用户确认后才真正写入。"
            ),
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "subjectName": {
                        "type": "string",
                        "description": "科目名称，必填。必须来自用户明确说明或已确认；不存在时先询问用户是否新建。",
                    },
                    "chapterName": {
                        "type": "string",
                        "description": "章节名称，必填。必须来自用户明确说明或已确认；不存在时先询问用户是否新建。",
                    },
                    "topic": {
                        "type": "string",
                        "description": "知识点 / 题目主题，可选，默认使用章节名。",
                    },
                    "stem": {
                        "type": "string",
                        "description": "题干。综合题填共用材料 / 题干。",
                    },
                    "type": {
                        "type": "string",
                        "enum": ["short", "choice", "composite"],
                        "description": "short=简答题，choice=选择题，composite=综合题。",
                    },
                    "options": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "选择题选项，按 A/B/C/D 顺序，不要带字母前缀。",
                    },
                    "myAnswer": {
                        "type": "string",
                        "description": "我的答案。选择题用字母，如 AC；综合题留空。",
                    },
                    "correctAnswer": {
                        "type": "string",
                        "description": "正确答案。选择题用字母，如 AC；综合题留空。",
                    },
                    "analysis": {
                        "type": "string",
                        "description": "题目解析，可选。综合题留空，解析写在每个小问里。",
                    },
                    "subQuestions": {
                        "type": "array",
                        "description": "综合题的小问列表。",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "stem": {"type": "string"},
                                "myAnswer": {"type": "string"},
                                "correctAnswer": {"type": "string"},
                                "analysis": {"type": "string"},
                            },
                            "required": ["stem", "myAnswer", "correctAnswer", "analysis"],
                        },
                    },
                },
                "required": ["subjectName", "chapterName", "stem", "type"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_subject",
            "description": (
                "新建一个科目。只在用户明确同意新建这个科目后才调用；"
                "科目已存在时返回 exists，直接使用已有科目即可，不要重复创建。"
            ),
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "科目名称，最多 10 个字。",
                    }
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_chapter",
            "description": (
                "在指定科目下新建章节。只在用户明确同意新建这个章节后才调用；"
                "科目必须已经存在，章节已存在时返回 exists。"
            ),
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "subjectName": {
                        "type": "string",
                        "description": "章节所属的科目名称，必填。",
                    },
                    "name": {
                        "type": "string",
                        "description": "章节名称，最多 12 个字。",
                    },
                },
                "required": ["subjectName", "name"],
            },
        },
    },
]

TOOL_LABELS = {
    "list_subjects": "查看科目",
    "get_stats": "读取统计",
    "search_mistakes": "检索错题",
    "get_mistake_detail": "调出错题详情",
    "create_mistake": "录入错题",
    "create_subject": "新建科目",
    "create_chapter": "新建章节",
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
    meta = message.meta or {}
    cards = [
        ChatMistakeCardOut(**item)
        for item in (meta.get("cards") or [])
        if isinstance(item, dict) and item.get("id")
    ]
    pending_raw = meta.get("pending")
    pending = None
    if isinstance(pending_raw, dict):
        draft_raw = pending_raw.get("draft")
        if isinstance(draft_raw, dict):
            pending = ChatPendingActionOut(
                kind=str(pending_raw.get("kind") or "create_mistake"),
                status=str(pending_raw.get("status") or "pending"),
                draft=ChatMistakeDraftOut(**draft_raw),
            )
    return ChatMessageOut(
        id=message.id,
        role="assistant" if message.role == "assistant" else "user",
        text=message.content or "",
        tools=tools,
        cards=cards,
        pendingAction=pending,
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
    for message in session.messages:
        meta = message.meta or {}
        pending = meta.get("pending")
        if isinstance(pending, dict) and pending.get("threadId"):
            _delete_thread(get_settings(), str(pending["threadId"]))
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


def _resolve_chapter(
    db: Session,
    subject: Subject | None,
    name: str | None,
    fuzzy: bool = True,
) -> Chapter | None:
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
    if not fuzzy:
        return None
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
            "subjectId": item.subject_id,
            "subject": item.subject.name,
            "chapterId": item.chapter_id,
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


def _tool_create_subject(
    db: Session, args: dict, _: ChatSession
) -> tuple[Any, ChatToolTraceOut]:
    name = str(args.get("name") or args.get("subjectName") or "").strip()

    def fail(message: str, detail: str) -> tuple[Any, ChatToolTraceOut]:
        return (
            {"error": message},
            ChatToolTraceOut(
                name="create_subject",
                label=TOOL_LABELS["create_subject"],
                detail=detail,
            ),
        )

    if not name:
        return fail("请先告诉我要新建哪个科目。", "缺少科目名称")

    existing = db.scalar(
        select(Subject).where(Subject.name == name, Subject.is_deleted.is_(False))
    )
    if existing:
        return (
            {
                "status": "exists",
                "subject": {"id": existing.id, "name": existing.name},
                "message": f"科目「{existing.name}」已经存在，直接使用它即可。",
            },
            ChatToolTraceOut(
                name="create_subject",
                label=TOOL_LABELS["create_subject"],
                detail="已存在",
            ),
        )

    try:
        created = subject_service.create_subject(db, name, "📘")
    except BusinessError as exc:
        return fail(exc.msg, _clip(exc.msg, 28))

    return (
        {
            "status": "created",
            "subject": {"id": created.id, "name": created.name},
            "message": "科目已创建，可以继续录入错题。",
        },
        ChatToolTraceOut(
            name="create_subject",
            label=TOOL_LABELS["create_subject"],
            detail=created.name,
        ),
    )


def _tool_create_chapter(
    db: Session, args: dict, _: ChatSession
) -> tuple[Any, ChatToolTraceOut]:
    subject_name = str(args.get("subjectName") or "").strip()
    name = str(args.get("name") or args.get("chapterName") or "").strip()

    def fail(message: str, detail: str) -> tuple[Any, ChatToolTraceOut]:
        return (
            {"error": message},
            ChatToolTraceOut(
                name="create_chapter",
                label=TOOL_LABELS["create_chapter"],
                detail=detail,
            ),
        )

    if not name:
        return fail("请先告诉我要新建的章节名称。", "缺少章节名称")
    if not subject_name:
        return fail("请先确认要在哪个科目下新建章节。", "缺少科目")

    subject = _resolve_subject(db, subject_name)
    if not subject:
        return fail(
            f"没有找到科目「{subject_name}」，请先和用户确认是否新建这个科目。",
            "未找到科目",
        )

    existing = db.scalar(
        select(Chapter).where(
            Chapter.subject_id == subject.id,
            Chapter.name == name,
            Chapter.is_deleted.is_(False),
        )
    )
    if existing:
        return (
            {
                "status": "exists",
                "chapter": {
                    "id": existing.id,
                    "subjectId": existing.subject_id,
                    "name": existing.name,
                },
                "message": f"科目「{subject.name}」下已经有章节「{existing.name}」。",
            },
            ChatToolTraceOut(
                name="create_chapter",
                label=TOOL_LABELS["create_chapter"],
                detail="已存在",
            ),
        )

    try:
        created = subject_service.create_chapter(db, subject.id, name)
    except BusinessError as exc:
        return fail(exc.msg, _clip(exc.msg, 28))

    return (
        {
            "status": "created",
            "chapter": {
                "id": created.id,
                "subjectId": created.subjectId,
                "name": created.name,
            },
            "message": "章节已创建，可以继续录入错题。",
        },
        ChatToolTraceOut(
            name="create_chapter",
            label=TOOL_LABELS["create_chapter"],
            detail=f"{subject.name} · {created.name}",
        ),
    )


TOOL_HANDLERS = {
    "list_subjects": _tool_list_subjects,
    "get_stats": _tool_get_stats,
    "search_mistakes": _tool_search_mistakes,
    "get_mistake_detail": _tool_get_mistake_detail,
    "create_subject": _tool_create_subject,
    "create_chapter": _tool_create_chapter,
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
    for index, call in enumerate(tool_calls):
        function = call.get("function") or {}
        cleaned.append(
            {
                "id": call.get("id") or f"call_{index}",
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
        "可用的工具：list_subjects、get_stats、search_mistakes、get_mistake_detail、"
        "create_mistake、create_subject、create_chapter。"
    )


class AgentState(TypedDict, total=False):
    """LangGraph 里保存一轮对话的消息、工具轨迹和待确认草稿。"""

    messages: Annotated[list[dict[str, Any]], operator.add]
    traces: Annotated[list[dict[str, Any]], operator.add]
    cards: Annotated[list[dict[str, Any]], operator.add]
    pending_calls: list[dict[str, Any]]
    call_index: int
    rounds: int


@dataclass
class PreparedCreate:
    subject: Subject | None
    chapter: Chapter | None
    chapter_name: str
    create_chapter: bool
    draft: dict[str, Any]
    error: str = ""


@dataclass
class AgentRun:
    text: str
    traces: list[ChatToolTraceOut]
    cards: list[dict[str, Any]]
    pending: dict[str, Any] | None = None


_checkpointer_lock = threading.Lock()
_checkpointer: SqliteSaver | None = None
_checkpointer_path: str | None = None
_graph_lock = threading.RLock()


def _get_checkpointer(settings: Settings) -> SqliteSaver:
    global _checkpointer, _checkpointer_path
    path = settings.chat_checkpoint_path or "data/chat_checkpoints.sqlite"
    with _checkpointer_lock:
        if _checkpointer is not None and _checkpointer_path == path:
            return _checkpointer
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        connection = sqlite3.connect(path, check_same_thread=False, timeout=30)
        _checkpointer = SqliteSaver(connection)
        _checkpointer_path = path
        return _checkpointer


def _delete_thread(settings: Settings, thread_id: str) -> None:
    try:
        with _graph_lock:
            _get_checkpointer(settings).delete_thread(thread_id)
    except Exception:
        logger.warning("清理聊天检查点失败：%s", thread_id, exc_info=True)


def _parse_tool_args(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        args = json.loads(raw) if raw else {}
    except (TypeError, json.JSONDecodeError):
        return {}
    return args if isinstance(args, dict) else {}


def _card_from_data(data: Any) -> dict[str, Any] | None:
    if not isinstance(data, dict):
        return None
    try:
        mistake_id = int(data.get("id"))
        subject_id = int(data.get("subjectId"))
    except (TypeError, ValueError):
        return None
    return {
        "id": mistake_id,
        "subjectId": subject_id,
        "subject": str(data.get("subject") or ""),
        "chapter": str(data.get("chapter") or ""),
        "topic": str(data.get("topic") or ""),
        "stem": _clip(str(data.get("stem") or ""), 120),
        "type": str(data.get("type") or "short"),
        "understood": bool(data.get("understood")),
    }


def _cards_from_tool(name: str, result: Any) -> list[dict[str, Any]]:
    if name == "search_mistakes" and isinstance(result, list):
        return [card for item in result if (card := _card_from_data(item))]
    if name == "get_mistake_detail":
        card = _card_from_data(result)
        return [card] if card else []
    return []


def _prepare_create_mistake(
    db: Session,
    session: ChatSession,
    args: dict[str, Any],
    strict_chapter: bool = False,
) -> PreparedCreate:
    """校验模型整理的题目；科目和章节必须明确，信息不全时让模型继续追问。"""
    subject_name = str(args.get("subjectName") or "").strip()
    chapter_name = str(args.get("chapterName") or "").strip()
    subject: Subject | None = None

    def fail(message: str) -> PreparedCreate:
        return PreparedCreate(
            subject=subject,
            chapter=None,
            chapter_name=chapter_name,
            create_chapter=False,
            draft={},
            error=message,
        )

    # 科目和章节必须由模型从对话里明确拿到，不能默认用当前科目，
    # 否则用户聊的是别的科目时容易录错地方。
    if not subject_name:
        return fail("请先和用户确认要录入哪个科目，确认后再录入。")
    subject = _resolve_subject(db, subject_name)
    if not subject:
        return fail(
            f"没有找到科目「{subject_name}」。先告诉用户，并询问是否要新建这个科目；"
            "用户同意后调用 create_subject，再重新录入。"
        )

    chapters = db.scalars(
        select(Chapter)
        .where(
            Chapter.subject_id == subject.id,
            Chapter.is_deleted.is_(False),
        )
        .order_by(Chapter.sort_order, Chapter.id)
    ).all()
    if not chapter_name:
        if chapters:
            names = "、".join(item.name for item in chapters[:8])
            return fail(
                f"请先和用户确认「{subject.name}」的章节，已有：{names}；"
                "如果用户想新建章节，确认后调用 create_chapter。"
            )
        return fail(
            f"「{subject.name}」还没有章节，请先询问用户是否新建，"
            "用户同意后调用 create_chapter 再录入。"
        )

    chapter = _resolve_chapter(db, subject, chapter_name, fuzzy=not strict_chapter)
    create_chapter = False
    if not chapter:
        if len(chapter_name) > 12:
            return fail("章节名称最多 12 个字，请换一个短一点的章节名。")
        create_chapter = True
    else:
        chapter_name = chapter.name

    stem = str(args.get("stem") or "").strip()
    if not stem:
        return fail("还缺题干，请把题目内容发给我。")

    type_value = str(args.get("type") or "short").strip().lower()
    if type_value not in {"short", "choice", "composite"}:
        return fail("题型只能是简答题、选择题或综合题。")

    options = [
        clean_option_text(str(item))
        for item in (args.get("options") or [])
        if item is not None and str(item).strip()
    ]
    my_answer = str(args.get("myAnswer") or "").strip()
    correct_answer = str(args.get("correctAnswer") or "").strip()
    analysis = str(args.get("analysis") or "").strip()
    topic = str(args.get("topic") or "").strip() or chapter_name or "未分类"

    sub_questions: list[dict[str, str]] = []
    if type_value == "composite":
        for item in args.get("subQuestions") or []:
            if not isinstance(item, dict):
                continue
            sub = {
                "stem": str(item.get("stem") or "").strip(),
                "myAnswer": str(item.get("myAnswer") or "").strip(),
                "correctAnswer": str(item.get("correctAnswer") or "").strip(),
                "analysis": str(item.get("analysis") or "").strip(),
            }
            if any(sub.values()):
                sub_questions.append(sub)
        if not sub_questions:
            return fail("综合题还需要每个小问的题干、我的答案、正确答案和解析。")
        for index, item in enumerate(sub_questions, start=1):
            if not item["stem"]:
                return fail(f"第 {index} 个小问还缺题干。")
            if not item["myAnswer"]:
                return fail(f"第 {index} 个小问还缺我的答案。")
            if not item["correctAnswer"]:
                return fail(f"第 {index} 个小问还缺正确答案。")
            if not item["analysis"]:
                return fail(f"第 {index} 个小问还缺题目解析。")
        my_answer = ""
        correct_answer = ""
        analysis = ""
    elif type_value == "choice":
        if len(options) < 2:
            return fail("选择题至少需要 2 个选项。")
        my_keys = option_keys(my_answer, options)
        correct_keys = option_keys(correct_answer, options)
        if not my_keys:
            return fail("选择题的「我的答案」请用选项字母，例如 AC。")
        if not correct_keys:
            return fail("选择题的「正确答案」请用选项字母，例如 AC。")
        my_answer = "".join(my_keys)
        correct_answer = "".join(correct_keys)
    else:
        if not my_answer:
            return fail("还缺「我的答案」，请把当时写的答案发给我。")
        if not correct_answer:
            return fail("还缺「正确答案」，请把正确答案发给我。")
        options = []

    draft = {
        "subjectId": subject.id,
        "subject": subject.name,
        "chapterId": chapter.id if chapter else None,
        "chapter": chapter_name,
        "createChapter": create_chapter,
        "topic": topic,
        "stem": stem,
        "type": type_value,
        "options": options,
        "subQuestions": sub_questions,
        "myAnswer": my_answer,
        "correctAnswer": correct_answer,
        "analysis": analysis,
    }
    return PreparedCreate(
        subject=subject,
        chapter=chapter,
        chapter_name=chapter_name,
        create_chapter=create_chapter,
        draft=draft,
    )


def _commit_create_mistake(
    db: Session,
    session: ChatSession,
    prepared: PreparedCreate,
    override: dict[str, Any] | None = None,
) -> tuple[Any, ChatToolTraceOut, list[dict[str, Any]]]:
    args = {
        "subjectName": prepared.subject.name if prepared.subject else "",
        "chapterName": prepared.chapter_name,
        "topic": prepared.draft.get("topic"),
        "stem": prepared.draft.get("stem"),
        "type": prepared.draft.get("type"),
        "options": prepared.draft.get("options"),
        "myAnswer": prepared.draft.get("myAnswer"),
        "correctAnswer": prepared.draft.get("correctAnswer"),
        "analysis": prepared.draft.get("analysis"),
        "subQuestions": prepared.draft.get("subQuestions"),
    }
    if isinstance(override, dict):
        for key in (
            "subjectName",
            "chapterName",
            "topic",
            "stem",
            "type",
            "options",
            "subQuestions",
            "myAnswer",
            "correctAnswer",
            "analysis",
        ):
            if key in override and override[key] is not None:
                args[key] = override[key]

    strict_chapter = isinstance(override, dict) and bool(
        str(override.get("chapterName") or "").strip()
    )
    prepared = _prepare_create_mistake(db, session, args, strict_chapter=strict_chapter)

    def failed(message: str) -> tuple[Any, ChatToolTraceOut, list[dict[str, Any]]]:
        return (
            {"error": message},
            ChatToolTraceOut(
                name="create_mistake",
                label=TOOL_LABELS["create_mistake"],
                detail="信息还不完整",
            ),
            [],
        )

    if prepared.error or prepared.subject is None:
        return failed(prepared.error or "录入信息不完整")

    chapter_id = prepared.chapter.id if prepared.chapter else None
    if prepared.create_chapter:
        created_chapter = subject_service.create_chapter(
            db, prepared.subject.id, prepared.chapter_name
        )
        chapter_id = created_chapter.id
    if not chapter_id:
        return failed("没有找到可用的章节，请重新告诉我要录入哪个章节。")

    payload = MistakeCreate(
        subjectId=prepared.subject.id,
        chapterId=chapter_id,
        topic=prepared.draft.get("topic") or "",
        stem=prepared.draft.get("stem") or "",
        type=prepared.draft.get("type") or "short",
        options=prepared.draft.get("options") or [],
        subQuestions=[SubQuestionIn(**item) for item in prepared.draft.get("subQuestions") or []],
        myAnswer=prepared.draft.get("myAnswer") or "",
        correctAnswer=prepared.draft.get("correctAnswer") or "",
        analysis=prepared.draft.get("analysis") or "",
    )
    try:
        created = mistake_service.create_mistake(db, payload)
    except BusinessError as exc:
        return failed(exc.msg)

    card = _card_from_data(created.model_dump())
    result = {
        "status": "created",
        "message": (
            "用户已经确认录入，这道错题已经成功写入错题本。"
            "请直接告诉用户录入成功，不要再要求确认；可以提示用户点卡片查看详情。"
        ),
        "mistake": {
            "id": created.id,
            "subject": created.subject,
            "chapter": created.chapter,
            "topic": created.topic,
            "stem": _clip(created.stem, 160),
        },
    }
    return (
        result,
        ChatToolTraceOut(
            name="create_mistake",
            label=TOOL_LABELS["create_mistake"],
            detail=f"#{created.id} · {created.topic}",
        ),
        [card] if card else [],
    )


def _build_agent_graph(
    db: Session,
    settings: Settings,
    session: ChatSession,
):
    max_rounds = max(1, settings.chat_max_tool_rounds)

    def agent_node(state: AgentState) -> dict[str, Any]:
        rounds = int(state.get("rounds") or 0)
        use_tools = rounds < max_rounds
        message = _chat_completion(
            settings,
            list(state.get("messages") or []),
            CHAT_TOOLS if use_tools else None,
        )
        content = _content_text(message.get("content"))
        raw_calls = message.get("tool_calls") or []
        calls = _clean_tool_calls(raw_calls) if use_tools and raw_calls else []
        if calls:
            return {
                "messages": [
                    {
                        "role": "assistant",
                        "content": content,
                        "tool_calls": calls,
                    }
                ],
                "pending_calls": calls,
                "call_index": 0,
                "rounds": rounds + 1,
            }
        return {
            "messages": [{"role": "assistant", "content": content or FALLBACK_REPLY}],
            "pending_calls": [],
            "call_index": 0,
            "rounds": rounds + 1,
        }

    def agent_route(state: AgentState) -> str:
        calls = state.get("pending_calls") or []
        index = int(state.get("call_index") or 0)
        return "tool" if index < len(calls) else END

    def tool_node(state: AgentState) -> dict[str, Any]:
        calls = state.get("pending_calls") or []
        index = int(state.get("call_index") or 0)
        if index >= len(calls):
            return {"call_index": index}

        call = calls[index]
        function = call.get("function") or {}
        name = str(function.get("name") or "")
        args = _parse_tool_args(function.get("arguments"))
        cards: list[dict[str, Any]] = []

        if name == "create_mistake":
            prepared = _prepare_create_mistake(db, session, args)
            if prepared.error:
                result: Any = {"error": prepared.error}
                trace = ChatToolTraceOut(
                    name="create_mistake",
                    label=TOOL_LABELS["create_mistake"],
                    detail=_clip(prepared.error, 28),
                )
            else:
                decision = interrupt({"kind": "create_mistake", "draft": prepared.draft})
                approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
                if approved:
                    override = decision.get("draft") if isinstance(decision, dict) else None
                    result, trace, cards = _commit_create_mistake(
                        db, session, prepared, override
                    )
                else:
                    result = {
                        "status": "canceled",
                        "message": "用户取消了这次录入。请直接确认已取消，不要再次调用 create_mistake。",
                    }
                    trace = ChatToolTraceOut(
                        name="create_mistake",
                        label=TOOL_LABELS["create_mistake"],
                        detail="用户取消",
                    )
        else:
            result, trace = _execute_tool(db, name, args, session)
            cards = _cards_from_tool(name, result)

        update: dict[str, Any] = {
            "messages": [
                {
                    "role": "tool",
                    "tool_call_id": call.get("id") or f"call_{index}",
                    "name": name,
                    "content": json.dumps(result, ensure_ascii=False, default=str),
                }
            ],
            "traces": [trace.model_dump()],
            "call_index": index + 1,
        }
        if cards:
            update["cards"] = cards
        return update

    def tool_route(state: AgentState) -> str:
        calls = state.get("pending_calls") or []
        index = int(state.get("call_index") or 0)
        return "tool" if index < len(calls) else "agent"

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tool", tool_node)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", agent_route, {"tool": "tool", END: END})
    graph.add_conditional_edges("tool", tool_route, {"tool": "tool", "agent": "agent"})
    return graph.compile(checkpointer=_get_checkpointer(settings))


def _traces_from_state(state: dict[str, Any]) -> list[ChatToolTraceOut]:
    traces: list[ChatToolTraceOut] = []
    for item in state.get("traces") or []:
        if not isinstance(item, dict):
            continue
        try:
            traces.append(ChatToolTraceOut(**item))
        except TypeError:
            continue
    return traces


def _cards_from_state(state: dict[str, Any]) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    seen: set[int] = set()
    for item in state.get("cards") or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        try:
            mistake_id = int(item["id"])
        except (TypeError, ValueError):
            continue
        if mistake_id in seen:
            continue
        seen.add(mistake_id)
        cards.append(item)
    return cards


def _last_assistant_text(messages: list[dict[str, Any]], final_only: bool) -> str:
    last_assistant = next(
        (item for item in reversed(messages) if item.get("role") == "assistant"),
        None,
    )
    if not last_assistant:
        return ""
    if final_only and last_assistant.get("tool_calls"):
        return ""
    return _content_text(last_assistant.get("content"))


def _agent_result(
    state: dict[str, Any],
    result: dict[str, Any],
    thread_id: str,
    settings: Settings,
) -> AgentRun:
    traces = _traces_from_state(state)
    cards = _cards_from_state(state)
    messages = list(state.get("messages") or [])
    interrupts = result.get("__interrupt__") or []
    if interrupts:
        payload = interrupts[0].value if hasattr(interrupts[0], "value") else interrupts[0]
        if not isinstance(payload, dict):
            payload = {}
        pending = {
            "kind": "create_mistake",
            "status": "pending",
            "draft": payload.get("draft") or {},
            "threadId": thread_id,
        }
        draft = pending["draft"] if isinstance(pending["draft"], dict) else {}
        scope = " · ".join(
            item
            for item in (str(draft.get("subject") or ""), str(draft.get("chapter") or ""))
            if item
        )
        traces.append(
            ChatToolTraceOut(
                name="create_mistake",
                label=TOOL_LABELS["create_mistake"],
                detail=scope or "等待确认",
            )
        )
        preamble = _last_assistant_text(messages, final_only=False)
        return AgentRun(
            text=preamble or "我整理好了这道题，确认后我就录入错题本。",
            traces=traces,
            cards=cards,
            pending=pending,
        )

    text = _last_assistant_text(messages, final_only=True) or FALLBACK_REPLY
    _delete_thread(settings, thread_id)
    return AgentRun(text=text, traces=traces, cards=cards, pending=None)


def _run_langgraph_agent(
    db: Session,
    settings: Settings,
    session: ChatSession,
    subject_name: str | None,
    history: list[ChatMessage],
    text: str,
) -> AgentRun:
    messages: list[dict[str, Any]] = [{"role": "system", "content": _system_prompt(subject_name)}]
    for item in history:
        if item.role in {"user", "assistant"} and item.content:
            messages.append({"role": item.role, "content": item.content})
    messages.append({"role": "user", "content": text})

    thread_id = uuid4().hex
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": max(20, settings.chat_max_tool_rounds * 4 + 10),
    }
    graph = _build_agent_graph(db, settings, session)
    with _graph_lock:
        result = graph.invoke({"messages": messages}, config)
        state = graph.get_state(config).values
    return _agent_result(dict(state), result, thread_id, settings)


def resume_message(
    db: Session,
    session_id: int,
    payload: ChatResumeIn,
    settings: Settings | None = None,
) -> ChatSendOut:
    settings = settings or get_settings()
    session = _get_session_model(db, session_id)

    pending_message: ChatMessage | None = None
    for item in reversed(_active_messages(session)):
        meta = item.meta or {}
        pending = meta.get("pending")
        if (
            item.role == "assistant"
            and isinstance(pending, dict)
            and pending.get("status") == "pending"
        ):
            pending_message = item
            break
    if not pending_message:
        raise BusinessError(15006, "没有待确认的录入操作", 409)

    meta = dict(pending_message.meta or {})
    pending = dict(meta.get("pending") or {})
    thread_id = str(pending.get("threadId") or "")
    if not thread_id:
        raise BusinessError(15006, "这条确认已经失效，请重新发起录入", 409)

    decision: dict[str, Any] = {"approved": payload.approved}
    if payload.draft is not None:
        decision["draft"] = payload.draft.model_dump(exclude_unset=True)

    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 60,
    }
    graph = _build_agent_graph(db, settings, session)
    with _graph_lock:
        result = graph.invoke(Command(resume=decision), config)
        state = graph.get_state(config).values
    run = _agent_result(dict(state), result, thread_id, settings)

    now = now_utc()
    pending["status"] = "approved" if payload.approved else "canceled"
    meta["pending"] = pending
    pending_message.meta = meta
    pending_message.updated_at = now

    user_message = ChatMessage(
        session_id=session.id,
        role="user",
        content="确认录入这道题" if payload.approved else "取消录入",
        tools=[],
        meta={"kind": "confirm"},
    )
    assistant_meta: dict[str, Any] = {"cards": run.cards}
    if run.pending:
        assistant_meta["pending"] = run.pending
    assistant_message = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=run.text,
        tools=[item.model_dump() for item in run.traces],
        meta=assistant_meta,
    )
    db.add_all([user_message, assistant_message])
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
    cards: list[dict[str, Any]] = []
    pending: dict[str, Any] | None = None
    if provider == "mock" or not settings.deepseek_api_key:
        reply, traces = _mock_agent(db, session, payload.text)
    elif provider == "deepseek":
        run = _run_langgraph_agent(
            db, settings, session, subject_name, history, payload.text
        )
        reply = run.text
        traces = run.traces
        cards = run.cards
        pending = run.pending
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
    assistant_meta: dict[str, Any] = {"cards": cards}
    if pending:
        assistant_meta["pending"] = pending
    assistant_message = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=reply,
        tools=[item.model_dump() for item in traces],
        meta=assistant_meta,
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
