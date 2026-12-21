"""Offering lecturers and prerequisites; results approval chain (stages, batches, actions)

Revision ID: d0e1f2a3b4c7
Revises: c9d0e1f2a3b6
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

revision = "d0e1f2a3b4c7"
down_revision = "c9d0e1f2a3b6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "offering_teachers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("offering_id", sa.Integer(), sa.ForeignKey("course_offerings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_reason", sa.String(300), nullable=True),
    )
    op.create_index("idx_offering_teachers_offering", "offering_teachers", ["offering_id"])
    op.create_index("offering_teachers_one_primary", "offering_teachers", ["offering_id"], unique=True,
                    postgresql_where=sa.text("role = 'PRIMARY' AND status = 'ACTIVE'"))
    op.create_table(
        "course_prerequisites",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requires_course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("course_id", "requires_course_id", name="course_prerequisites_pair_unique"),
    )
    op.create_table(
        "approval_stages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("role_code", sa.String(50), nullable=False),
        sa.UniqueConstraint("school_id", "position", name="approval_stages_position_unique"),
    )
    op.create_table(
        "result_batches",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("academic_year", sa.String(20), nullable=False),
        sa.Column("term", sa.Integer(), nullable=False),
        sa.Column("class_id", sa.Integer(), sa.ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("stream_id", sa.Integer(), sa.ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("offering_id", sa.Integer(), sa.ForeignKey("course_offerings.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
        sa.Column("current_stage", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("submitted_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("school_id", "academic_year", "term", "class_id", "stream_id", "subject_id", name="result_batches_group_unique"),
    )
    op.create_table(
        "result_batch_actions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("result_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stage", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("comment", sa.String(1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_result_batch_actions_batch", "result_batch_actions", ["batch_id"])


def downgrade() -> None:
    op.drop_table("result_batch_actions")
    op.drop_table("result_batches")
    op.drop_table("approval_stages")
    op.drop_table("course_prerequisites")
    op.drop_index("offering_teachers_one_primary", table_name="offering_teachers")
    op.drop_table("offering_teachers")
