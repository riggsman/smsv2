"""Snapshot academic period dates on report cards

Revision ID: f0a1b2c3d4e5
Revises: e8f9a0b1c2d3
Create Date: 2026-11-15
"""

import sqlalchemy as sa
from alembic import op

revision = "f0a1b2c3d4e5"
down_revision = "e8f9a0b1c2d3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "report_cards",
        sa.Column(
            "period_type",
            sa.String(length=10),
            nullable=False,
            server_default="TERM",
        ),
    )
    op.add_column("report_cards", sa.Column("period_start_date", sa.Date(), nullable=True))
    op.add_column("report_cards", sa.Column("period_end_date", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("report_cards", "period_end_date")
    op.drop_column("report_cards", "period_start_date")
    op.drop_column("report_cards", "period_type")
