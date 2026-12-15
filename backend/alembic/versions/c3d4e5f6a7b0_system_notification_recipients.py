"""System notification recipients: extra email addresses for system events

Revision ID: c3d4e5f6a7b0
Revises: b2c3d4e5f6a9
Create Date: 2026-12-15
"""

import sqlalchemy as sa
from alembic import op

revision = "c3d4e5f6a7b0"
down_revision = "b2c3d4e5f6a9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "system_notification_recipients",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("name", sa.String(120), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_status", sa.String(20), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("last_subject", sa.String(255), nullable=True),
        sa.UniqueConstraint("email", name="uq_system_notification_recipients_email"),
    )


def downgrade() -> None:
    op.drop_table("system_notification_recipients")
