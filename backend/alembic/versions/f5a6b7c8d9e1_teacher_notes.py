"""Class notes and the tenant-gated teacher_notes feature

Revision ID: f5a6b7c8d9e1
Revises: e4f5a6b7c8d9
Create Date: 2026-12-11
"""

import sqlalchemy as sa
from alembic import op

revision = "f5a6b7c8d9e1"
down_revision = "e4f5a6b7c8d9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "class_notes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("class_id", sa.Integer(), sa.ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("stream_id", sa.Integer(), sa.ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("academic_year", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("idx_class_notes_school_id", "class_notes", ["school_id"])
    op.create_index(
        "idx_class_notes_placement",
        "class_notes",
        ["school_id", "class_id", "stream_id", "academic_year"],
    )
    op.create_index("idx_class_notes_teacher", "class_notes", ["teacher_id"])

    bind = op.get_bind()
    bind.execute(
        sa.text(
            """
            INSERT INTO features
                (module_id, parent_feature_id, code, name, description,
                 capability_type, manifest_version, configuration_metadata, status)
            SELECT
                module.id,
                parent.id,
                'teacher_notes',
                'Class notes',
                'Teachers upload notes that students in the same class can download. University institutions have this enabled by default. Every other institution stays off until a platform administrator enables it.',
                'FEATURE',
                '1.0.0',
                CAST(:metadata AS json),
                'ACTIVE'
            FROM modules AS module
            JOIN features AS parent ON parent.code = 'academic_management'
            WHERE module.code = 'academic_management'
              AND NOT EXISTS (SELECT 1 FROM features WHERE code = 'teacher_notes')
            """
        ),
        {"metadata": '{"institution_default": "university"}'},
    )
    bind.execute(
        sa.text(
            """
            INSERT INTO platform_feature_policies
                (feature_id, global_mode, default_tenant_enabled, allow_tenant_toggle, restriction_reason)
            SELECT
                id,
                'AVAILABLE',
                false,
                false,
                'University institutions are enabled by default. Secondary and other institutions require a platform administrator to enable class notes for that school.'
            FROM features
            WHERE code = 'teacher_notes'
              AND NOT EXISTS (
                  SELECT 1 FROM platform_feature_policies
                  WHERE feature_id = features.id
              )
            """
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text(
            """
            DELETE FROM platform_feature_policies
            WHERE feature_id IN (SELECT id FROM features WHERE code = 'teacher_notes')
            """
        )
    )
    bind.execute(sa.text("DELETE FROM features WHERE code = 'teacher_notes'"))
    op.drop_index("idx_class_notes_teacher", table_name="class_notes")
    op.drop_index("idx_class_notes_placement", table_name="class_notes")
    op.drop_index("idx_class_notes_school_id", table_name="class_notes")
    op.drop_table("class_notes")
