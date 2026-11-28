from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    TypeDecorator,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class UTCDateTime(TypeDecorator):
    """统一按 UTC 存时间；SQLite 存 naive，Postgres 存 timestamptz。"""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        value = value.astimezone(UTC)
        if dialect.name == "sqlite":
            return value.replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


IDType = BigInteger().with_variant(Integer, "sqlite")
JSONType = JSONB().with_variant(JSON, "sqlite")


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    is_deleted: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, default=False, server_default=false()
    )


class Subject(TimestampMixin, Base):
    __tablename__ = "subjects"
    __table_args__ = (
        Index(
            "uq_subjects_name_active",
            "name",
            unique=True,
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text(), nullable=False)
    icon: Mapped[str] = mapped_column(Text(), nullable=False, default="📘")
    sort_order: Mapped[int] = mapped_column(Integer(), nullable=False, default=0)

    chapters: Mapped[list[Chapter]] = relationship(
        back_populates="subject",
        cascade="save-update, merge",
    )
    mistakes: Mapped[list[Mistake]] = relationship(
        back_populates="subject",
        cascade="save-update, merge",
    )


class Chapter(TimestampMixin, Base):
    __tablename__ = "chapters"
    __table_args__ = (
        Index(
            "uq_chapters_subject_name_active",
            "subject_id",
            "name",
            unique=True,
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
        Index(
            "ix_chapters_subject_active",
            "subject_id",
            "sort_order",
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    subject_id: Mapped[int] = mapped_column(
        IDType, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text(), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer(), nullable=False, default=0)

    subject: Mapped[Subject] = relationship(back_populates="chapters")
    mistakes: Mapped[list[Mistake]] = relationship(
        back_populates="chapter",
        cascade="save-update, merge",
    )


class Mistake(TimestampMixin, Base):
    __tablename__ = "mistakes"
    __table_args__ = (
        Index(
            "ix_mistakes_subject_active",
            "subject_id",
            "understood",
            "created_at",
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
        Index(
            "ix_mistakes_subject_chapter_active",
            "subject_id",
            "chapter_id",
            "understood",
            "created_at",
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
        Index(
            "ix_mistakes_understood_at",
            "understood_at",
            postgresql_where=text("is_deleted = false AND understood = true"),
            sqlite_where=text("is_deleted = 0 AND understood = 1"),
        ),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    subject_id: Mapped[int] = mapped_column(
        IDType, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False
    )
    chapter_id: Mapped[int] = mapped_column(
        IDType, ForeignKey("chapters.id", ondelete="RESTRICT"), nullable=False
    )
    topic: Mapped[str] = mapped_column(Text(), nullable=False)
    stem: Mapped[str] = mapped_column(Text(), nullable=False)
    type: Mapped[str] = mapped_column(String(16), nullable=False, default="short")
    options: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    sub_questions: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    my_answer: Mapped[str] = mapped_column(Text(), nullable=False)
    correct_answer: Mapped[str] = mapped_column(Text(), nullable=False)
    analysis: Mapped[str] = mapped_column(Text(), nullable=False, default="")
    understood: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, default=False, server_default=false()
    )
    understood_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    summary_updated_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    meta: Mapped[dict] = mapped_column("metadata", JSONType, nullable=False, default=dict)

    subject: Mapped[Subject] = relationship(back_populates="mistakes")
    chapter: Mapped[Chapter] = relationship(back_populates="mistakes")
    summaries: Mapped[list[MistakeSummary]] = relationship(
        back_populates="mistake",
        cascade="save-update, merge",
    )
    review_logs: Mapped[list[ReviewLog]] = relationship(
        back_populates="mistake",
        cascade="save-update, merge",
    )


class MistakeSummary(TimestampMixin, Base):
    __tablename__ = "mistake_summaries"
    __table_args__ = (
        Index(
            "ix_summaries_mistake_active",
            "mistake_id",
            "sort_order",
            "created_at",
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    mistake_id: Mapped[int] = mapped_column(
        IDType, ForeignKey("mistakes.id", ondelete="CASCADE"), nullable=False
    )
    text: Mapped[str] = mapped_column(Text(), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer(), nullable=False, default=0)

    mistake: Mapped[Mistake] = relationship(back_populates="summaries")


class ReviewLog(TimestampMixin, Base):
    __tablename__ = "review_logs"
    __table_args__ = (
        Index(
            "ix_review_logs_reviewed_at",
            "reviewed_at",
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
        Index(
            "ix_review_logs_mistake",
            "mistake_id",
            "reviewed_at",
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    mistake_id: Mapped[int] = mapped_column(
        IDType, ForeignKey("mistakes.id", ondelete="CASCADE"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="analysis")
    duration_ms: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=func.now(), server_default=func.now()
    )

    mistake: Mapped[Mistake] = relationship(back_populates="review_logs")


class RecognitionSample(TimestampMixin, Base):
    __tablename__ = "recognition_samples"
    __table_args__ = (
        Index(
            "uq_recognition_sample_chapter_active",
            "subject_id",
            "chapter_id",
            unique=True,
            postgresql_where=text("is_deleted = false AND chapter_id IS NOT NULL"),
            sqlite_where=text("is_deleted = 0 AND chapter_id IS NOT NULL"),
        ),
        Index(
            "uq_recognition_sample_subject_active",
            "subject_id",
            unique=True,
            postgresql_where=text("is_deleted = false AND chapter_id IS NULL"),
            sqlite_where=text("is_deleted = 0 AND chapter_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    subject_id: Mapped[int | None] = mapped_column(
        IDType, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=True
    )
    chapter_id: Mapped[int | None] = mapped_column(
        IDType, ForeignKey("chapters.id", ondelete="RESTRICT"), nullable=True
    )
    topic: Mapped[str] = mapped_column(Text(), nullable=False)
    stem: Mapped[str] = mapped_column(Text(), nullable=False)
    type: Mapped[str] = mapped_column(String(16), nullable=False, default="short")
    options: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    sub_questions: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    my_answer: Mapped[str] = mapped_column(Text(), nullable=False)
    correct_answer: Mapped[str] = mapped_column(Text(), nullable=False)
    analysis: Mapped[str] = mapped_column(Text(), nullable=False, default="")

    subject: Mapped[Subject | None] = relationship()
    chapter: Mapped[Chapter | None] = relationship()


class RecognitionJob(TimestampMixin, Base):
    __tablename__ = "recognition_jobs"
    __table_args__ = (
        Index(
            "uq_recognition_processing",
            "status",
            unique=True,
            postgresql_where=text("status = 'processing' AND is_deleted = false"),
            sqlite_where=text("status = 'processing' AND is_deleted = 0"),
        ),
        Index(
            "ix_recognition_jobs_subject",
            "subject_id",
            "chapter_id",
            "created_at",
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    subject_id: Mapped[int] = mapped_column(
        IDType, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False
    )
    chapter_id: Mapped[int] = mapped_column(
        IDType, ForeignKey("chapters.id", ondelete="RESTRICT"), nullable=False
    )
    image_path: Mapped[str | None] = mapped_column(Text(), nullable=True)
    image_sha256: Mapped[str | None] = mapped_column(Text(), nullable=True)
    image_mime: Mapped[str | None] = mapped_column(Text(), nullable=True)
    image_size: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    image_deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="mock")
    model: Mapped[str | None] = mapped_column(Text(), nullable=True)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="processing")
    result: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    raw_result: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    error: Mapped[str | None] = mapped_column(Text(), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=func.now(), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)

    subject: Mapped[Subject] = relationship()
    chapter: Mapped[Chapter] = relationship()


class ChatSession(TimestampMixin, Base):
    __tablename__ = "chat_sessions"
    __table_args__ = (
        Index(
            "ix_chat_sessions_updated",
            "updated_at",
            "id",
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(Text(), nullable=False, default="新的对话")
    subject_id: Mapped[int | None] = mapped_column(
        IDType, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )

    subject: Mapped[Subject | None] = relationship()
    messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="session",
        cascade="save-update, merge",
    )


class ChatMessage(TimestampMixin, Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        Index(
            "ix_chat_messages_session",
            "session_id",
            "created_at",
            "id",
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    id: Mapped[int] = mapped_column(IDType, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        IDType, ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text(), nullable=False, default="")
    # 助手回复里调用过哪些工具，仅用于界面展示和审计
    tools: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    meta: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)

    session: Mapped[ChatSession] = relationship(back_populates="messages")
