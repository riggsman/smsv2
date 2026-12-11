"""Second-cycle subject registrations for student timetables.

Revision ID: b7c8d9e0f1a2
Revises: a6b7c8d9e0f2
Create Date: 2026-12-11
"""

import sqlalchemy as sa
from alembic import op

revision = "b7c8d9e0f1a2"
down_revision = "a6b7c8d9e0f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "student_subject_registrations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("academic_year", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint(
            "school_id",
            "student_id",
            "subject_id",
            "academic_year",
            name="student_subject_registrations_unique",
        ),
    )
    op.create_index(
        "idx_student_subject_registrations_student",
        "student_subject_registrations",
        ["student_id", "academic_year"],
    )
    op.execute(
        """
        INSERT INTO student_subject_registrations
            (school_id, student_id, subject_id, academic_year, status)
        SELECT DISTINCT e.school_id, e.student_id, ta.subject_id, e.academic_year, 'ACTIVE'
        FROM enrollments e
        JOIN classes c ON c.id = e.class_id
        JOIN teacher_assignments ta
          ON ta.school_id = e.school_id
         AND ta.class_id = e.class_id
         AND ta.stream_id = e.stream_id
         AND ta.academic_year = e.academic_year
        WHERE e.status = 'ACTIVE'
          AND (
            lower(coalesce(e.cycle, c.cycle, '')) LIKE '%2nd%'
            OR lower(coalesce(e.cycle, c.cycle, '')) LIKE '%2e cycle%'
            OR lower(coalesce(e.cycle, c.cycle, '')) LIKE '%second cycle%'
            OR lower(coalesce(e.cycle, c.cycle, '')) LIKE '%deuxieme%'
          )
        """
    )


def downgrade() -> None:
    op.drop_index("idx_student_subject_registrations_student", table_name="student_subject_registrations")
    op.drop_table("student_subject_registrations")
