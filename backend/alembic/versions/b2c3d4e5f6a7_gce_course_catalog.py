"""Cameroon GCE Board curriculum catalog and school imports

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-11-18
"""

import sqlalchemy as sa

from alembic import op

revision = "b2c3d4e5f6a7"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


COURSES = [
    ("0505", "O_LEVEL", "Accounting", "NEUTRAL", False, False),
    ("0510", "O_LEVEL", "Biology", "SCIENCE", False, False),
    ("0515", "O_LEVEL", "Chemistry", "SCIENCE", False, False),
    ("0520", "O_LEVEL", "Commerce", "ARTS", False, False),
    ("0525", "O_LEVEL", "Economics", "NEUTRAL", False, False),
    ("0530", "O_LEVEL", "English Language", "COMPULSORY", True, False),
    ("0535", "O_LEVEL", "Literature in English", "ARTS", False, False),
    ("0540", "O_LEVEL", "Food and Nutrition", "NEUTRAL", False, True),
    ("0545", "O_LEVEL", "French", "COMPULSORY", True, False),
    ("0546", "O_LEVEL", "Special Bilingual Education French", "COMPULSORY", False, True),
    ("0550", "O_LEVEL", "Geography", "NEUTRAL", False, False),
    ("0555", "O_LEVEL", "Geology", "SCIENCE", False, False),
    ("0560", "O_LEVEL", "History", "ARTS", False, False),
    ("0562", "O_LEVEL", "Citizenship Education", "NEUTRAL", False, False),
    ("0565", "O_LEVEL", "Human Biology", "SCIENCE", False, False),
    ("0570", "O_LEVEL", "Mathematics", "COMPULSORY", True, False),
    ("0575", "O_LEVEL", "Additional Mathematics", "SCIENCE", False, False),
    ("0580", "O_LEVEL", "Physics", "SCIENCE", False, False),
    ("0585", "O_LEVEL", "Religious Studies", "NEUTRAL", False, False),
    ("0590", "O_LEVEL", "Logic", "ARTS", False, False),
    ("0595", "O_LEVEL", "Computer Science", "SCIENCE", False, True),
    ("0705", "A_LEVEL", "Accounting", "NEUTRAL", False, False),
    ("0710", "A_LEVEL", "Biology", "SCIENCE", False, True),
    ("0715", "A_LEVEL", "Chemistry", "SCIENCE", False, True),
    ("0725", "A_LEVEL", "Economics", "ARTS", False, False),
    ("0730", "A_LEVEL", "English Language", "NEUTRAL", False, False),
    ("0735", "A_LEVEL", "Literature in English", "ARTS", False, False),
    ("0740", "A_LEVEL", "Food Science and Nutrition", "NEUTRAL", False, True),
    ("0745", "A_LEVEL", "French", "ARTS", False, False),
    ("0746", "A_LEVEL", "Special Bilingual Education French", "ARTS", False, False),
    ("0750", "A_LEVEL", "Geography", "ARTS", False, False),
    ("0755", "A_LEVEL", "Geology", "SCIENCE", False, True),
    ("0760", "A_LEVEL", "History", "ARTS", False, False),
    ("0765", "A_LEVEL", "Pure Mathematics With Mechanics", "SCIENCE", False, False),
    ("0770", "A_LEVEL", "Pure Mathematics With Statistics", "SCIENCE", False, False),
    ("0775", "A_LEVEL", "Further Mathematics", "SCIENCE", False, False),
    ("0780", "A_LEVEL", "Physics", "SCIENCE", False, True),
    ("0785", "A_LEVEL", "Religious Studies", "NEUTRAL", False, False),
    ("0790", "A_LEVEL", "Philosophy", "ARTS", False, False),
    ("0795", "A_LEVEL", "Computer Science", "SCIENCE", False, True),
    ("0796", "A_LEVEL", "Information and Communication Technology", "SCIENCE", False, True),
]

