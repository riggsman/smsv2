"""Branches on classes and classrooms; user branch scopes (branch administrators)

Revision ID: c9d0e1f2a3b6
Revises: b8c9d0e1f2a5
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

revision = "c9d0e1f2a3b6"
down_revision = "b8c9d0e1f2a5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("classes", sa.Column("branch_id", sa.Integer(), sa.ForeignKey("school_branches.id", ondelete="RESTRICT"), nullable=True))
    op.add_column("classrooms", sa.Column("branch_id", sa.Integer(), sa.ForeignKey("school_branches.id", ondelete="RESTRICT"), nullable=True))
    # A class name and level are unique per campus (branch), not per school.
    op.drop_constraint("classes_school_name_level_unique", "classes", type_="unique")
    op.execute(
        "CREATE UNIQUE INDEX classes_school_branch_name_level_unique "
        "ON classes (school_id, coalesce(branch_id, 0), name, level)"
    )
    op.create_table(
        "user_branch_scopes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("school_branches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "branch_id", name="user_branch_scopes_unique"),
    )


def downgrade() -> None:
    op.drop_table("user_branch_scopes")
    op.execute("DROP INDEX IF EXISTS classes_school_branch_name_level_unique")
    op.create_unique_constraint("classes_school_name_level_unique", "classes", ["school_id", "name", "level"])
    op.drop_column("classrooms", "branch_id")
    op.drop_column("classes", "branch_id")
