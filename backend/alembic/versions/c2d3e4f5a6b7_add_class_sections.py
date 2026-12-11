"""Add platform-managed class sections

Revision ID: c2d3e4f5a6b7
Revises: b1c2d3e4f5a6
Create Date: 2026-12-11

"""
import sqlalchemy as sa
from alembic import op

revision = "c2d3e4f5a6b7"
down_revision = "b1c2d3e4f5a6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "class_sections",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(length=20), nullable=False, unique=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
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
    )
    op.create_index("idx_class_sections_status", "class_sections", ["status"])
    op.bulk_insert(
        sa.table(
            "class_sections",
            sa.column("code", sa.String),
            sa.column("name", sa.String),
            sa.column("description", sa.Text),
            sa.column("status", sa.String),
        ),
        [
            {"code": "FR", "name": "French", "description": "French section", "status": "ACTIVE"},
            {"code": "EN", "name": "English", "description": "English section", "status": "ACTIVE"},
            {"code": "BILINGUAL", "name": "Bilingual", "description": "Bilingual section", "status": "ACTIVE"},
        ],
    )


def downgrade() -> None:
    op.drop_index("idx_class_sections_status", table_name="class_sections")
    op.drop_table("class_sections")
