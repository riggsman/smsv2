"""Add teacher profile fields (SRS v1.5)

Revision ID: 9f3c1a7b2d4e
Revises: 661858ab902e
Create Date: 2026-11-14
"""

from alembic import op

revision = "9f3c1a7b2d4e"
down_revision = "661858ab902e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE teachers ADD COLUMN IF NOT EXISTS grade VARCHAR(50)")
    op.execute("ALTER TABLE teachers ADD COLUMN IF NOT EXISTS qualification VARCHAR(100)")
    op.execute("ALTER TABLE teachers ADD COLUMN IF NOT EXISTS phone VARCHAR(50)")
    op.execute("ALTER TABLE teachers ADD COLUMN IF NOT EXISTS email VARCHAR(255)")
    op.execute("ALTER TABLE teachers ADD COLUMN IF NOT EXISTS address VARCHAR(500)")
    op.execute("ALTER TABLE teachers ADD COLUMN IF NOT EXISTS suspension_reason VARCHAR(500)")
    op.execute(
        "ALTER TABLE teachers ADD COLUMN IF NOT EXISTS suspended_at TIMESTAMP WITH TIME ZONE"
    )
    op.execute("ALTER TABLE teachers ADD COLUMN IF NOT EXISTS suspended_by INTEGER")
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'teachers_suspended_by_fkey'
            ) THEN
                ALTER TABLE teachers
                    ADD CONSTRAINT teachers_suspended_by_fkey
                    FOREIGN KEY (suspended_by) REFERENCES users(id);
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE teachers DROP CONSTRAINT IF EXISTS teachers_suspended_by_fkey")
    op.execute("ALTER TABLE teachers DROP COLUMN IF EXISTS suspended_by")
    op.execute("ALTER TABLE teachers DROP COLUMN IF EXISTS suspended_at")
    op.execute("ALTER TABLE teachers DROP COLUMN IF EXISTS suspension_reason")
    op.execute("ALTER TABLE teachers DROP COLUMN IF EXISTS address")
    op.execute("ALTER TABLE teachers DROP COLUMN IF EXISTS email")
    op.execute("ALTER TABLE teachers DROP COLUMN IF EXISTS phone")
    op.execute("ALTER TABLE teachers DROP COLUMN IF EXISTS qualification")
    op.execute("ALTER TABLE teachers DROP COLUMN IF EXISTS grade")
