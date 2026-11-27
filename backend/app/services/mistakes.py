from __future__ import annotations

from datetime import date

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.errors import BusinessError
from app.core.time import (
    format_local,
    local_day_end_utc,
    local_day_start_utc,
    now_utc,
)
from app.models import Chapter, Mistake, MistakeSummary, ReviewLog, Subject
from app.question import option_keys
from app.schemas import (
    MistakeCreate,
    MistakeOut,
    MistakeUpdate,
    ReviewCreate,
    ReviewOut,
    SummaryOut,
    SummaryUpdate,
)
from app.services import subjects as subject_service


def _active_conditions() -> list:
    return [
        Mistake.is_deleted.is_(False),
        Subject.is_deleted.is_(False),
        Chapter.is_deleted.is_(False),
    ]


def _validate_scope(db: Session, subject_id: int, chapter_id: int | None) -> None:
    subject_service.get_subject(db, subject_id)
    if chapter_id:
        subject_service.ensure_chapter_belongs(db, subject_id, chapter_id)


def list_mistakes(
    db: Session,
    *,
    subject_id: int | None,
    chapter_id: int | None,
    status: str,
    created_from: date | None,
    created_to: date | None,
    understood_from: date | None,
    understood_to: date | None,
    sort: str,
    limit: int,
    offset: int,
) -> tuple[list[MistakeOut], int]:
    conditions = _active_conditions()
    if subject_id:
        _validate_scope(db, subject_id, chapter_id)
        conditions.append(Mistake.subject_id == subject_id)
    elif chapter_id:
        raise BusinessError(12002, "按章节筛选时必须同时提供科目", 400)

    if chapter_id:
        conditions.append(Mistake.chapter_id == chapter_id)
    if status == "active":
        conditions.append(Mistake.understood.is_(False))
    elif status == "mastered":
        conditions.append(Mistake.understood.is_(True))

    if created_from:
        conditions.append(Mistake.created_at >= local_day_start_utc(created_from))
    if created_to:
        conditions.append(Mistake.created_at < local_day_end_utc(created_to))
    if understood_from:
        conditions.append(Mistake.understood_at >= local_day_start_utc(understood_from))
    if understood_to:
        conditions.append(Mistake.understood_at < local_day_end_utc(understood_to))

    base = (
        select(Mistake)
        .join(Subject, Mistake.subject_id == Subject.id)
        .join(Chapter, Mistake.chapter_id == Chapter.id)
        .where(*conditions)
    )
    count_stmt = (
        select(func.count(Mistake.id))
        .join(Subject, Mistake.subject_id == Subject.id)
        .join(Chapter, Mistake.chapter_id == Chapter.id)
        .where(*conditions)
    )

    if sort == "understoodAt_desc":
        base = base.order_by(
            case((Mistake.understood_at.is_(None), 1), else_=0),
            Mistake.understood_at.desc(),
            Mistake.id.desc(),
        )
    else:
        base = base.order_by(Mistake.created_at.desc(), Mistake.id.desc())

    base = (
        base.options(
            joinedload(Mistake.subject),
            joinedload(Mistake.chapter),
            selectinload(Mistake.summaries),
        )
        .execution_options(populate_existing=True)
        .limit(limit)
        .offset(offset)
    )

    items = db.scalars(base).unique().all()
    total = db.scalar(count_stmt) or 0
    return [mistake_to_out(item) for item in items], total


def get_mistake(db: Session, mistake_id: int) -> MistakeOut:
    mistake = db.scalar(
        select(Mistake)
        .join(Subject, Mistake.subject_id == Subject.id)
        .join(Chapter, Mistake.chapter_id == Chapter.id)
        .where(*_active_conditions(), Mistake.id == mistake_id)
        .options(
            joinedload(Mistake.subject),
            joinedload(Mistake.chapter),
            selectinload(Mistake.summaries),
        )
        .execution_options(populate_existing=True)
    )
    if not mistake:
        raise BusinessError(12001, "错题不存在", 404)
    return mistake_to_out(mistake)


def get_mistake_model(db: Session, mistake_id: int) -> Mistake:
    mistake = db.scalar(
        select(Mistake)
        .where(Mistake.id == mistake_id, Mistake.is_deleted.is_(False))
        .options(selectinload(Mistake.summaries))
    )
    if not mistake:
        raise BusinessError(12001, "错题不存在", 404)
    return mistake


def _normalize_choice_answer(answer: str, options: list[str]) -> str:
    keys = option_keys(answer, options)
    if not keys:
        raise BusinessError(12005, "选择题答案请使用选项字母", 400)
    return "".join(keys)


