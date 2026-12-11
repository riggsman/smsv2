"""Add transcripts and result slips entry to the transcripts navigation

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
Create Date: 2026-11-15
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "d5e6f7a8b9c0"
down_revision = "c4d5e6f7a8b9"
branch_labels = None
depends_on = None

MODULE_CODE = "transcripts"
NAV_ENTRY = {
    "key": "transcripts",
    "label": "Transcripts",
    "href": "/transcripts",
    "feature": "transcripts",
    "icon": "file-text",
    "order": 130,
}


def _load_navigation(bind) -> list[dict]:
    value = bind.execute(
        sa.text("SELECT navigation_metadata FROM modules WHERE code = :code"),
        {"code": MODULE_CODE},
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
            WHERE code = :code
            """
        ),
        {"metadata": json.dumps(entries), "code": MODULE_CODE},
    )


def upgrade() -> None:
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
