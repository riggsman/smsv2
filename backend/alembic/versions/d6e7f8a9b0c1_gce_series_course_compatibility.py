"""Repair GCE series-course compatibility

Revision ID: d6e7f8a9b0c1
Revises: c5d6e7f8a9b0
Create Date: 2026-11-18
"""

from alembic import op

revision = "d6e7f8a9b0c1"
down_revision = "c5d6e7f8a9b0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        DELETE FROM gce_series_courses
        USING gce_series, gce_courses
        WHERE gce_series.id = gce_series_courses.series_id
          AND gce_courses.id = gce_series_courses.course_id
          AND (
                (gce_courses.board_code = '0775'
                 AND gce_series.code NOT IN ('S6', 'S8'))
             OR (gce_series.code LIKE 'A%'
                 AND gce_courses.board_code IN
                     ('0710', '0715', '0755', '0775', '0780', '0795', '0796'))
             OR (gce_series.code IN ('A1', 'A2', 'A3', 'A5')
                 AND gce_courses.board_code IN ('0765', '0770'))
             OR (gce_series.code LIKE 'S%'
                 AND gce_courses.board_code IN
                     ('0725', '0735', '0745', '0746', '0750', '0760', '0790'))
             OR (gce_courses.exam_level <> 'A_LEVEL')
          )
        """
    )


def downgrade() -> None:
    pass
