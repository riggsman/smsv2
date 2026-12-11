"""Backfill Phase 2 role assignments from legacy user roles

Revision ID: f3a6b7c8d9e0
Revises: e2f5a6b7c8d9
Create Date: 2026-11-15
"""

import sqlalchemy as sa
from alembic import op

revision = "f3a6b7c8d9e0"
down_revision = "e2f5a6b7c8d9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text(
            """
            INSERT INTO roles (code, name, role_type, is_system, status)
            VALUES ('TEACHER', 'Teacher', 'TENANT', true, 'ACTIVE')
            ON CONFLICT (code) DO UPDATE
            SET name = EXCLUDED.name,
                role_type = EXCLUDED.role_type,
                updated_at = now()
            """
        )
    )
    for permission_code in [
        "courses.course.view",
        "assignments.assignment.create",
        "assignments.submission.grade",
        "assessment.marks.import",
    ]:
        bind.execute(
            sa.text(
                """
                INSERT INTO role_permissions (role_id, permission_id)
                SELECT r.id, p.id
                FROM roles r, permissions p
                WHERE r.code = 'TEACHER' AND p.code = :permission_code
                ON CONFLICT (role_id, permission_id) DO NOTHING
                """
            ),
            {"permission_code": permission_code},
        )

    bind.execute(
        sa.text(
            """
            INSERT INTO user_roles (membership_id, role_id)
            SELECT m.id, r.id
            FROM institution_memberships m
            JOIN users u ON u.id = m.user_id
            JOIN roles r ON r.code = u.role::text
            WHERE m.status = 'ACTIVE'
            ON CONFLICT (membership_id, role_id) DO NOTHING
            """
        )
    )

    bind.execute(
        sa.text(
            """
            INSERT INTO authorization_cache_versions (school_id, membership_id, version, reason)
            SELECT NULL, NULL, 1, 'phase2 initial'
            WHERE NOT EXISTS (
                SELECT 1 FROM authorization_cache_versions
                WHERE school_id IS NULL AND membership_id IS NULL
            )
            """
        )
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM user_roles
        WHERE role_id IN (SELECT id FROM roles WHERE code = 'TEACHER')
        """
    )
    op.execute("DELETE FROM role_permissions WHERE role_id IN (SELECT id FROM roles WHERE code = 'TEACHER')")
    op.execute("DELETE FROM roles WHERE code = 'TEACHER'")
    op.execute(
        """
        DELETE FROM authorization_cache_versions
        WHERE school_id IS NULL AND membership_id IS NULL AND reason = 'phase2 initial'
        """
    )
