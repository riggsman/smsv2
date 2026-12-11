"""Record academic year on audit log entries

Revision ID: f7a8b9c0d1e2
Revises: e6f7a8b9c0d1
Create Date: 2026-11-15
"""

import sqlalchemy as sa
from alembic import op

revision = "f7a8b9c0d1e2"
down_revision = "e6f7a8b9c0d1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("audit_logs", sa.Column("academic_year", sa.String(length=20), nullable=True))
    op.create_index("idx_audit_logs_academic_year", "audit_logs", ["academic_year"])


def downgrade() -> None:
    op.drop_index("idx_audit_logs_academic_year", table_name="audit_logs")
    op.drop_column("audit_logs", "academic_year")
