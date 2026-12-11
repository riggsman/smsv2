"""Track downloads without storing the generated file.

Revision ID: d9e0f1a2b3c4
Revises: c8d9e0f1a2b3
Create Date: 2026-12-11
"""

import sqlalchemy as sa
from alembic import op

revision = "d9e0f1a2b3c4"
down_revision = "c8d9e0f1a2b3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "download_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("resource", sa.String(length=40), nullable=False),
        sa.Column("resource_key", sa.String(length=64), nullable=False),
        sa.Column("file_format", sa.String(length=10), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("academic_year", sa.String(length=20), nullable=True),
        sa.Column("term", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.Column("block_code", sa.String(length=40), nullable=True),
        sa.Column("subscription_state", sa.String(length=30), nullable=True),
        sa.Column("subscription_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_download_events_school_created", "download_events", ["school_id", "created_at"])
    op.create_index(
        "idx_download_events_school_outcome",
        "download_events",
        ["school_id", "resource", "outcome"],
    )


def downgrade() -> None:
    op.drop_index("idx_download_events_school_outcome", table_name="download_events")
    op.drop_index("idx_download_events_school_created", table_name="download_events")
    op.drop_table("download_events")
