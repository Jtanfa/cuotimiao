from __future__ import annotations

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BusinessError
from app.models import Chapter, Subject
from app.schemas import ChapterOut, SubjectOut


def get_subject(db: Session, subject_id: int) -> Subject:
    subject = db.scalar(
        select(Subject).where(Subject.id == subject_id, Subject.is_deleted.is_(False))
    )
    if not subject:
        raise BusinessError(11002, "科目不存在", 404)
    return subject


def get_chapter(db: Session, chapter_id: int, subject_id: int | None = None) -> Chapter:
    stmt = select(Chapter).where(Chapter.id == chapter_id, Chapter.is_deleted.is_(False))
    if subject_id is not None:
        stmt = stmt.where(Chapter.subject_id == subject_id)
    chapter = db.scalar(stmt)
    if not chapter:
        raise BusinessError(11004, "章节不存在", 404)
    return chapter


def ensure_chapter_belongs(db: Session, subject_id: int, chapter_id: int) -> Chapter:
    get_subject(db, subject_id)
    chapter = get_chapter(db, chapter_id)
    if chapter.subject_id != subject_id:
        raise BusinessError(12002, "章节不属于该科目", 400)
    return chapter


def list_subjects(db: Session) -> list[SubjectOut]:
    subjects = db.scalars(
        select(Subject)
        .where(Subject.is_deleted.is_(False))
        .order_by(Subject.sort_order, Subject.id)
    ).all()
    chapters = db.scalars(
        select(Chapter)
        .where(Chapter.is_deleted.is_(False))
        .order_by(Chapter.sort_order, Chapter.id)
    ).all()

    grouped: dict[int, list[Chapter]] = defaultdict(list)
    for chapter in chapters:
        grouped[chapter.subject_id].append(chapter)

    return [
        SubjectOut(
            id=subject.id,
            name=subject.name,
            icon=subject.icon,
            chapters=[
                ChapterOut(id=chapter.id, subjectId=chapter.subject_id, name=chapter.name)
                for chapter in grouped.get(subject.id, [])
            ],
        )
        for subject in subjects
    ]


def list_chapters(db: Session, subject_id: int) -> list[ChapterOut]:
    subject = get_subject(db, subject_id)
    chapters = db.scalars(
        select(Chapter)
        .where(
            Chapter.subject_id == subject.id,
            Chapter.is_deleted.is_(False),
        )
        .order_by(Chapter.sort_order, Chapter.id)
    ).all()
    return [
        ChapterOut(id=chapter.id, subjectId=chapter.subject_id, name=chapter.name)
        for chapter in chapters
    ]


def create_subject(db: Session, name: str, icon: str) -> SubjectOut:
    name = name.strip()
    if not name:
        raise BusinessError(42200, "请输入科目名称", 422)
    if len(name) > 10:
        raise BusinessError(42200, "科目名称最多 10 个字", 422)
    exists = db.scalar(
        select(Subject.id).where(Subject.name == name, Subject.is_deleted.is_(False))
    )
    if exists:
        raise BusinessError(11001, "这个科目已经存在", 409)

    next_sort = (db.scalar(select(func.max(Subject.sort_order))) or 0) + 1
    subject = Subject(name=name, icon=icon or "📘", sort_order=next_sort)
    db.add(subject)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise BusinessError(11001, "这个科目已经存在", 409) from None
    db.refresh(subject)
    return SubjectOut(id=subject.id, name=subject.name, icon=subject.icon, chapters=[])


def create_chapter(db: Session, subject_id: int, name: str) -> ChapterOut:
    subject = get_subject(db, subject_id)
    name = name.strip()
    if not name:
        raise BusinessError(42200, "请输入章节名称", 422)
    if len(name) > 12:
        raise BusinessError(42200, "章节名称最多 12 个字", 422)
    exists = db.scalar(
        select(Chapter.id).where(
            Chapter.subject_id == subject.id,
            Chapter.name == name,
            Chapter.is_deleted.is_(False),
        )
    )
    if exists:
        raise BusinessError(11003, "这个章节已经存在", 409)

    next_sort = (
        db.scalar(
            select(func.max(Chapter.sort_order)).where(Chapter.subject_id == subject.id)
        )
        or 0
    ) + 1
    chapter = Chapter(subject_id=subject.id, name=name, sort_order=next_sort)
    db.add(chapter)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise BusinessError(11003, "这个章节已经存在", 409) from None
    db.refresh(chapter)
    return ChapterOut(id=chapter.id, subjectId=chapter.subject_id, name=chapter.name)