SERIES = [
    ("A1", "Upper Sixth A1 - Literature, History, French", "ARTS", "A_LEVEL", "GCE_BOARD", False),
    ("A2", "Upper Sixth A2 - History, Geography, Economics", "ARTS", "A_LEVEL", "GCE_BOARD", False),
    ("A3", "Upper Sixth A3 - Literature, Economics, History", "ARTS", "A_LEVEL", "GCE_BOARD", False),
    ("A4", "Upper Sixth A4 - Economics, Geography, Pure Mathematics", "ARTS", "A_LEVEL", "GCE_BOARD", False),
    ("A5", "Upper Sixth A5 - History, Literature, Philosophy", "ARTS", "A_LEVEL", "GCE_BOARD", False),
    ("S1", "Upper Sixth S1 - Chemistry, Physics, Pure Mathematics", "SCIENCE", "A_LEVEL", "GCE_BOARD", False),
    ("S2", "Upper Sixth S2 - Chemistry, Physics, Biology", "SCIENCE", "A_LEVEL", "GCE_BOARD", False),
    ("S3", "Upper Sixth S3 - Biology, Chemistry, Pure Mathematics", "SCIENCE", "A_LEVEL", "GCE_BOARD", False),
    ("S4", "Upper Sixth S4 - Biology, Chemistry, Geology", "SCIENCE", "A_LEVEL", "GCE_BOARD", False),
    ("S5", "Upper Sixth S5 - Chemistry, Computer Science, Mathematics", "SCIENCE", "A_LEVEL", "GCE_BOARD", False),
    ("S6", "Upper Sixth S6 - Chemistry, Physics, Mathematics, Further Mathematics", "SCIENCE", "A_LEVEL", "GCE_BOARD", False),
    ("S7", "Upper Sixth S7 - Chemistry, Biology, Physics, Mathematics", "SCIENCE", "A_LEVEL", "GCE_BOARD", False),
    ("S8", "Upper Sixth S8 - Chemistry, Biology, Physics, Mathematics, Further Mathematics", "SCIENCE", "A_LEVEL", "GCE_BOARD", False),
    ("C", "Series C - Mathematics, Physics, Chemistry", "SCIENCE", "A_LEVEL", "CAMEROON_SECONDARY", True),
    ("D", "Series D - Mathematics, Biology, Chemistry", "SCIENCE", "A_LEVEL", "CAMEROON_SECONDARY", True),
]

