"""Tenant role permissions: an institution's own changes to shared system roles

Revision ID: d4e5f6a7b8c1
Revises: c3d4e5f6a7b0
Create Date: 2026-12-16
"""

import sqlalchemy as sa
from alembic import op

revision = "d4e5f6a7b8c1"
down_revision = "c3d4e5f6a7b0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenant_role_permissions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role_id", sa.Integer(), sa.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "permission_id", sa.Integer(), sa.ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("effect", sa.String(10), nullable=False),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("school_id", "role_id", "permission_id", name="tenant_role_permissions_unique"),
        sa.CheckConstraint("effect IN ('GRANT', 'REVOKE')", name="ck_tenant_role_permissions_effect"),
    )
    op.create_index(
        "idx_tenant_role_permissions_school_role", "tenant_role_permissions", ["school_id", "role_id"]
    )


def downgrade() -> None:
    op.drop_index("idx_tenant_role_permissions_school_role", table_name="tenant_role_permissions")
    op.drop_table("tenant_role_permissions")
