"""Seed module navigation metadata

Revision ID: a4b5c6d7e8f9
Revises: f3a6b7c8d9e0
Create Date: 2026-11-15
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "a4b5c6d7e8f9"
down_revision = "f3a6b7c8d9e0"
branch_labels = None
depends_on = None


NAVIGATION = {
    "dashboard": [
        {
            "key": "dashboard",
            "label": "Dashboard",
            "href": "/dashboard",
            "feature": "dashboard",
            "icon": "layout-dashboard",
            "order": 10,
        }
    ],
    "administration": [
        {
            "key": "institution-profile",
            "label": "Institution Profile",
            "href": "/institution/profile",
            "feature": "administration",
            "icon": "building-2",
            "order": 20,
        },
        {
            "key": "institution-features",
            "label": "Features",
            "href": "/institution/features",
            "feature": "administration",
            "icon": "layers",
            "order": 21,
        },
        {
            "key": "institution-roles",
            "label": "Roles & Permissions",
            "href": "/institution/roles",
            "feature": "administration",
            "icon": "shield-check",
            "order": 22,
        },
        {
            "key": "institution-permissions",
            "label": "Permission Policies",
            "href": "/institution/permissions",
            "feature": "administration",
            "icon": "shield-alert",
            "order": 23,
        },
        {
            "key": "institution-settings",
            "label": "Configuration",
            "href": "/institution/settings",
            "feature": "administration",
            "icon": "settings-2",
            "order": 24,
        },
        {
            "key": "institution-members",
            "label": "Members",
            "href": "/institution/memberships",
            "feature": "administration",
            "icon": "users-round",
            "order": 25,
        },
        {
            "key": "audit",
            "label": "Audit",
            "href": "/audit",
            "feature": "administration",
            "icon": "shield-alert",
            "order": 150,
        },
    ],
    "students": [
        {
            "key": "students",
            "label": "Students",
            "href": "/admission",
            "feature": "students",
            "icon": "users",
            "order": 60,
        }
    ],
    "staff": [
        {
            "key": "teachers",
            "label": "Teachers",
            "href": "/teachers",
            "feature": "staff",
            "icon": "user-round",
            "order": 70,
        }
    ],
    "academic_management": [
        {
            "key": "classes",
            "label": "Classes",
            "href": "/academic",
            "feature": "academic_management",
            "icon": "building-2",
            "order": 80,
        },
        {
            "key": "grades",
            "label": "Grades",
            "href": "/academics",
            "feature": "academic_management",
            "icon": "book-open",
            "order": 90,
        },
        {
            "key": "promotion",
            "label": "Promotion",
            "href": "/promotion",
            "feature": "academic_management",
            "icon": "trending-up",
            "order": 130,
        },
    ],
    "attendance": [
        {
            "key": "attendance",
            "label": "Attendance",
            "href": "/attendance",
            "feature": "attendance",
            "icon": "clock",
            "order": 100,
        }
    ],
    "timetable": [
        {
            "key": "timetable",
            "label": "Timetable",
            "href": "/timetable/personal",
            "feature": "timetable",
            "icon": "calendar",
            "order": 110,
        }
    ],
    "finance": [
        {
            "key": "fees",
            "label": "Fees",
            "href": "/fees/invoices",
            "feature": "finance",
            "icon": "credit-card",
            "order": 120,
        }
    ],
    "reporting": [
        {
            "key": "reports",
            "label": "Reports",
            "href": "/reports",
            "feature": "reporting",
            "icon": "file-text",
            "order": 140,
        }
    ],
    "platform_administration": [
        {
            "key": "platform-dashboard",
            "label": "Dashboard",
            "href": "/dashboard",
            "feature": "platform_administration",
            "icon": "layout-dashboard",
            "order": 10,
        },
        {
            "key": "platform-schools",
            "label": "Schools",
            "href": "/platform/schools",
            "feature": "platform_administration",
            "icon": "building-2",
            "order": 20,
        },
        {
            "key": "platform-institution-types",
            "label": "Institution Types",
            "href": "/platform/institution-types",
            "feature": "platform_administration",
            "icon": "tags",
            "order": 30,
        },
        {
            "key": "platform-modules",
            "label": "Modules and Features",
            "href": "/platform/modules",
            "feature": "platform_administration",
            "icon": "layers",
            "order": 40,
        },
        {
            "key": "platform-configuration",
            "label": "Configuration",
            "href": "/platform/configuration",
            "feature": "platform_administration",
            "icon": "settings-2",
            "order": 50,
        },
    ],
}


def upgrade() -> None:
    bind = op.get_bind()
    for code, metadata in NAVIGATION.items():
        bind.execute(
            sa.text(
                """
                UPDATE modules
                SET navigation_metadata = CAST(:metadata AS json),
                    updated_at = now()
                WHERE code = :code
                """
            ),
            {"code": code, "metadata": json.dumps(metadata)},
        )


def downgrade() -> None:
    bind = op.get_bind()
    for code in NAVIGATION:
        bind.execute(
            sa.text(
                """
                UPDATE modules
                SET navigation_metadata = NULL,
                    updated_at = now()
                WHERE code = :code
                """
            ),
            {"code": code},
        )