SERIES_COURSES = [
    ("A1", "0735", "CORE", None),
    ("A1", "0760", "CORE", None),
    ("A1", "0745", "CORE", None),
    ("A2", "0760", "CORE", None),
    ("A2", "0750", "CORE", None),
    ("A2", "0725", "CORE", None),
    ("A3", "0735", "CORE", None),
    ("A3", "0725", "CORE", None),
    ("A3", "0760", "CORE", None),
    ("A4", "0750", "CORE", None),
    ("A4", "0725", "CORE", None),
    ("A4", "0765", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("A4", "0770", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("A5", "0760", "CORE", None),
    ("A5", "0735", "CORE", None),
    ("A5", "0790", "CORE", None),
    ("S1", "0715", "CORE", None),
    ("S1", "0780", "CORE", None),
    ("S1", "0765", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S1", "0770", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S2", "0715", "CORE", None),
    ("S2", "0780", "CORE", None),
    ("S2", "0710", "CORE", None),
    ("S3", "0710", "CORE", None),
    ("S3", "0715", "CORE", None),
    ("S3", "0765", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S3", "0770", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S4", "0710", "CORE", None),
    ("S4", "0715", "CORE", None),
    ("S4", "0755", "CORE", None),
    ("S5", "0715", "CORE", None),
    ("S5", "0795", "CORE", None),
    ("S5", "0765", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S5", "0770", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S6", "0715", "CORE", None),
    ("S6", "0780", "CORE", None),
    ("S6", "0775", "CORE", None),
    ("S6", "0765", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S6", "0770", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S7", "0715", "CORE", None),
    ("S7", "0710", "CORE", None),
    ("S7", "0780", "CORE", None),
    ("S7", "0765", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S7", "0770", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S8", "0715", "CORE", None),
    ("S8", "0710", "CORE", None),
    ("S8", "0780", "CORE", None),
    ("S8", "0775", "CORE", None),
    ("S8", "0765", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("S8", "0770", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("C", "0765", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("C", "0770", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("C", "0780", "CORE", None),
    ("C", "0715", "CORE", None),
    ("D", "0765", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("D", "0770", "ALTERNATIVE", "PURE_MATHEMATICS"),
    ("D", "0710", "CORE", None),
    ("D", "0715", "CORE", None),
]


def _inspector():
    return sa.inspect(op.get_bind())


def upgrade() -> None:
    tables = set(_inspector().get_table_names())

    if "gce_courses" not in tables:
        op.create_table(
            "gce_courses",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("board_code", sa.String(10), nullable=False),
            sa.Column("exam_level", sa.String(20), nullable=False),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("category", sa.String(30), nullable=False),
            sa.Column("is_compulsory", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("has_practical", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("board_code", name="gce_courses_board_code_unique"),
        )
        op.create_index("idx_gce_courses_exam_level", "gce_courses", ["exam_level"], unique=False)

    if "gce_series" not in tables:
        op.create_table(
            "gce_series",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("code", sa.String(10), nullable=False),
            sa.Column("label", sa.String(120), nullable=False),
            sa.Column("track", sa.String(30), nullable=False),
            sa.Column("exam_level", sa.String(20), nullable=False),
            sa.Column("source", sa.String(50), nullable=False, server_default="GCE_BOARD"),
            sa.Column("legacy", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("code", name="gce_series_code_unique"),
        )
        op.create_index("idx_gce_series_track", "gce_series", ["track"], unique=False)

    if "gce_series_courses" not in tables:
        op.create_table(
            "gce_series_courses",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("series_id", sa.Integer(), sa.ForeignKey("gce_series.id", ondelete="CASCADE"), nullable=False),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("gce_courses.id", ondelete="CASCADE"), nullable=False),
            sa.Column("requirement_type", sa.String(20), nullable=False, server_default="CORE"),
            sa.Column("choice_group", sa.String(50), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("series_id", "course_id", name="gce_series_courses_unique"),
        )
        op.create_index("idx_gce_series_courses_series_id", "gce_series_courses", ["series_id"], unique=False)

    if "school_curriculum_courses" not in tables:
        op.create_table(
            "school_curriculum_courses",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
            sa.Column("gce_course_id", sa.Integer(), sa.ForeignKey("gce_courses.id", ondelete="CASCADE"), nullable=False),
            sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("school_id", "gce_course_id", name="school_curriculum_courses_gce_unique"),
            sa.UniqueConstraint("school_id", "subject_id", name="school_curriculum_courses_subject_unique"),
        )
        op.create_index(
            "idx_school_curriculum_courses_school_id",
            "school_curriculum_courses",
            ["school_id"],
            unique=False,
        )

    if "school_curriculum_series" not in tables:
        op.create_table(
            "school_curriculum_series",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
            sa.Column("gce_series_id", sa.Integer(), sa.ForeignKey("gce_series.id", ondelete="CASCADE"), nullable=False),
            sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("school_id", "gce_series_id", name="school_curriculum_series_unique"),
        )
        op.create_index(
            "idx_school_curriculum_series_school_id",
            "school_curriculum_series",
            ["school_id"],
            unique=False,
        )

    course_table = sa.table(
        "gce_courses",
        sa.column("board_code", sa.String(10)),
        sa.column("exam_level", sa.String(20)),
        sa.column("name", sa.String(120)),
        sa.column("category", sa.String(30)),
        sa.column("is_compulsory", sa.Boolean()),
        sa.column("has_practical", sa.Boolean()),
    )
    existing_courses = {
        row[0]
        for row in op.get_bind().execute(sa.text("SELECT board_code FROM gce_courses")).fetchall()
    }
    missing_courses = [
        {
            "board_code": board_code,
            "exam_level": exam_level,
            "name": name,
            "category": category,
            "is_compulsory": is_compulsory,
            "has_practical": has_practical,
        }
        for board_code, exam_level, name, category, is_compulsory, has_practical in COURSES
        if board_code not in existing_courses
    ]
    if missing_courses:
        op.bulk_insert(course_table, missing_courses)

    series_table = sa.table(
        "gce_series",
        sa.column("code", sa.String(10)),
        sa.column("label", sa.String(120)),
        sa.column("track", sa.String(30)),
        sa.column("exam_level", sa.String(20)),
        sa.column("source", sa.String(50)),
        sa.column("legacy", sa.Boolean()),
    )
    existing_series = {
        row[0] for row in op.get_bind().execute(sa.text("SELECT code FROM gce_series")).fetchall()
    }
    missing_series = [
        {
            "code": code,
            "label": label,
            "track": track,
            "exam_level": exam_level,
            "source": source,
            "legacy": legacy,
        }
        for code, label, track, exam_level, source, legacy in SERIES
        if code not in existing_series
    ]
    if missing_series:
        op.bulk_insert(series_table, missing_series)

    for series_code, course_code, requirement_type, choice_group in SERIES_COURSES:
        statement = sa.text(
            """
            INSERT INTO gce_series_courses (series_id, course_id, requirement_type, choice_group)
            SELECT s.id, c.id, :requirement_type, :choice_group
            FROM gce_series s
            CROSS JOIN gce_courses c
            WHERE s.code = :series_code
              AND c.board_code = :course_code
              AND NOT EXISTS (
                  SELECT 1 FROM gce_series_courses sc
                  WHERE sc.series_id = s.id AND sc.course_id = c.id
              )
            """
        ).bindparams(
            series_code=series_code,
            course_code=course_code,
            requirement_type=requirement_type,
            choice_group=choice_group,
        )
        op.execute(statement)


def downgrade() -> None:
    op.drop_index("idx_school_curriculum_series_school_id", table_name="school_curriculum_series")
    op.drop_table("school_curriculum_series")
    op.drop_index("idx_school_curriculum_courses_school_id", table_name="school_curriculum_courses")
    op.drop_table("school_curriculum_courses")
    op.drop_index("idx_gce_series_courses_series_id", table_name="gce_series_courses")
    op.drop_table("gce_series_courses")
    op.drop_index("idx_gce_series_track", table_name="gce_series")
    op.drop_table("gce_series")
    op.drop_index("idx_gce_courses_exam_level", table_name="gce_courses")
    op.drop_table("gce_courses")
