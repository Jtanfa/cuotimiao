from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.time import (
    local_day_end_utc,
    local_day_start_utc,
    local_today,
    local_week_bounds_utc,
    to_local,
)
from app.models import Chapter, Mistake, MistakeSummary, ReviewLog, Subject
from app.schemas import StatsOut
from app.services import subjects as subject_service


def _conditions(subject_id: int, chapter_id: int | None) -> list:
    conditions = [
        Mistake.is_deleted.is_(False),
        Subject.is_deleted.is_(False),
        Chapter.is_deleted.is_(False),
        Mistake.subject_id == subject_id,
    ]
    if chapter_id:
        conditions.append(Mistake.chapter_id == chapter_id)
    return conditions


def get_stats(db: Session, subject_id: int, chapter_id: int | None) -> StatsOut:
    subject = subject_service.get_subject(db, subject_id)
    chapter = None
    if chapter_id:
        chapter = subject_service.ensure_chapter_belongs(db, subject_id, chapter_id)

    conditions = _conditions(subject_id, chapter_id)

    def count(*extra) -> int:
        stmt = (
            select(func.count(Mistake.id))
            .join(Subject, Mistake.subject_id == Subject.id)
            .join(Chapter, Mistake.chapter_id == Chapter.id)
            .where(*conditions, *extra)
        )
        return db.scalar(stmt) or 0

    total = count()
    active = count(Mistake.understood.is_(False))
    mastered = count(Mistake.understood.is_(True))

    today = local_today()
    today_new = count(
        Mistake.created_at >= local_day_start_utc(today),
        Mistake.created_at < local_day_end_utc(today),
    )

    pending = count(
        Mistake.understood.is_(False),
        ~Mistake.summaries.any(MistakeSummary.is_deleted.is_(False)),
    )
    progressing = count(
        Mistake.understood.is_(False),
        Mistake.summaries.any(MistakeSummary.is_deleted.is_(False)),
    )

    week_start, week_end = local_week_bounds_utc(today)
    reviewed_at_list = db.scalars(
        select(ReviewLog.reviewed_at)
        .join(Mistake, ReviewLog.mistake_id == Mistake.id)
        .join(Subject, Mistake.subject_id == Subject.id)
        .join(Chapter, Mistake.chapter_id == Chapter.id)
        .where(
            *conditions,
            ReviewLog.is_deleted.is_(False),
            ReviewLog.reviewed_at >= week_start,
            ReviewLog.reviewed_at < week_end,
        )
    ).all()

    weekly = [0, 0, 0, 0, 0, 0, 0]
    for reviewed_at in reviewed_at_list:
        local = to_local(reviewed_at)
        if local:
            weekly[local.weekday()] += 1

    scope = chapter.name if chapter else subject.name
    if total == 0:
        note = f"「{scope}」还没有错题，录入第一道题后这里就会有统计啦。"
    else:
        note = (
            f"「{scope}」共 {total} 道：待巩固 {pending}、在进步 {progressing}、"
            f"已掌握 {mastered}。"
        )
        if pending > 0:
            note += "建议先补摘要，再来复习。"
        elif progressing > 0:
            note += "优先复习还在进步的题。"
        else:
            note += "这些题都掌握了，保持复习节奏就好。"

    return StatsOut(
        todayNew=today_new,
        total=total,
        active=active,
        mastered=mastered,
        pending=pending,
        progressing=progressing,
        weekReviewed=sum(weekly),
        weekly=weekly,
        note=note,
    )
