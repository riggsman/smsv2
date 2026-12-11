"""add_proprietor_role

Revision ID: cd9ac066fd39
Revises: e7f8a9b0c1d2
Create Date: 2026-12-10 12:20:39.924636

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'cd9ac066fd39'
down_revision = 'e7f8a9b0c1d2'
branch_labels = None
depends_on = None

PROPRIETOR_PERMISSIONS = [
    # Students & demographics (read-only)
    "students.profile.view",
    # Admissions analytics (read-only)
    "students.placement.view",
    # Academic performance analytics (read-only)
    "results.result.review",
    # Financial overview (read-only)
    "finance.access",
    "finance.payment.view",
    # Audit logs / oversight (read-only)
    "administration.audit.view",
]


def upgrade() -> None:
    bind = op.get_bind()

    # Seed the Proprietor (school owner) system role, shared across tenants.
    bind.execute(
        sa.text(
            """
            INSERT INTO roles (code, name, description, role_type, is_system, status, school_id)
            VALUES (:code, :name, :description, :role_type, true, 'ACTIVE', NULL)
            ON CONFLICT (code) DO UPDATE
            SET name = EXCLUDED.name,
                description = EXCLUDED.description,
                role_type = EXCLUDED.role_type,
                is_system = true,
                status = 'ACTIVE',
                school_id = NULL,
                updated_at = now()
            """
        ),
        {
            "code": "PROPRIETOR",
            "name": "Proprietor",
            "description": "School owner with read-only executive oversight of students, staff, admissions, academics, finance, inventory and reports.",
            "role_type": "TENANT",
        },
    )

    _grant_codes(bind, "PROPRIETOR", PROPRIETOR_PERMISSIONS)


def downgrade() -> None:
    bind = op.get_bind()

    _revoke_codes(bind, "PROPRIETOR", PROPRIETOR_PERMISSIONS)

    bind.execute(
        sa.text(
            """
            DELETE FROM roles
            WHERE code = 'PROPRIETOR'
            """
        )
    )


def _grant_codes(bind, role_code: str, permission_codes: list[str]) -> None:
    for permission_code in permission_codes:
        bind.execute(
            sa.text(
                """
                INSERT INTO role_permissions (role_id, permission_id)
                SELECT r.id, p.id
                FROM roles r, permissions p
                WHERE r.code = :role_code AND p.code = :permission_code
                ON CONFLICT (role_id, permission_id) DO NOTHING
                """
            ),
            {"role_code": role_code, "permission_code": permission_code},
        )


def _revoke_codes(bind, role_code: str, permission_codes: list[str]) -> None:
    for permission_code in permission_codes:
        bind.execute(
            sa.text(
                """
                DELETE FROM role_permissions
                WHERE role_id = (SELECT id FROM roles WHERE code = :role_code)
                  AND permission_id = (SELECT id FROM permissions WHERE code = :permission_code)
                """
            ),
            {"role_code": role_code, "permission_code": permission_code},
        )
