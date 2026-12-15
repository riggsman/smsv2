"""Coded admission numbers: institution codes, branches, academic units, year codes.

Also renumbers every existing student into the new format, in admission order.
The old number is kept in ``student_profiles.previous_registration_number``.

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-12-15
"""

import re
import string
import unicodedata
from collections import defaultdict
from datetime import datetime

import sqlalchemy as sa
from alembic import op

revision = "f2a3b4c5d6e7"
down_revision = "e1f2a3b4c5d6"
branch_labels = None
depends_on = None

# Kept in this file on purpose: a migration must not change when app code changes.
SYSTEM_UNITS = (
    ("ENG", "Engineering"),
    ("MKT", "Marketing"),
    ("BUS", "Business Administration"),
    ("ACC", "Accounting"),
    ("ECO", "Economics"),
    ("FIN", "Finance and Banking"),
    ("LAW", "Law"),
    ("MED", "Medicine"),
    ("NUR", "Nursing"),
    ("PHA", "Pharmacy"),
    ("HSC", "Health Sciences"),
    ("SCI", "Science"),
    ("CSC", "Computer Science"),
    ("ARC", "Architecture"),
    ("AGR", "Agriculture"),
    ("EDU", "Education"),
    ("ART", "Arts"),
    ("HUM", "Humanities"),
    ("SSC", "Social Sciences"),
    ("JMC", "Journalism and Mass Communication"),
    ("TOU", "Tourism and Hospitality"),
    ("GEN", "General Studies"),
)
_SKIP = {
    "a", "au", "aux", "and", "d", "de", "des", "du", "et", "l", "la", "le", "les",
    "of", "the", "en", "for", "pour", "sur",
}
_YEAR = re.compile(r"^\d{4}-\d{4}$")


def _letters(code, name):
    head = (code or "").split("-", 1)[0]
    letters = "".join(ch for ch in head.upper() if ch in string.ascii_uppercase)
    if not letters:
        ascii_name = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode()
        words = [w for w in re.split(r"[^A-Za-z]+", ascii_name) if w]
        letters = "".join(w[0] for w in words if w.lower() not in _SKIP).upper()
    return (letters or "SCH")[:5]


def _candidates(base):
    yield base
    for letter in string.ascii_uppercase:
        yield (base + letter)[:6]
    for first in string.ascii_uppercase:
        for second in string.ascii_uppercase:
            yield base[:4] + first + second


def _year_of(moment):
    start = moment.year if moment.month >= 9 else moment.year - 1
    return f"{start}-{start + 1}"


