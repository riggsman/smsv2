"""Notification provider settings, grade approval workflow and transcript access

Revision ID: d2e3f4a5b6c7
Revises: c1d2e3f4a5b6
Create Date: 2026-11-17
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "d2e3f4a5b6c7"
down_revision = "c1d2e3f4a5b6"
branch_labels = None
depends_on = None

MODULE_CODE = "academic_management"
NAV_ENTRY = {
    "key": "principal-approvals",
    "label": "Mark Approvals",
    "href": "/principal/approvals",
    "feature": "academic_management",
    "icon": "check-circle",
    "order": 116,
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
    op.add_column("notification_settings", sa.Column("smtp_host", sa.String(255), nullable=True))
    op.add_column("notification_settings", sa.Column("smtp_port", sa.Integer(), nullable=True, server_default="587"))
    op.add_column("notification_settings", sa.Column("smtp_username", sa.String(255), nullable=True))
    op.add_column("notification_settings", sa.Column("smtp_password", sa.String(500), nullable=True))
    op.add_column("notification_settings", sa.Column("smtp_use_tls", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("notification_settings", sa.Column("smtp_from_email", sa.String(255), nullable=True))
    op.add_column("notification_settings", sa.Column("smtp_from_name", sa.String(255), nullable=True))
    op.add_column("notification_settings", sa.Column("sms_webhook_url", sa.Text(), nullable=True))
    op.add_column("notification_settings", sa.Column("sms_webhook_token", sa.Text(), nullable=True))
    op.add_column("notification_settings", sa.Column("whatsapp_webhook_url", sa.Text(), nullable=True))
    op.add_column("notification_settings", sa.Column("whatsapp_webhook_token", sa.Text(), nullable=True))

    op.add_column("grades", sa.Column("approval_status", sa.String(20), nullable=False, server_default="DRAFT"))
    op.add_column("grades", sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("grades", sa.Column("approved_by", sa.Integer(), nullable=True))
    op.add_column("grades", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("grades", sa.Column("rejection_reason", sa.Text(), nullable=True))
    op.execute("UPDATE grades SET approval_status = 'APPROVED'")
    op.create_index("idx_grades_approval_status", "grades", ["approval_status"], unique=False)

    op.execute(
        """
        UPDATE platform_feature_policies
        SET default_tenant_enabled = true,
            global_mode = 'AVAILABLE'
        WHERE feature_id IN (SELECT id FROM features WHERE code = 'transcripts')
        """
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
    op.execute(
        """
        UPDATE platform_feature_policies
        SET default_tenant_enabled = false
        WHERE feature_id IN (SELECT id FROM features WHERE code = 'transcripts')
        """
    )
    op.drop_index("idx_grades_approval_status", table_name="grades")
    op.drop_column("grades", "rejection_reason")
    op.drop_column("grades", "approved_at")
    op.drop_column("grades", "approved_by")
    op.drop_column("grades", "submitted_at")
    op.drop_column("grades", "approval_status")
    op.drop_column("notification_settings", "whatsapp_webhook_token")
    op.drop_column("notification_settings", "whatsapp_webhook_url")
    op.drop_column("notification_settings", "sms_webhook_token")
    op.drop_column("notification_settings", "sms_webhook_url")
    op.drop_column("notification_settings", "smtp_from_name")
    op.drop_column("notification_settings", "smtp_from_email")
    op.drop_column("notification_settings", "smtp_use_tls")
    op.drop_column("notification_settings", "smtp_password")
    op.drop_column("notification_settings", "smtp_username")
    op.drop_column("notification_settings", "smtp_port")
    op.drop_column("notification_settings", "smtp_host")
