"""Subject coefficient used to weight averages on report cards.

Revision ID: e1f2a3b4c5d6
Revises: d9e0f1a2b3c4
Create Date: 2026-12-14
"""

import sqlalchemy as sa
from alembic import op

revision = "e1f2a3b4c5d6"
down_revision = "d9e0f1a2b3c4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "subjects",
        sa.Column("coefficient", sa.Numeric(5, 2), nullable=False, server_default="1"),
    )


def downgrade() -> None:
    op.drop_column("subjects", "coefficient")
