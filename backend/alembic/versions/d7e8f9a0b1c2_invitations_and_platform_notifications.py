"""Add school invitations, registration requests and platform notifications

Revision ID: d7e8f9a0b1c2
Revises: c6d7e8f9a0b1
Create Date: 2026-11-15
"""

import json

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "d7e8f9a0b1c2"
down_revision = "c6d7e8f9a0b1"
branch_labels = None
depends_on = None


NAV_ENTRY = {
    "key": "platform-invitations",
    "label": "Invitations",
    "href": "/platform/invitations",
    "feature": "platform_administration",
    "icon": "mail-plus",
    "order": 25,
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
        "school_registration_requests",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("school_name", sa.String(length=255), nullable=False),
        sa.Column("institution_type_code", sa.String(length=50), nullable=True),
        sa.Column("section", sa.String(length=20), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("admin_name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("whatsapp", sa.String(length=50), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_school_registration_requests_status",
        "school_registration_requests",
        ["status"],
    )
    op.create_index(
        "idx_school_registration_requests_email",
        "school_registration_requests",
        ["email"],
    )
    op.create_index(
        "idx_school_registration_requests_created_at",
        "school_registration_requests",
        ["created_at"],
    )

    op.create_table(
        "school_invitations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("registration_request_id", sa.Integer(), nullable=True),
        sa.Column("school_name", sa.String(length=255), nullable=False),
        sa.Column("institution_type_code", sa.String(length=50), nullable=True),
        sa.Column("section", sa.String(length=20), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("admin_name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("whatsapp", sa.String(length=50), nullable=True),
        sa.Column("token", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "delivery",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["registration_request_id"],
            ["school_registration_requests.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token"),
    )
    op.create_index("idx_school_invitations_status", "school_invitations", ["status"])
    op.create_index("idx_school_invitations_email", "school_invitations", ["email"])
    op.create_index(
        "idx_school_invitations_expires_at", "school_invitations", ["expires_at"]
    )
    op.create_index(
        "idx_school_invitations_created_at", "school_invitations", ["created_at"]
    )

    op.create_table(
        "platform_notifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "data",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "delivery",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_platform_notifications_user_id", "platform_notifications", ["user_id"]
    )
    op.create_index(
        "idx_platform_notifications_read_at", "platform_notifications", ["read_at"]
    )
    op.create_index(
        "idx_platform_notifications_created_at",
        "platform_notifications",
        ["created_at"],
    )

    bind = op.get_bind()
    keys = {NAV_ENTRY["key"]}
    entries = [entry for entry in _load_navigation(bind) if entry.get("key") not in keys]
    entries.append(NAV_ENTRY)
    _write_navigation(bind, entries)


def downgrade() -> None:
    bind = op.get_bind()
    _write_navigation(
        bind,
        [
            entry
            for entry in _load_navigation(bind)
            if entry.get("key") != NAV_ENTRY["key"]
        ],
    )
    op.drop_table("platform_notifications")
    op.drop_table("school_invitations")
    op.drop_table("school_registration_requests")
