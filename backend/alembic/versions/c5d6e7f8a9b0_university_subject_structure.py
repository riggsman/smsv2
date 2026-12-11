"""University course catalogue and offerings

Revision ID: c5d6e7f8a9b0
Revises: b2c3d4e5f6a7
Create Date: 2026-11-18
"""

import sqlalchemy as sa

from alembic import op

revision = "c5d6e7f8a9b0"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("subjects", sa.Column("department", sa.String(length=80), nullable=True))
    op.add_column("subjects", sa.Column("level", sa.String(length=20), nullable=True))
    op.add_column("subjects", sa.Column("semester", sa.String(length=20), nullable=True))
    op.add_column("subjects", sa.Column("course_type", sa.String(length=20), nullable=True))

    op.create_table(
        "courses",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("credit_value", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("credit_hours", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("course_type", sa.String(length=30), nullable=False, server_default="CORE"),
        sa.Column("department", sa.String(length=80), nullable=True),
        sa.Column("level", sa.String(length=20), nullable=True),
        sa.Column("semester", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="ACTIVE"),
        sa.Column(
            "is_active_for_registration",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "legacy_subject_id",
            sa.Integer(),
            sa.ForeignKey("subjects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Index("idx_courses_school_id", "school_id"),
        sa.UniqueConstraint("school_id", "code", name="courses_school_code_unique"),
    )

    op.create_table(
        "course_offerings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("class_id", sa.Integer(), sa.ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("stream_id", sa.Integer(), sa.ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("academic_year", sa.String(length=20), nullable=False),
        sa.Column("semester", sa.String(length=20), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="DRAFT"),
        sa.Column("lifecycle_stage", sa.String(length=20), nullable=False, server_default="DRAFT"),
        sa.Column(
            "primary_teacher_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Index("idx_course_offerings_school_id", "school_id"),
        sa.Index("idx_course_offerings_course_id", "course_id"),
        sa.UniqueConstraint("school_id", "code", name="course_offerings_school_code_unique"),
        sa.UniqueConstraint(
            "school_id",
            "course_id",
            "academic_year",
            "semester",
            "class_id",
            "stream_id",
            name="course_offerings_school_course_period_group_unique",
        ),
    )


def downgrade() -> None:
    op.drop_table("course_offerings")
    op.drop_table("courses")
    op.drop_column("subjects", "course_type")
    op.drop_column("subjects", "semester")
    op.drop_column("subjects", "level")
    op.drop_column("subjects", "department")
