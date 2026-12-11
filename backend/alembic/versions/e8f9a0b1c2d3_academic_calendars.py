"""Add academic calendar defaults and institution overrides

Revision ID: e8f9a0b1c2d3
Revises: d7e8f9a0b1c2
Create Date: 2026-11-15
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "e8f9a0b1c2d3"
down_revision = "d7e8f9a0b1c2"
branch_labels = None
depends_on = None


NAV_ENTRY = {
    "key": "platform-academic-calendar",
    "label": "Academic Calendar",
    "href": "/platform/academic-calendar",
    "feature": "platform_administration",
    "icon": "calendar",
    "order": 26,
}


def _load_navigation(bind) -> list[dict]:
    value = bind.execute(
        sa.text(
            "SELECT navigation_metadata FROM modules WHERE code = 'platform_administration'"
        )
    ).scalar()
    if not value:
        return []
    if isinstance(value, str):
        value = json.loads(value)
    if isinstance(value, dict):
        return list(value.values()) if value else []
    return list(value)


def _write_navigation(bind, entries: list[dict]) -> None:
    bind.execute(
        sa.text(
            """
            UPDATE modules
            SET navigation_metadata = CAST(:metadata AS json),
                updated_at = now()
            WHERE code = 'platform_administration'
            """
        ),
        {"metadata": json.dumps(entries)},
    )


def upgrade() -> None:
    op.create_table(
        "academic_calendars",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("school_id", sa.Integer(), nullable=True),
        sa.Column("academic_year", sa.String(length=20), nullable=False),
        sa.Column("academic_year_start_date", sa.Date(), nullable=False),
        sa.Column("academic_year_end_date", sa.Date(), nullable=False),
        sa.Column("term_1_start_date", sa.Date(), nullable=True),
        sa.Column("term_1_end_date", sa.Date(), nullable=True),
        sa.Column("term_2_start_date", sa.Date(), nullable=True),
        sa.Column("term_2_end_date", sa.Date(), nullable=True),
        sa.Column("term_3_start_date", sa.Date(), nullable=True),
        sa.Column("term_3_end_date", sa.Date(), nullable=True),
        sa.Column("semester_1_start_date", sa.Date(), nullable=True),
        sa.Column("semester_1_end_date", sa.Date(), nullable=True),
        sa.Column("semester_2_start_date", sa.Date(), nullable=True),
        sa.Column("semester_2_end_date", sa.Date(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["school_id"], ["schools.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "school_id", "academic_year", name="academic_calendars_school_year_unique"
        ),
    )
    op.create_index(
        "academic_calendars_platform_year_unique",
        "academic_calendars",
        ["academic_year"],
        unique=True,
        postgresql_where=sa.text("school_id IS NULL"),
    )
    op.create_index(
        "idx_academic_calendars_school_id", "academic_calendars", ["school_id"]
    )
    op.create_index(
        "idx_academic_calendars_academic_year",
        "academic_calendars",
        ["academic_year"],
    )

    bind = op.get_bind()
    entries = [entry for entry in _load_navigation(bind) if entry.get("key") != NAV_ENTRY["key"]]
    entries.append(NAV_ENTRY)
    _write_navigation(bind, entries)


def downgrade() -> None:
    bind = op.get_bind()
    _write_navigation(
        bind,
        [entry for entry in _load_navigation(bind) if entry.get("key") != NAV_ENTRY["key"]],
    )
    op.drop_index("idx_academic_calendars_academic_year", table_name="academic_calendars")
    op.drop_index("idx_academic_calendars_school_id", table_name="academic_calendars")
    op.drop_index(
        "academic_calendars_platform_year_unique", table_name="academic_calendars"
    )
    op.drop_table("academic_calendars")
