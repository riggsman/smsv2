"""The institution's current academic year, stored in institution settings."""

import re

from fastapi import HTTPException
from sqlalchemy import select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.academic_calendar import AcademicCalendar
from app.db.models.academic_structure import StreamAssignment
from app.db.models.academics import Assessment, ReportCard
from app.db.models.access import InstitutionSetting
from app.db.models.attendance import StudentAttendance, Timetable
from app.db.models.enrollment import Enrollment
from app.db.models.fees import FeeStructure, Invoice
from app.db.models.inventory import InventoryPurchase, OperationalExpense
from app.db.models.teachers import FormMaster, TeacherAssignment

ACADEMIC_YEAR_KEY = "academic_year"
_YEAR = re.compile(r"^\d{4}-\d{4}$")


def valid_academic_year(value: str | None) -> str | None:
    text = (value or "").strip()
    if not text:
        return None
    if _YEAR.fullmatch(text) is None:
        raise HTTPException(status_code=422, detail="Academic year must use YYYY-YYYY")
    return text


def _year_text(value) -> str | None:
    text = str(value or "").strip()
    return text if _YEAR.fullmatch(text) else None


def _compact_year(value) -> str | None:
    """Turn a key such as 2728 into 2027-2028."""
    text = str(value or "").strip()
    if not text.isdigit() or len(text) != 4:
        return None
    start, end = int(text[:2]), int(text[2:])
    if end != (start + 1) % 100:
        return None
    start_year = 2000 + start
    end_year = start_year + 1
    return f"{start_year}-{end_year}"


def discover_academic_year(settings: dict) -> str | None:
    """Find a year saved under its own key or as another setting's value."""
    for key, value in settings.items():
        if key in {ACADEMIC_YEAR_KEY, "current_academic_year"}:
            continue
        found = _year_text(value) or _year_text(key) or _compact_year(key)
        if found:
            return found
    return None


def normalize_settings(settings: dict) -> dict:
    """Keep one academic_year key and reject any other shape."""
    cleaned = dict(settings)
    present = ACADEMIC_YEAR_KEY in cleaned or "current_academic_year" in cleaned
    year = None
    if present:
        year = valid_academic_year(cleaned.get(ACADEMIC_YEAR_KEY) or cleaned.get("current_academic_year"))
    elif discovered := discover_academic_year(cleaned):
        year = discovered
    cleaned.pop("current_academic_year", None)
    if year:
        cleaned[ACADEMIC_YEAR_KEY] = year
    else:
        cleaned.pop(ACADEMIC_YEAR_KEY, None)
    return cleaned


async def write_school_academic_year(
    db: AsyncSession,
    school_id: int,
    academic_year: str,
    updated_by: int | None = None,
) -> str:
    """Store the institution's current academic year without touching other settings."""
    year = valid_academic_year(academic_year)
    if year is None:
        raise HTTPException(status_code=422, detail="Academic year must use YYYY-YYYY")
    row = await db.scalar(
        select(InstitutionSetting).where(
            InstitutionSetting.school_id == school_id,
            InstitutionSetting.key == ACADEMIC_YEAR_KEY,
        )
    )
    if row is None:
        db.add(
            InstitutionSetting(
                school_id=school_id,
                key=ACADEMIC_YEAR_KEY,
                value=year,
                updated_by=updated_by,
            )
        )
    else:
        row.value = year
        row.updated_by = updated_by
    await db.flush()
    return year


async def read_school_academic_year(db: AsyncSession, school_id: int) -> str | None:
    value = await db.scalar(
        select(InstitutionSetting.value).where(
            InstitutionSetting.school_id == school_id,
            InstitutionSetting.key == ACADEMIC_YEAR_KEY,
        )
    )
    text = (value or "").strip()
    return text if _YEAR.fullmatch(text) else None


def _year_column(column, *criteria):
    return select(column.label("academic_year")).where(column.is_not(None), *criteria)


async def read_school_academic_years(db: AsyncSession, school_id: int) -> list[str]:
    """Distinct YYYY-YYYY values stored for this school, newest first."""
    school = school_id
    sources = [
        _year_column(Enrollment.academic_year, Enrollment.school_id == school),
        _year_column(Invoice.academic_year, Invoice.school_id == school),
        _year_column(FeeStructure.academic_year, FeeStructure.school_id == school),
        _year_column(Assessment.academic_year, Assessment.school_id == school),
        _year_column(ReportCard.academic_year, ReportCard.school_id == school),
        _year_column(StudentAttendance.academic_year, StudentAttendance.school_id == school),
        _year_column(Timetable.academic_year, Timetable.school_id == school),
        _year_column(TeacherAssignment.academic_year, TeacherAssignment.school_id == school),
        _year_column(FormMaster.academic_year, FormMaster.school_id == school),
        _year_column(StreamAssignment.academic_year, StreamAssignment.school_id == school),
        _year_column(InventoryPurchase.academic_year, InventoryPurchase.school_id == school),
        _year_column(OperationalExpense.academic_year, OperationalExpense.school_id == school),
        _year_column(AcademicCalendar.academic_year, AcademicCalendar.school_id == school),
        select(InstitutionSetting.value.label("academic_year")).where(
            InstitutionSetting.school_id == school,
            InstitutionSetting.key == ACADEMIC_YEAR_KEY,
        ),
    ]
    result = await db.execute(union_all(*sources))
    found: list[str] = []
    seen: set[str] = set()
    for value, in result.all():
        text = (value or "").strip()
        if text in seen or _YEAR.fullmatch(text) is None:
            continue
        seen.add(text)
        found.append(text)
    found.sort(reverse=True)
    return found
