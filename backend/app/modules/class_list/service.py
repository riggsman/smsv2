"""Load one class and stream and build its class list on the fly."""

import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.branding.storage import logo_for_school
from app.db.models.academic_structure import Class, Stream
from app.db.models.enrollment import Enrollment
from app.db.models.identity import School, Student, Teacher, User
from app.db.models.teachers import FormMaster
from app.modules.access.academic_year import read_school_academic_year, read_school_academic_years
from app.modules.class_list.workbook import (
    build_class_list,
    gender_label,
    student_full_name,
)

_YEAR = re.compile(r"^\d{4}-\d{4}$")


def _filename(class_name: str, stream_name: str) -> str:
    raw = f"{class_name}-{stream_name}".strip("-")
    cleaned = "".join(character if character.isalnum() or character in "-_" else "-" for character in raw)
    collapsed = "-".join(part for part in cleaned.split("-") if part)
    return f"class-list-{collapsed or 'class'}.xlsx"


async def generate_class_list(
    db: AsyncSession,
    school_id: int,
    class_id: int,
    stream_id: int,
    academic_year: str | None = None,
) -> tuple[bytes, str, str]:
    """Return workbook bytes, a download name, and the year that was printed."""
    year = (academic_year or "").strip()
    if not year:
        year = await read_school_academic_year(db, school_id) or ""
    if not year:
        stored_years = await read_school_academic_years(db, school_id)
        year = stored_years[0] if stored_years else ""
    if not year or not _YEAR.fullmatch(year):
        raise HTTPException(
            status_code=422,
            detail="Set the academic year for this institution before generating a class list",
        )

    school = await db.get(School, school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    school_class = await db.scalar(
        select(Class).where(Class.id == class_id, Class.school_id == school_id)
    )
    if school_class is None:
        raise HTTPException(status_code=404, detail="Class not found")
    stream = await db.scalar(
        select(Stream).where(Stream.id == stream_id, Stream.school_id == school_id)
    )
    if stream is None:
        raise HTTPException(status_code=404, detail="Stream not found")

    rows = (
        await db.execute(
            select(Student)
            .join(Enrollment, Enrollment.student_id == Student.id)
            .where(
                Enrollment.school_id == school_id,
                Enrollment.class_id == class_id,
                Enrollment.stream_id == stream_id,
                Enrollment.academic_year == year,
                Enrollment.status == "ACTIVE",
                Student.school_id == school_id,
            )
            .order_by(Student.name.asc(), Student.id.asc())
        )
    ).scalars().all()
    students = [(student_full_name(student), gender_label(student.gender)) for student in rows]

    teacher_name = await db.scalar(
        select(User.name)
        .join(Teacher, Teacher.user_id == User.id)
        .join(FormMaster, FormMaster.teacher_id == Teacher.id)
        .where(
            FormMaster.school_id == school_id,
            FormMaster.class_id == class_id,
            FormMaster.stream_id == stream_id,
            FormMaster.academic_year == year,
        )
    )

    content = build_class_list(
        school_name=school.name or "",
        logo=await logo_for_school(db, school),
        class_name=school_class.name or "",
        stream_name=stream.name or "",
        academic_year=year,
        teacher_name=teacher_name,
        students=students,
    )
    return content, _filename(school_class.name or "", stream.name or ""), year
