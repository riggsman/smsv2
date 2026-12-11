"""Backfill institution types from unambiguous class levels

Revision ID: d1e4f5a6b7c8
Revises: c9d3e4f5a6b7
Create Date: 2026-11-15
"""

from alembic import op

revision = "d1e4f5a6b7c8"
down_revision = "c9d3e4f5a6b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        WITH school_levels AS (
            SELECT
                school_id,
                count(DISTINCT level) AS level_count,
                bool_or(level = 'PRIMARY') AS has_primary,
                bool_or(level = 'SECONDARY') AS has_secondary,
                bool_or(level = 'UNIVERSITY') AS has_university
            FROM classes
            GROUP BY school_id
        )
        UPDATE schools AS school
        SET institution_type_id = institution_type.id
        FROM school_levels
        JOIN institution_types AS institution_type
            ON institution_type.code = CASE
                WHEN school_levels.level_count = 1 AND school_levels.has_primary
                    THEN 'PRIMARY'
                WHEN school_levels.level_count = 1 AND school_levels.has_secondary
                    THEN 'SECONDARY'
                WHEN school_levels.level_count = 1 AND school_levels.has_university
                    THEN 'HIGHER_EDUCATION'
            END
        WHERE school.id = school_levels.school_id
          AND school.institution_type_id IS NULL
          AND school_levels.level_count = 1
        """
    )


def downgrade() -> None:
    # Data-only backfill; no safe inverse is possible without losing assignments.
    pass
