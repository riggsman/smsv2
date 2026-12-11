"""Subject credits, GPA points on remark rules, and assessment publish state

Revision ID: a9b0c1d2e3f4
Revises: f7a8b9c0d1e2
Create Date: 2026-11-15
"""

import sqlalchemy as sa
from alembic import op

revision = "a9b0c1d2e3f4"
down_revision = "f7a8b9c0d1e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "subjects",
        sa.Column("credits", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column("remark_rules", sa.Column("grade_point", sa.Float(), nullable=True))
    # Existing marks were entered before publishing existed. They stay unpublished,
    # so students see nothing until staff publish them.
    op.add_column(
        "assessments",
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("assessments", "published_at")
    op.drop_column("remark_rules", "grade_point")
    op.drop_column("subjects", "credits")
