"""Teacher contract numbers, timetable swap tags, and in-app notices.

Revision ID: a6b7c8d9e0f2
Revises: f5a6b7c8d9e1
Create Date: 2026-12-11
"""

import sqlalchemy as sa
from alembic import op

revision = "a6b7c8d9e0f2"
down_revision = "f5a6b7c8d9e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("teachers", sa.Column("contract_number", sa.String(length=50), nullable=True))
    op.add_column(
        "timetable",
        sa.Column("swapped", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.alter_column("timetable", "classroom_id", existing_type=sa.Integer(), nullable=True)
    op.create_table(
        "timetable_slot_swaps",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("academic_year", sa.String(length=20), nullable=False),
        sa.Column("requester_entry_id", sa.Integer(), sa.ForeignKey("timetable.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("counterpart_entry_id", sa.Integer(), sa.ForeignKey("timetable.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("requester_teacher_id", sa.Integer(), sa.ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("counterpart_teacher_id", sa.Integer(), sa.ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="PENDING", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("idx_timetable_slot_swaps_school", "timetable_slot_swaps", ["school_id", "status"])
    op.create_index(
        "idx_timetable_slot_swaps_counterpart",
        "timetable_slot_swaps",
        ["counterpart_teacher_id", "status"],
    )
    op.create_table(
        "in_app_notifications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("idx_in_app_notifications_user", "in_app_notifications", ["user_id", "school_id"])
    op.create_index("idx_in_app_notifications_created", "in_app_notifications", ["created_at"])


def downgrade() -> None:
    op.drop_index("idx_in_app_notifications_created", table_name="in_app_notifications")
    op.drop_index("idx_in_app_notifications_user", table_name="in_app_notifications")
    op.drop_table("in_app_notifications")
    op.drop_index("idx_timetable_slot_swaps_counterpart", table_name="timetable_slot_swaps")
    op.drop_index("idx_timetable_slot_swaps_school", table_name="timetable_slot_swaps")
    op.drop_table("timetable_slot_swaps")
    op.alter_column("timetable", "classroom_id", existing_type=sa.Integer(), nullable=False)
    op.drop_column("timetable", "swapped")
    op.drop_column("teachers", "contract_number")
