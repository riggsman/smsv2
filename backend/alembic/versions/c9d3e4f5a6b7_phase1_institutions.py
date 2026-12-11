"""Add institution types, profiles and memberships

Revision ID: c9d3e4f5a6b7
Revises: b8c2d3e4f5a6
Create Date: 2026-11-15
"""

import sqlalchemy as sa
from alembic import op

revision = "c9d3e4f5a6b7"
down_revision = "b8c2d3e4f5a6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "institution_types",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("code", name="institution_types_code_unique"),
    )
    op.create_index("idx_institution_types_status", "institution_types", ["status"])

    op.add_column(
        "schools",
        sa.Column(
            "institution_type_id",
            sa.Integer(),
            sa.ForeignKey("institution_types.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("schools", sa.Column("code", sa.String(length=50), nullable=True))
    op.add_column("schools", sa.Column("email", sa.String(length=255), nullable=True))
    op.add_column("schools", sa.Column("address", sa.Text(), nullable=True))
    op.add_column("schools", sa.Column("motto", sa.String(length=255), nullable=True))
    op.add_column(
        "schools",
        sa.Column("language", sa.String(length=5), server_default="FR", nullable=False),
    )
    op.add_column(
        "schools",
        sa.Column(
            "timezone",
            sa.String(length=64),
            server_default="Africa/Douala",
            nullable=False,
        ),
    )
    op.create_index("idx_schools_institution_type_id", "schools", ["institution_type_id"])
    op.create_index("uq_schools_code", "schools", ["code"], unique=True)

    op.execute(
        """
        INSERT INTO institution_types (code, name, description, status)
        VALUES
            ('PRIMARY', 'Primary', 'Primary and nursery education institutions.', 'ACTIVE'),
            ('SECONDARY', 'Secondary', 'Secondary and high school institutions.', 'ACTIVE'),
            ('TECHNICAL_VOCATIONAL', 'Technical and Vocational', 'Technical and vocational training institutions.', 'ACTIVE'),
            ('HIGHER_EDUCATION', 'Higher Education', 'Universities, colleges and higher education institutions.', 'ACTIVE')
        ON CONFLICT (code) DO NOTHING
        """
    )

    op.create_table(
        "institution_memberships",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "school_id",
            sa.Integer(),
            sa.ForeignKey("schools.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint(
            "school_id",
            "user_id",
            name="institution_memberships_school_user_unique",
        ),
    )
    op.create_index(
        "idx_institution_memberships_school_id",
        "institution_memberships",
        ["school_id"],
    )
    op.create_index(
        "idx_institution_memberships_user_id",
        "institution_memberships",
        ["user_id"],
    )
    op.create_index(
        "idx_institution_memberships_status",
        "institution_memberships",
        ["status"],
    )

    op.execute(
        """
        INSERT INTO institution_memberships (school_id, user_id, status, is_primary)
        SELECT school_id, id, 'ACTIVE', true
        FROM users
        WHERE user_type = 'TENANT' AND school_id IS NOT NULL
        ON CONFLICT (school_id, user_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.drop_index("idx_institution_memberships_status", table_name="institution_memberships")
    op.drop_index("idx_institution_memberships_user_id", table_name="institution_memberships")
    op.drop_index("idx_institution_memberships_school_id", table_name="institution_memberships")
    op.drop_table("institution_memberships")

    op.drop_index("uq_schools_code", table_name="schools")
    op.drop_index("idx_schools_institution_type_id", table_name="schools")
    op.drop_column("schools", "timezone")
    op.drop_column("schools", "language")
    op.drop_column("schools", "motto")
    op.drop_column("schools", "address")
    op.drop_column("schools", "email")
    op.drop_column("schools", "code")
    op.drop_column("schools", "institution_type_id")

    op.drop_index("idx_institution_types_status", table_name="institution_types")
    op.drop_table("institution_types")
