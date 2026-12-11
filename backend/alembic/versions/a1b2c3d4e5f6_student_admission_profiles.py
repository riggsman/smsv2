"""Student admission profiles and documents

Revision ID: a1b2c3d4e5f6
Revises: e3f4a5b6c7d8
Create Date: 2026-11-18
"""

import sqlalchemy as sa

from alembic import op

revision = "a1b2c3d4e5f6"
down_revision = "e3f4a5b6c7d8"
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def upgrade() -> None:
    tables = set(_inspector().get_table_names())

    if "student_profiles" not in tables:
        op.create_table(
            "student_profiles",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("registration_number", sa.String(50), nullable=False),
            sa.Column("birth_place", sa.String(120), nullable=True),
            sa.Column("address", sa.Text(), nullable=True),
            sa.Column("phone", sa.String(50), nullable=True),
            sa.Column("email", sa.String(255), nullable=True),
            sa.Column("institution_type", sa.String(50), nullable=True),
            sa.Column("student_category", sa.String(50), nullable=True),
            sa.Column("previous_school", sa.String(255), nullable=True),
            sa.Column("guardian_name", sa.String(255), nullable=True),
            sa.Column("guardian_phone", sa.String(50), nullable=True),
            sa.Column("guardian_email", sa.String(255), nullable=True),
            sa.Column("guardian_relationship", sa.String(50), nullable=True),
            sa.Column("guardian_address", sa.Text(), nullable=True),
            sa.Column("emergency_name", sa.String(255), nullable=True),
            sa.Column("emergency_phone", sa.String(50), nullable=True),
            sa.Column("emergency_email", sa.String(255), nullable=True),
            sa.Column("emergency_relationship", sa.String(50), nullable=True),
            sa.Column("emergency_address", sa.Text(), nullable=True),
            sa.Column("application_status", sa.String(30), nullable=False, server_default="SUBMITTED"),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("school_id", "registration_number", name="student_profiles_school_registration_unique"),
        )
        op.create_index("idx_student_profiles_school_id", "student_profiles", ["school_id"], unique=False)
        op.create_index("idx_student_profiles_registration_number", "student_profiles", ["registration_number"], unique=False)
        op.execute(sa.text(
            "INSERT INTO student_profiles "
            "(school_id, student_id, registration_number, application_status, submitted_at) "
            "SELECT school_id, id, 'REG-' || school_id::text || '-' || lpad(id::text, 6, '0'), "
            "'ACTIVE', created_at FROM students "
            "WHERE NOT EXISTS (SELECT 1 FROM student_profiles sp WHERE sp.student_id = students.id)"
        ))

    if "admission_documents" not in tables:
        op.create_table(
            "admission_documents",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("document_type", sa.String(50), nullable=False),
            sa.Column("file_name", sa.String(255), nullable=False),
            sa.Column("content_type", sa.String(100), nullable=True),
            sa.Column("file_size", sa.Integer(), nullable=False),
            sa.Column("storage_path", sa.String(500), nullable=False),
            sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("idx_admission_documents_school_id", "admission_documents", ["school_id"], unique=False)
        op.create_index("idx_admission_documents_student_id", "admission_documents", ["student_id"], unique=False)


def downgrade() -> None:
    tables = set(_inspector().get_table_names())

    if "admission_documents" in tables:
        op.drop_table("admission_documents")

    if "student_profiles" in tables:
        op.drop_table("student_profiles")