def _schema():
    op.create_table(
        "institution_codes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("code", sa.String(6), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "school_branches",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("code", sa.String(3), nullable=False),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("school_id", "code", name="school_branches_school_code_unique"),
        sa.UniqueConstraint("school_id", "name", name="school_branches_school_name_unique"),
    )
    op.create_index("idx_school_branches_school_id", "school_branches", ["school_id"])
    op.create_table(
        "academic_units",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("code", sa.String(4), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("school_id", "code", name="academic_units_school_code_unique"),
    )
    op.create_index(
        "academic_units_system_code_unique",
        "academic_units",
        ["code"],
        unique=True,
        postgresql_where=sa.text("school_id IS NULL"),
    )
    op.create_index("idx_academic_units_school_id", "academic_units", ["school_id"])
    op.create_table(
        "registration_sequences",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("school_id", sa.Integer(), sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False),
        sa.Column("branch_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("academic_year", sa.String(20), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_value", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "school_id", "branch_id", "academic_year", "unit_id",
            name="registration_sequences_scope_unique",
        ),
    )
    op.add_column("academic_calendars", sa.Column("year_code", sa.String(4), nullable=True))
    op.add_column("student_profiles", sa.Column("previous_registration_number", sa.String(50), nullable=True))
    op.add_column(
        "student_profiles",
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("school_branches.id", ondelete="SET NULL"), nullable=True),
    )
    op.add_column(
        "student_profiles",
        sa.Column("academic_unit_id", sa.Integer(), sa.ForeignKey("academic_units.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index(
        "idx_student_profiles_previous_registration_number",
        "student_profiles",
        ["previous_registration_number"],
    )


def _seed(bind):
    for code, name in SYSTEM_UNITS:
        bind.execute(
            sa.text(
                "INSERT INTO academic_units (school_id, name, code) VALUES (NULL, :name, :code) "
                "ON CONFLICT DO NOTHING"
            ),
            {"name": name, "code": code},
        )
    bind.execute(
        sa.text(
            "UPDATE academic_calendars SET year_code = substr(academic_year, 3, 2) "
            "WHERE year_code IS NULL AND academic_year ~ '^[0-9]{4}-[0-9]{4}$'"
        )
    )
    used = set()
    schools = bind.execute(sa.text("SELECT id, code, name FROM schools ORDER BY id")).all()
    for school_id, code, name in schools:
        for candidate in _candidates(_letters(code, name)):
            if candidate not in used:
                used.add(candidate)
                bind.execute(
                    sa.text("INSERT INTO institution_codes (school_id, code) VALUES (:s, :c)"),
                    {"s": school_id, "c": candidate},
                )
                break


def _renumber(bind):
    universities = {
        row[0]
        for row in bind.execute(
            sa.text(
                "SELECT s.id FROM schools s JOIN institution_types t ON t.id = s.institution_type_id "
                "WHERE upper(replace(replace(t.code, '-', '_'), ' ', '_')) IN ('HIGHER_EDUCATION', 'UNIVERSITY')"
            )
        )
    }
    prefixes = dict(bind.execute(sa.text("SELECT school_id, code FROM institution_codes")).all())
    current_years = dict(
        bind.execute(
            sa.text("SELECT school_id, value FROM institution_settings WHERE key = 'academic_year'")
        ).all()
    )
    year_codes = {}
    for school_id, year, code in bind.execute(
        sa.text("SELECT school_id, academic_year, year_code FROM academic_calendars WHERE year_code IS NOT NULL")
    ):
        if school_id is not None or (None, year) not in year_codes:
            year_codes[(school_id, year)] = code
    first_years = dict(
        bind.execute(
            sa.text(
                "SELECT student_id, min(academic_year) FROM enrollments "
                "WHERE academic_year ~ '^[0-9]{4}-[0-9]{4}$' GROUP BY student_id"
            )
        ).all()
    )
    profiles = bind.execute(
        sa.text(
            "SELECT id, school_id, student_id, registration_number, created_at "
            "FROM student_profiles ORDER BY school_id, created_at NULLS LAST, id"
        )
    ).all()
    if not profiles:
        return

    general_units = {}
    for school_id in sorted({p.school_id for p in profiles} & universities):
        unit_id = bind.execute(
            sa.text(
                "INSERT INTO academic_units (school_id, name, code) VALUES (:s, 'General Studies', 'GEN') "
                "ON CONFLICT (school_id, code) DO UPDATE SET name = academic_units.name RETURNING id"
            ),
            {"s": school_id},
        ).scalar_one()
        general_units[school_id] = unit_id

    counters = defaultdict(int)
    plan = []
    for profile_id, school_id, student_id, old_number, created_at in profiles:
        year = first_years.get(student_id)
        if not year:
            setting = (current_years.get(school_id) or "").strip()
            year = setting if _YEAR.fullmatch(setting) else _year_of(created_at or datetime.utcnow())
        digits = year_codes.get((school_id, year)) or year_codes.get((None, year)) or year[2:4]
        unit_id = general_units.get(school_id, 0)
        key = (school_id, year, unit_id)
        counters[key] += 1
        unit_code = "GEN" if unit_id else ""
        number = f"{prefixes[school_id]}{digits}{unit_code}{counters[key]:04d}"
        plan.append((profile_id, old_number, number, unit_id or None))

    # Free every number first so the per-school unique constraint never trips mid-way.
    bind.execute(
        sa.text(
            "UPDATE student_profiles SET previous_registration_number = registration_number, "
            "registration_number = 'TMP-' || id"
        )
    )
    for profile_id, _old, number, unit_id in plan:
        bind.execute(
            sa.text(
                "UPDATE student_profiles SET registration_number = :n, academic_unit_id = :u WHERE id = :i"
            ),
            {"n": number, "u": unit_id, "i": profile_id},
        )
    for (school_id, year, unit_id), last in counters.items():
        bind.execute(
            sa.text(
                "INSERT INTO registration_sequences (school_id, branch_id, academic_year, unit_id, last_value) "
                "VALUES (:s, 0, :y, :u, :v)"
            ),
            {"s": school_id, "y": year, "u": unit_id, "v": last},
        )


def upgrade() -> None:
    _schema()
    bind = op.get_bind()
    _seed(bind)
    _renumber(bind)


def downgrade() -> None:
    op.execute(
        "UPDATE student_profiles SET registration_number = previous_registration_number "
        "WHERE previous_registration_number IS NOT NULL"
    )
    op.drop_index("idx_student_profiles_previous_registration_number", table_name="student_profiles")
    op.drop_column("student_profiles", "academic_unit_id")
    op.drop_column("student_profiles", "branch_id")
    op.drop_column("student_profiles", "previous_registration_number")
    op.drop_column("academic_calendars", "year_code")
    op.drop_table("registration_sequences")
    op.drop_index("idx_academic_units_school_id", table_name="academic_units")
    op.drop_index("academic_units_system_code_unique", table_name="academic_units")
    op.drop_table("academic_units")
    op.drop_index("idx_school_branches_school_id", table_name="school_branches")
    op.drop_table("school_branches")
    op.drop_table("institution_codes")
