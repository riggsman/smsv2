"""Add platform permission policies to navigation metadata

Revision ID: b5c6d7e8f9a0
Revises: a4b5c6d7e8f9
Create Date: 2026-11-15
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "b5c6d7e8f9a0"
down_revision = "a4b5c6d7e8f9"
branch_labels = None
depends_on = None


ENTRY = {
    "key": "platform-permissions",
    "label": "Permission Policies",
    "href": "/platform/permissions",
    "feature": "platform_administration",
    "icon": "shield-alert",
    "order": 45,
}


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


def upgrade() -> None:
    bind = op.get_bind()
    entries = [
        entry
        for entry in _load(bind)
        if entry.get("key") != ENTRY["key"]
    ]
    entries.append(ENTRY)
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


def downgrade() -> None:
    bind = op.get_bind()
    entries = [
        entry for entry in _load(bind) if entry.get("key") != ENTRY["key"]
    ]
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
