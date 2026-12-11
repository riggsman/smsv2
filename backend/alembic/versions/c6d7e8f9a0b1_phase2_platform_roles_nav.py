"""Add platform roles and authorization inspector navigation

Revision ID: c6d7e8f9a0b1
Revises: b5c6d7e8f9a0
Create Date: 2026-11-15
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "c6d7e8f9a0b1"
down_revision = "b5c6d7e8f9a0"
branch_labels = None
depends_on = None


ENTRIES = [
    {
        "key": "platform-roles",
        "label": "Platform Roles",
        "href": "/platform/roles",
        "feature": "platform_administration",
        "icon": "shield-check",
        "order": 46,
    },
    {
        "key": "platform-authorization",
        "label": "Authorization Inspector",
        "href": "/platform/authorization",
        "feature": "platform_administration",
        "icon": "shield-alert",
        "order": 47,
    },
]


def _load(bind) -> list[dict]:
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


def _write(bind, entries: list[dict]) -> None:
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
    bind = op.get_bind()
    keys = {entry["key"] for entry in ENTRIES}
    entries = [entry for entry in _load(bind) if entry.get("key") not in keys]
    entries.extend(ENTRIES)
    _write(bind, entries)


def downgrade() -> None:
    bind = op.get_bind()
    keys = {entry["key"] for entry in ENTRIES}
    _write(bind, [entry for entry in _load(bind) if entry.get("key") not in keys])
