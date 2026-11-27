"""composite questions and analysis

Revision ID: 0002_composite_analysis
Revises: 0001_init
Create Date: 2026-11-28

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_composite_analysis"
down_revision: Union[str, None] = "0001_init"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for table in ("mistakes", "recognition_samples"):
        op.add_column(
            table,
            sa.Column(
                "sub_questions",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=sa.text("'[]'::jsonb"),
            ),
        )
        op.add_column(
            table,
            sa.Column(
                "analysis",
                sa.Text(),
                nullable=False,
                server_default=sa.text("''"),
            ),
        )

    op.drop_constraint("ck_mistakes_type", "mistakes", type_="check")
    op.create_check_constraint(
        "ck_mistakes_type",
        "mistakes",
        "type IN ('short', 'choice', 'composite')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_mistakes_type", "mistakes", type_="check")
    op.execute("UPDATE mistakes SET type = 'short' WHERE type = 'composite'")
    op.create_check_constraint(
        "ck_mistakes_type",
        "mistakes",
        "type IN ('short', 'choice')",
    )

    for table in ("mistakes", "recognition_samples"):
        op.drop_column(table, "analysis")
        op.drop_column(table, "sub_questions")
