"""Admission applications, their status history and documents

Revision ID: f6a7b8c9d0e3
Revises: e5f6a7b8c9d2
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

revision = "f6a7b8c9d0e3"
down_revision = "e5f6a7b8c9d2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "admission_applications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("reference", sa.String(30), nullable=False),
        sa.Column("academic_year", sa.String(20), nullable=False),
        sa.Column("source", sa.String(10), nullable=False, server_default="STAFF"),
        sa.Column("applicant_name", sa.String(255), nullable=False),
        sa.Column("dob", sa.String(10), nullable=True),
        sa.Column("gender", sa.String(10), nullable=True),
        sa.Column("birth_place", sa.String(120), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("previous_school", sa.String(255), nullable=True),
        sa.Column("class_id", sa.Integer(), sa.ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("stream_id", sa.Integer(), sa.ForeignKey("streams.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("track", sa.String(30), nullable=True),
        sa.Column("series", sa.String(20), nullable=True),
        sa.Column("guardian_name", sa.String(255), nullable=True),
        sa.Column("guardian_phone", sa.String(50), nullable=True),
        sa.Column("guardian_email", sa.String(255), nullable=True),
        sa.Column("guardian_relationship", sa.String(30), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="SUBMITTED"),
        sa.Column("decision_reason", sa.String(500), nullable=True),
        sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("converted_student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="SET NULL"), nullable=True, unique=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("school_id", "reference", name="admission_applications_reference_unique"),
    )
    op.create_index("idx_admission_applications_school_status", "admission_applications", ["school_id", "status"])
    op.create_table(
        "admission_application_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("admission_applications.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_status", sa.String(30), nullable=True),
        sa.Column("to_status", sa.String(30), nullable=False),
        sa.Column("comment", sa.String(500), nullable=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_admission_application_events_application", "admission_application_events", ["application_id"])
    op.create_table(
        "admission_application_documents",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("admission_applications.id", ondelete="CASCADE"), nullable=False),
        sa.Column("document_type", sa.String(50), nullable=False),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("storage_path", sa.String(500), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_admission_application_documents_application", "admission_application_documents", ["application_id"])


def downgrade() -> None:
    op.drop_table("admission_application_documents")
    op.drop_table("admission_application_events")
    op.drop_table("admission_applications")
