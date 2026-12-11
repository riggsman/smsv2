"""add vice principal role

Revision ID: b1c2d3e4f5a6
Revises: cd9ac066fd39
Create Date: 2026-12-10 17:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b1c2d3e4f5a6"
down_revision: Union[str, None] = "cd9ac066fd39"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

VICE_PERMISSIONS = [
    "students.profile.view",
    "students.placement.view",
    "results.result.review",
]


def upgrade() -> None:
    bind = op.get_bind()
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
            "code": "VICE_PRINCIPAL",
            "name": "Vice Principal",
            "description": "Academic and operational supervision of students, staff, attendance, timetable and reports. Finance is excluded.",
            "role_type": "TENANT",
        },
    )
    for permission_code in VICE_PERMISSIONS:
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
            {"role_code": "VICE_PRINCIPAL", "permission_code": permission_code},
        )


def downgrade() -> None:
    bind = op.get_bind()
    for permission_code in VICE_PERMISSIONS:
        bind.execute(
            sa.text(
                """
                DELETE FROM role_permissions
                WHERE role_id = (SELECT id FROM roles WHERE code = :role_code)
                  AND permission_id = (SELECT id FROM permissions WHERE code = :permission_code)
                """
            ),
            {"role_code": "VICE_PRINCIPAL", "permission_code": permission_code},
        )
    bind.execute(sa.text("DELETE FROM roles WHERE code = 'VICE_PRINCIPAL'"))
