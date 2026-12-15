"""Add Features and Database backups to the platform navigation

The sidebar only shows entries listed in navigation_metadata, so new platform
pages must be registered here to appear.

Revision ID: b2c3d4e5f6a9
Revises: a1b2c3d4e5f8
Create Date: 2026-12-15
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "b2c3d4e5f6a9"
down_revision = "a1b2c3d4e5f8"
branch_labels = None
depends_on = None


ENTRIES = [
    {
        "key": "platform-features",
        "label": "Features",
        "href": "/platform/features",
        "feature": "platform_administration",
        "icon": "layers",
        "order": 22,
    },
    {
        "key": "platform-backups",
        "label": "Database backups",
        "href": "/platform/backups",
        "feature": "platform_administration",
        "icon": "database-backup",
        "order": 55,
    },
]
KEYS = {entry["key"] for entry in ENTRIES}


def _load(bind) -> list[dict]:
    value = bind.execute(
        sa.text("SELECT navigation_metadata FROM modules WHERE code = 'platform_administration'")
    ).scalar()
    if not value:
        return []
    if isinstance(value, str):
        value = json.loads(value)
    if isinstance(value, dict):
        return list(value.values()) if value else []
    return list(value)


def _save(bind, entries: list[dict]) -> None:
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
    entries = [entry for entry in _load(bind) if entry.get("key") not in KEYS]
    _save(bind, entries + ENTRIES)


def downgrade() -> None:
    bind = op.get_bind()
    _save(bind, [entry for entry in _load(bind) if entry.get("key") not in KEYS])