def _normalize_options(options: list[str]) -> list[str]:
    cleaned = [item.strip() for item in options if item and item.strip()]
    if len(cleaned) < 2:
        raise BusinessError(12004, "选择题至少需要 2 个选项", 400)
    return cleaned


def _clean_sub_questions(items) -> list[dict]:
    """综合题的每个子问题都必须有题干、我的答案、正确答案和题目解析。"""
    cleaned: list[dict] = []
    for index, item in enumerate(items or [], start=1):
        if hasattr(item, "model_dump"):
            item = item.model_dump()
        stem = str(item.get("stem") or "").strip()
        my_answer = str(item.get("myAnswer") or "").strip()
        correct_answer = str(item.get("correctAnswer") or "").strip()
        analysis = str(item.get("analysis") or "").strip()
        if not (stem or my_answer or correct_answer or analysis):
            continue
        if not stem:
            raise BusinessError(12005, f"题目 {index} 不能没有子问题题干", 400)
        if not my_answer:
            raise BusinessError(12005, f"题目 {index} 不能没有我的答案", 400)
        if not correct_answer:
            raise BusinessError(12005, f"题目 {index} 不能没有正确答案", 400)
        if not analysis:
            raise BusinessError(12005, f"题目 {index} 不能没有题目解析", 400)
        cleaned.append(
            {
                "stem": stem,
                "myAnswer": my_answer,
                "correctAnswer": correct_answer,
                "analysis": analysis,
            }
        )
    if not cleaned:
        raise BusinessError(12005, "综合题至少需要 1 个子问题", 400)
    return cleaned


def create_mistake(db: Session, payload: MistakeCreate) -> MistakeOut:
    chapter = subject_service.ensure_chapter_belongs(db, payload.subjectId, payload.chapterId)
    options = payload.options
    sub_questions: list[dict] = []
    if payload.type == "composite":
        options = []
        sub_questions = _clean_sub_questions(payload.subQuestions)
        my_answer = ""
        correct_answer = ""
    elif payload.type == "choice":
        options = _normalize_options(options)
        my_answer = _normalize_choice_answer(payload.myAnswer, options)
        correct_answer = _normalize_choice_answer(payload.correctAnswer, options)
    else:
        options = []
        my_answer = payload.myAnswer
        correct_answer = payload.correctAnswer

    mistake = Mistake(
        subject_id=payload.subjectId,
        chapter_id=payload.chapterId,
        topic=payload.topic or chapter.name,
        stem=payload.stem,
        type=payload.type,
        options=options,
        sub_questions=sub_questions,
        my_answer=my_answer,
        correct_answer=correct_answer,
        analysis=payload.analysis,
        understood=False,
        meta={},
    )
    db.add(mistake)
    db.commit()
    db.refresh(mistake)
    return get_mistake(db, mistake.id)


def update_mistake(db: Session, mistake_id: int, payload: MistakeUpdate) -> MistakeOut:
    mistake = get_mistake_model(db, mistake_id)
    data = payload.model_dump(exclude_unset=True)

    subject_id = data.get("subjectId", mistake.subject_id)
    chapter_id = data.get("chapterId", mistake.chapter_id)
    if "subjectId" in data or "chapterId" in data:
        subject_service.ensure_chapter_belongs(db, subject_id, chapter_id)
        mistake.subject_id = subject_id
        mistake.chapter_id = chapter_id

    new_type = data.get("type", mistake.type)
    if new_type == "choice":
        new_options = _normalize_options(list(data.get("options", mistake.options) or []))
    else:
        new_options = []

    if new_type == "composite":
        new_sub_questions = _clean_sub_questions(data.get("subQuestions", mistake.sub_questions))
        my_answer = ""
        correct_answer = ""
    else:
        new_sub_questions = []
        my_answer = data.get("myAnswer")
        my_answer = mistake.my_answer if my_answer is None else my_answer
        correct_answer = data.get("correctAnswer")
        correct_answer = mistake.correct_answer if correct_answer is None else correct_answer
        if new_type == "choice":
            my_answer = _normalize_choice_answer(my_answer, new_options)
            correct_answer = _normalize_choice_answer(correct_answer, new_options)

    mistake.type = new_type
    mistake.options = new_options
    mistake.sub_questions = new_sub_questions
    mistake.my_answer = my_answer
    mistake.correct_answer = correct_answer
    if "topic" in data:
        topic = (data["topic"] or "").strip()
        mistake.topic = topic or subject_service.get_chapter(db, chapter_id).name
    if "stem" in data:
        stem = (data["stem"] or "").strip()
        if not stem:
            raise BusinessError(42200, "题干不能为空", 422)
        mistake.stem = stem
    if new_type == "composite":
        mistake.analysis = ""
    elif "analysis" in data:
        mistake.analysis = (data["analysis"] or "").strip()

    if new_type == "composite":
        if not mistake.sub_questions:
            raise BusinessError(12005, "综合题至少需要 1 个子问题", 400)
    else:
        if not mistake.my_answer:
            raise BusinessError(12005, "我的答案不能为空", 400)
        if not mistake.correct_answer:
            raise BusinessError(12005, "正确答案不能为空", 400)

    db.commit()
    db.refresh(mistake)
    return get_mistake(db, mistake.id)


