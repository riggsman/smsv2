"""Fee adjustments (discounts, scholarships, waivers, exemptions, fines) and invoice gross amount

Revision ID: e5f6a7b8c9d2
Revises: d4e5f6a7b8c1
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

revision = "e5f6a7b8c9d2"
down_revision = "d4e5f6a7b8c1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("invoices", sa.Column("gross_amount", sa.Integer(), nullable=True))
    op.add_column("invoices", sa.Column("adjustment_amount", sa.Integer(), nullable=False, server_default="0"))
    op.execute("UPDATE invoices SET gross_amount = total_amount WHERE gross_amount IS NULL")
    op.create_table(
        "fee_adjustments",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("students.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("academic_year", sa.String(20), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("fee_type", sa.String(30), nullable=True),
        sa.Column("mode", sa.String(10), nullable=False),
        sa.Column("value", sa.Numeric(12, 2), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("reference", sa.String(120), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("requested_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("decided_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_note", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_fee_adjustments_school_student", "fee_adjustments", ["school_id", "student_id"])
    op.create_index("idx_fee_adjustments_invoice", "fee_adjustments", ["invoice_id"])


def downgrade() -> None:
    op.drop_index("idx_fee_adjustments_invoice", table_name="fee_adjustments")
    op.drop_index("idx_fee_adjustments_school_student", table_name="fee_adjustments")
    op.drop_table("fee_adjustments")
    op.drop_column("invoices", "adjustment_amount")
    op.drop_column("invoices", "gross_amount")
