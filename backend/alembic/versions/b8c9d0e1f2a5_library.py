"""Library: titles, copies (barcodes), loans with fines, reservations

Revision ID: b8c9d0e1f2a5
Revises: a7b8c9d0e1f4
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

revision = "b8c9d0e1f2a5"
down_revision = "a7b8c9d0e1f4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "library_titles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("isbn", sa.String(20), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("authors", sa.String(255), nullable=True),
        sa.Column("publisher", sa.String(150), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(60), nullable=True),
        sa.Column("language", sa.String(10), nullable=True),
        sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_library_titles_school", "library_titles", ["school_id"])
    op.create_table(
        "library_reservations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("library_titles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("staff_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="WAITING"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("ready_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("idx_library_reservations_title", "library_reservations", ["title_id", "status"])
    op.create_table(
        "library_copies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("library_titles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("barcode", sa.String(40), nullable=False),
        sa.Column("shelf", sa.String(40), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="AVAILABLE"),
        sa.Column("reserved_for", sa.Integer(), sa.ForeignKey("library_reservations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("school_id", "barcode", name="library_copies_barcode_unique"),
    )
    op.create_index("idx_library_copies_title", "library_copies", ["title_id"])
    op.create_table(
        "library_loans",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("copy_id", sa.Integer(), sa.ForeignKey("library_copies.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("staff_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("returned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("renewals", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="ON_LOAN"),
        sa.Column("fine_amount", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fine_adjustment_id", sa.Integer(), sa.ForeignKey("fee_adjustments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("issued_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("returned_to", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("idx_library_loans_school_status", "library_loans", ["school_id", "status"])
    op.create_index("idx_library_loans_student", "library_loans", ["student_id"])


def downgrade() -> None:
    op.drop_table("library_loans")
    op.drop_table("library_copies")
    op.drop_table("library_reservations")
    op.drop_table("library_titles")