def replace_summaries(db: Session, mistake_id: int, payload: SummaryUpdate) -> MistakeOut:
    mistake = get_mistake_model(db, mistake_id)
    existing = {item.id: item for item in mistake.summaries if not item.is_deleted}
    seen: set[int] = set()

    for index, item in enumerate(payload.items):
        text = (item.text or "").strip()
        if item.id is not None:
            current = existing.get(item.id)
            if not current:
                raise BusinessError(12006, "摘要不存在", 404)
            seen.add(item.id)
            if text:
                current.text = text
                current.sort_order = index
            else:
                current.is_deleted = True
                current.deleted_at = now_utc()
        elif text:
            mistake.summaries.append(
                MistakeSummary(
                    text=text,
                    sort_order=index,
                    created_at=now_utc(),
                )
            )

    for summary_id, item in existing.items():
        if summary_id not in seen and not item.is_deleted:
            item.is_deleted = True
            item.deleted_at = now_utc()

    mistake.summary_updated_at = now_utc()
    db.commit()
    return get_mistake(db, mistake.id)


def mark_understood(db: Session, mistake_id: int) -> MistakeOut:
    mistake = get_mistake_model(db, mistake_id)
    if not mistake.understood:
        mistake.understood = True
        mistake.understood_at = now_utc()
        db.commit()
        db.refresh(mistake)
    return get_mistake(db, mistake.id)


def add_review(db: Session, mistake_id: int, payload: ReviewCreate) -> ReviewOut:
    mistake = get_mistake_model(db, mistake_id)
    reviewed_at = now_utc()
    log = ReviewLog(
        mistake_id=mistake.id,
        source=payload.source,
        duration_ms=payload.durationMs,
        reviewed_at=reviewed_at,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return ReviewOut(id=log.id, reviewedAt=format_local(log.reviewed_at) or "")


def soft_delete_mistake(db: Session, mistake_id: int) -> int:
    mistake = get_mistake_model(db, mistake_id)
    mistake.is_deleted = True
    mistake.deleted_at = now_utc()
    mistake.updated_at = now_utc()
    db.commit()
    return mistake.id


def summary_to_out(summary: MistakeSummary) -> SummaryOut:
    return SummaryOut(
        id=summary.id,
        text=summary.text,
        createdAt=format_local(summary.created_at) or "",
        updatedAt=format_local(summary.updated_at) or "",
    )


def mistake_to_out(mistake: Mistake) -> MistakeOut:
    summaries = sorted(
        [item for item in mistake.summaries if not item.is_deleted],
        key=lambda item: (item.sort_order, item.created_at),
    )
    # 兼容旧数据：早期综合题只有顶层解析，读取时补到每个子问题上
    legacy_analysis = mistake.analysis if mistake.type == "composite" else ""
    return MistakeOut(
        id=mistake.id,
        subjectId=mistake.subject_id,
        subject=mistake.subject.name,
        chapterId=mistake.chapter_id,
        chapter=mistake.chapter.name,
        topic=mistake.topic,
        stem=mistake.stem,
        type=mistake.type,
        options=list(mistake.options or []),
        subQuestions=[
            {
                "stem": str(item.get("stem") or ""),
                "myAnswer": str(item.get("myAnswer") or ""),
                "correctAnswer": str(item.get("correctAnswer") or ""),
                "analysis": str(item.get("analysis") or legacy_analysis),
            }
            for item in (mistake.sub_questions or [])
        ],
        myAnswer=mistake.my_answer,
        correctAnswer=mistake.correct_answer,
        analysis="" if mistake.type == "composite" else mistake.analysis,
        summary=[summary_to_out(item) for item in summaries],
        understood=mistake.understood,
        understoodAt=format_local(mistake.understood_at),
        createdAt=format_local(mistake.created_at) or "",
        updatedAt=format_local(mistake.updated_at) or "",
        summaryUpdatedAt=format_local(mistake.summary_updated_at),
    )
