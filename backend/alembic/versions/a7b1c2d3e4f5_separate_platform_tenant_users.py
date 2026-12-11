"""Separate platform users from tenant users

Revision ID: a7b1c2d3e4f5
Revises: 9f3c1a7b2d4e
Create Date: 2026-11-14
"""

from alembic import op

revision = "a7b1c2d3e4f5"
down_revision = "9f3c1a7b2d4e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS user_type VARCHAR(20) "
        "NOT NULL DEFAULT 'TENANT'"
    )
    op.execute("ALTER TABLE users ALTER COLUMN school_id DROP NOT NULL")
    op.execute(
        "UPDATE users SET user_type = 'PLATFORM', school_id = NULL "
        "WHERE role = 'SUPER_ADMIN'"
    )
    op.execute("CREATE INDEX IF NOT EXISTS idx_users_user_type ON users (user_type)")
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'ck_users_type_school'
            ) THEN
                ALTER TABLE users
                    ADD CONSTRAINT ck_users_type_school
                    CHECK (
                        (user_type = 'PLATFORM' AND school_id IS NULL)
                        OR (user_type = 'TENANT' AND school_id IS NOT NULL)
                    );
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS ck_users_type_school")
    op.execute("DROP INDEX IF EXISTS idx_users_user_type")
    op.execute(
        "UPDATE users SET school_id = (SELECT MIN(id) FROM schools) "
        "WHERE school_id IS NULL"
    )
    op.execute("ALTER TABLE users ALTER COLUMN school_id SET NOT NULL")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS user_type")
