"""init schema

Revision ID: 0001_init
Revises:
Create Date: 2026-11-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_init"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def audit_columns() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    ]


def id_column() -> sa.Column:
    return sa.Column(
        "id",
        sa.BigInteger(),
        sa.Identity(always=True),
        primary_key=True,
        nullable=False,
    )


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "subjects",
        id_column(),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("icon", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        *audit_columns(),
    )
    op.create_index(
        "uq_subjects_name_active",
        "subjects",
        ["name"],
        unique=True,
        postgresql_where=sa.text("is_deleted = false"),
    )

    op.create_table(
        "chapters",
        id_column(),
        sa.Column("subject_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        *audit_columns(),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
    )
    op.create_index(
        "uq_chapters_subject_name_active",
        "chapters",
        ["subject_id", "name"],
        unique=True,
        postgresql_where=sa.text("is_deleted = false"),
    )
    op.create_index(
        "ix_chapters_subject_active",
        "chapters",
        ["subject_id", "sort_order"],
        postgresql_where=sa.text("is_deleted = false"),
    )

    op.create_table(
        "mistakes",
        id_column(),
        sa.Column("subject_id", sa.BigInteger(), nullable=False),
        sa.Column("chapter_id", sa.BigInteger(), nullable=False),
        sa.Column("topic", sa.Text(), nullable=False),
        sa.Column("stem", sa.Text(), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False, server_default=sa.text("'short'")),
        sa.Column(
            "options",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("my_answer", sa.Text(), nullable=False),
        sa.Column("correct_answer", sa.Text(), nullable=False),
        sa.Column("understood", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("understood_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("summary_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        *audit_columns(),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("type IN ('short', 'choice')", name="ck_mistakes_type"),
    )
    op.create_index(
        "ix_mistakes_subject_active",
        "mistakes",
        ["subject_id", "understood", "created_at"],
        postgresql_where=sa.text("is_deleted = false"),
    )
    op.create_index(
        "ix_mistakes_subject_chapter_active",
        "mistakes",
        ["subject_id", "chapter_id", "understood", "created_at"],
        postgresql_where=sa.text("is_deleted = false"),
    )
    op.create_index(
        "ix_mistakes_understood_at",
        "mistakes",
        ["understood_at"],
        postgresql_where=sa.text("is_deleted = false AND understood = true"),
    )

    op.create_table(
        "mistake_summaries",
        id_column(),
        sa.Column("mistake_id", sa.BigInteger(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        *audit_columns(),
        sa.ForeignKeyConstraint(["mistake_id"], ["mistakes.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_summaries_mistake_active",
        "mistake_summaries",
        ["mistake_id", "sort_order", "created_at"],
        postgresql_where=sa.text("is_deleted = false"),
    )

    op.create_table(
        "review_logs",
        id_column(),
        sa.Column("mistake_id", sa.BigInteger(), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False, server_default=sa.text("'analysis'")),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        *audit_columns(),
        sa.ForeignKeyConstraint(["mistake_id"], ["mistakes.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_review_logs_reviewed_at",
        "review_logs",
        ["reviewed_at"],
        postgresql_where=sa.text("is_deleted = false"),
    )
    op.create_index(
        "ix_review_logs_mistake",
        "review_logs",
        ["mistake_id", "reviewed_at"],
        postgresql_where=sa.text("is_deleted = false"),
    )

    op.create_table(
        "recognition_samples",
        id_column(),
        sa.Column("subject_id", sa.BigInteger(), nullable=True),
        sa.Column("chapter_id", sa.BigInteger(), nullable=True),
        sa.Column("topic", sa.Text(), nullable=False),
        sa.Column("stem", sa.Text(), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False, server_default=sa.text("'short'")),
        sa.Column(
            "options",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("my_answer", sa.Text(), nullable=False),
        sa.Column("correct_answer", sa.Text(), nullable=False),
        *audit_columns(),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="RESTRICT"),
    )
    op.create_index(
        "uq_recognition_sample_chapter_active",
        "recognition_samples",
        ["subject_id", "chapter_id"],
        unique=True,
        postgresql_where=sa.text("is_deleted = false AND chapter_id IS NOT NULL"),
    )
    op.create_index(
        "uq_recognition_sample_subject_active",
        "recognition_samples",
        ["subject_id"],
        unique=True,
        postgresql_where=sa.text("is_deleted = false AND chapter_id IS NULL"),
    )

    op.create_table(
        "recognition_jobs",
        id_column(),
        sa.Column("subject_id", sa.BigInteger(), nullable=False),
        sa.Column("chapter_id", sa.BigInteger(), nullable=False),
        sa.Column("image_path", sa.Text(), nullable=True),
        sa.Column("image_sha256", sa.Text(), nullable=True),
        sa.Column("image_mime", sa.Text(), nullable=True),
        sa.Column("image_size", sa.Integer(), nullable=True),
        sa.Column("image_deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("provider", sa.String(length=32), nullable=False, server_default=sa.text("'mock'")),
        sa.Column("model", sa.Text(), nullable=True),
        sa.Column("prompt_version", sa.String(length=32), nullable=False, server_default=sa.text("'v1'")),
        sa.Column(
            "status",
            sa.String(length=16),
            nullable=False,
            server_default=sa.text("'processing'"),
        ),
        sa.Column("result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("raw_result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        *audit_columns(),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(
            "status IN ('processing', 'succeeded', 'failed', 'timed_out')",
            name="ck_recognition_jobs_status",
        ),
    )
    op.create_index(
        "uq_recognition_processing",
        "recognition_jobs",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'processing' AND is_deleted = false"),
    )
    op.create_index(
        "ix_recognition_jobs_subject",
        "recognition_jobs",
        ["subject_id", "chapter_id", "created_at"],
        postgresql_where=sa.text("is_deleted = false"),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION set_updated_at()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table in (
        "subjects",
        "chapters",
        "mistakes",
        "mistake_summaries",
        "review_logs",
        "recognition_samples",
        "recognition_jobs",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_updated_at ON {table}")
        op.execute(
            f"CREATE TRIGGER trg_{table}_updated_at "
            f"BEFORE UPDATE ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
        )


def downgrade() -> None:
    op.drop_table("recognition_jobs")
    op.drop_table("recognition_samples")
    op.drop_table("review_logs")
    op.drop_table("mistake_summaries")
    op.drop_table("mistakes")
    op.drop_table("chapters")
    op.drop_table("subjects")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")
