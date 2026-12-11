"""Add teacher mark registration entry to the academic management navigation

Revision ID: c1d2e3f4a5b6
Revises: b0c1d2e3f4a5
Create Date: 2026-11-17
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "c1d2e3f4a5b6"
down_revision = "b0c1d2e3f4a5"
branch_labels = None
depends_on = None

MODULE_CODE = "academic_management"
NAV_ENTRY = {
    "key": "teacher-marks",
    "label": "Mark Registration",
    "href": "/teacher/marks",
    "feature": "academic_management",
    "icon": "pencil",
    "order": 115,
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
