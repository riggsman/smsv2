"""Add platform-managed class forms

Revision ID: e4f5a6b7c8d9
Revises: d3e4f5a6b7c8
Create Date: 2026-12-11

"""
import sqlalchemy as sa
from alembic import op

revision = "e4f5a6b7c8d9"
down_revision = "d3e4f5a6b7c8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "class_forms",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("cycle", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="ACTIVE"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("cycle", "name", name="class_forms_cycle_name_unique"),
    )
    op.create_index("idx_class_forms_cycle_status", "class_forms", ["cycle", "status"])
    op.bulk_insert(
        sa.table(
            "class_forms",
            sa.column("cycle", sa.String),
            sa.column("name", sa.String),
            sa.column("sort_order", sa.Integer),
            sa.column("status", sa.String),
        ),
        [
            {"cycle": "1st Cycle", "name": "Form 1", "sort_order": 1, "status": "ACTIVE"},
            {"cycle": "1st Cycle", "name": "Form 2", "sort_order": 2, "status": "ACTIVE"},
            {"cycle": "1st Cycle", "name": "Form 3", "sort_order": 3, "status": "ACTIVE"},
            {"cycle": "1st Cycle", "name": "Form 4", "sort_order": 4, "status": "ACTIVE"},
            {"cycle": "1st Cycle", "name": "Form 5", "sort_order": 5, "status": "ACTIVE"},
            {"cycle": "2nd Cycle", "name": "Lower Sixth", "sort_order": 1, "status": "ACTIVE"},
            {"cycle": "2nd Cycle", "name": "Upper Sixth", "sort_order": 2, "status": "ACTIVE"},
        ],
    )


def downgrade() -> None:
    op.drop_index("idx_class_forms_cycle_status", table_name="class_forms")
    op.drop_table("class_forms")
