"""Add payments.purpose column

Revision ID: a2b3c4d5e6f7
Revises: f0a1b2c3d4e5
Create Date: 2026-11-15
"""

import sqlalchemy as sa
from alembic import op

revision = "a2b3c4d5e6f7"
down_revision = "f0a1b2c3d4e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "payments",
        sa.Column(
            "purpose",
            sa.String(length=50),
            nullable=False,
            server_default="TUITION",
        ),
    )
    op.create_index("idx_payments_purpose", "payments", ["purpose"])


def downgrade() -> None:
    op.drop_index("idx_payments_purpose", table_name="payments")
    op.drop_column("payments", "purpose")
