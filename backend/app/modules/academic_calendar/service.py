"""Academic calendar validation, inheritance and persistence helpers."""

import re
from datetime import date
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.academic_calendar import AcademicCalendar
from app.db.models.identity import InstitutionType, School
from app.modules.access.service import record_authorization_audit
from app.schemas.academic_calendar import (
    AcademicCalendarPayload,
    AcademicCalendarResponse,
    EffectiveAcademicCalendarResponse,
    InstitutionAcademicCalendarListResponse,
)

ACADEMIC_YEAR_PATTERN = re.compile(r"^(\d{4})-(\d{4})$")
PERIOD_FIELDS = (
    ("term_1", "Term 1"),
    ("term_2", "Term 2"),
    ("term_3", "Term 3"),
)
SEMESTER_FIELDS = (
    ("semester_1", "Semester 1"),
    ("semester_2", "Semester 2"),
)


def normalize_academic_year(value: str) -> str:
    normalized = value.strip()
    match = ACADEMIC_YEAR_PATTERN.fullmatch(normalized)
    if match is None:
        raise ValueError("academic year must use YYYY-YYYY format")
    start, end = (int(part) for part in match.groups())
    if end != start + 1:
        raise ValueError("academic year must contain consecutive years")
    return normalized


def period_type_for(institution_type_code: Optional[str]) -> str:
    code = (institution_type_code or "").strip().upper().replace("-", "_").replace(" ", "_")
    return "SEMESTER" if code in {"HIGHER_EDUCATION", "UNIVERSITY"} else "TERM"


def _field(payload: AcademicCalendarPayload, prefix: str, suffix: str) -> Optional[date]:
    return getattr(payload, f"{prefix}_{suffix}", None)


def _validate_periods(
    payload: AcademicCalendarPayload,
    prefixes: tuple[tuple[str, str], ...],
    year_start: date,
    year_end: date,
) -> None:
    present: dict[str, tuple[str, date, date]] = {}
    for prefix, label in prefixes:
        start = _field(payload, prefix, "start_date")
        end = _field(payload, prefix, "end_date")
        if (start is None) != (end is None):
            raise ValueError(f"{label} requires both start and end dates")
        if start is None or end is None:
            continue
        if start > end:
            raise ValueError(f"{label} start date must be on or before its end date")
        if start < year_start or end > year_end:
            raise ValueError(f"{label} dates must fall inside the academic year")
        present[prefix] = (label, start, end)

    for index, (prefix, label) in enumerate(prefixes):
        if prefix not in present:
            continue
        missing_prior = next(
            (
                prior_label
                for prior_prefix, prior_label in prefixes[:index]
                if prior_prefix not in present
            ),
            None,
        )
        if missing_prior is not None:
            raise ValueError(f"{label} requires {missing_prior}")

    ordered = [
        present[prefix] for prefix, _ in prefixes if prefix in present
    ]
    for index in range(1, len(ordered)):
        previous_label, _, previous_end = ordered[index - 1]
        label, start, _ = ordered[index]
        if start <= previous_end:
            raise ValueError(f"{label} must start after {previous_label} ends")


def validate_calendar_payload(
    payload: AcademicCalendarPayload, academic_year: str
) -> None:
    normalize_academic_year(academic_year)
    start = payload.academic_year_start_date
    end = payload.academic_year_end_date
    if start >= end:
        raise ValueError("academic year end date must be after its start date")

    _validate_periods(payload, PERIOD_FIELDS, start, end)
    _validate_periods(payload, SEMESTER_FIELDS, start, end)


def calendar_values(calendar: AcademicCalendar) -> dict[str, Any]:
    return {
        "academic_year_start_date": calendar.academic_year_start_date.isoformat(),
        "academic_year_end_date": calendar.academic_year_end_date.isoformat(),
        "term_1_start_date": (
            calendar.term_1_start_date.isoformat() if calendar.term_1_start_date else None
        ),
        "term_1_end_date": (
            calendar.term_1_end_date.isoformat() if calendar.term_1_end_date else None
        ),
        "term_2_start_date": (
            calendar.term_2_start_date.isoformat() if calendar.term_2_start_date else None
        ),
        "term_2_end_date": (
            calendar.term_2_end_date.isoformat() if calendar.term_2_end_date else None
        ),
        "term_3_start_date": (
            calendar.term_3_start_date.isoformat() if calendar.term_3_start_date else None
        ),
        "term_3_end_date": (
            calendar.term_3_end_date.isoformat() if calendar.term_3_end_date else None
        ),
        "semester_1_start_date": (
            calendar.semester_1_start_date.isoformat()
            if calendar.semester_1_start_date
            else None
        ),
        "semester_1_end_date": (
            calendar.semester_1_end_date.isoformat()
            if calendar.semester_1_end_date
            else None
        ),
        "semester_2_start_date": (
            calendar.semester_2_start_date.isoformat()
            if calendar.semester_2_start_date
            else None
        ),
        "semester_2_end_date": (
            calendar.semester_2_end_date.isoformat()
            if calendar.semester_2_end_date
            else None
        ),
    }


def serialize(calendar: Optional[AcademicCalendar]) -> Optional[AcademicCalendarResponse]:
    if calendar is None:
        return None
    return AcademicCalendarResponse.model_validate(calendar)


async def list_platform_calendars(db: AsyncSession) -> list[AcademicCalendar]:
    result = await db.execute(
        select(AcademicCalendar)
        .where(AcademicCalendar.school_id.is_(None))
        .order_by(AcademicCalendar.academic_year.desc())
    )
    return list(result.scalars().all())


async def get_platform_calendar(
    db: AsyncSession, academic_year: str
) -> Optional[AcademicCalendar]:
    return await db.scalar(
        select(AcademicCalendar).where(
            AcademicCalendar.school_id.is_(None),
            AcademicCalendar.academic_year == academic_year,
        )
    )


async def upsert_platform_calendar(
    db: AsyncSession,
    academic_year: str,
    payload: AcademicCalendarPayload,
    actor_id: int,
) -> AcademicCalendar:
    validate_calendar_payload(payload, academic_year)
    calendar = await get_platform_calendar(db, academic_year)
    previous = calendar_values(calendar) if calendar is not None else None

    if calendar is None:
        calendar = AcademicCalendar(
            school_id=None,
            academic_year=academic_year,
            created_by=actor_id,
        )
        db.add(calendar)

    for key, value in payload.model_dump().items():
        setattr(calendar, key, value)
    calendar.updated_by = actor_id

    await record_authorization_audit(
        db,
        actor_id=actor_id,
        action="platform.academic_calendar.upsert",
        entity_type="academic_calendar",
        entity_id=academic_year,
        school_id=None,
        previous_value=previous,
        new_value=payload.model_dump(mode="json"),
    )
    await db.commit()
    await db.refresh(calendar)
    return calendar


async def delete_platform_calendar(
    db: AsyncSession, academic_year: str, actor_id: int
) -> None:
    calendar = await get_platform_calendar(db, academic_year)
    if calendar is None:
        return
    previous = calendar_values(calendar)
    await db.delete(calendar)
    await record_authorization_audit(
        db,
        actor_id=actor_id,
        action="platform.academic_calendar.delete",
        entity_type="academic_calendar",
        entity_id=academic_year,
        school_id=None,
        previous_value=previous,
    )
    await db.commit()


async def get_institution_type_code(db: AsyncSession, school_id: int) -> Optional[str]:
    school = await db.get(School, school_id)
    if school is None or school.institution_type_id is None:
        return None
    institution_type = await db.get(InstitutionType, school.institution_type_id)
    return institution_type.code if institution_type is not None else None


async def get_institution_override(
    db: AsyncSession, school_id: int, academic_year: str
) -> Optional[AcademicCalendar]:
    return await db.scalar(
        select(AcademicCalendar).where(
            AcademicCalendar.school_id == school_id,
            AcademicCalendar.academic_year == academic_year,
        )
    )


async def list_institution_overrides(
    db: AsyncSession, school_id: int
) -> list[AcademicCalendar]:
    result = await db.execute(
        select(AcademicCalendar)
        .where(AcademicCalendar.school_id == school_id)
        .order_by(AcademicCalendar.academic_year.desc())
    )
    return list(result.scalars().all())


def build_effective(
    academic_year: str,
    period_type: str,
    platform: Optional[AcademicCalendar],
    override: Optional[AcademicCalendar],
) -> EffectiveAcademicCalendarResponse:
    effective = override or platform
    return EffectiveAcademicCalendarResponse(
        academic_year=academic_year,
        source="INSTITUTION" if override is not None else "PLATFORM" if platform is not None else "NONE",
        has_override=override is not None,
        period_type=period_type,
        effective=serialize(effective),
        platform=serialize(platform),
        override=serialize(override),
    )


PERIOD_COUNTS = {"TERM": 3, "SEMESTER": 2}


def resolve_active_period(
    calendars: list[EffectiveAcademicCalendarResponse],
    today: date | None = None,
    academic_year: str | None = None,
) -> dict | None:
    if not calendars:
        return None
    current = today or date.today()

    candidates = [item for item in calendars if academic_year is None or item.academic_year == academic_year]
    if not candidates:
        return None

    current_year_items = [
        item
        for item in candidates
        if item.effective is not None
        and item.effective.academic_year_start_date <= current <= item.effective.academic_year_end_date
    ]
    selected = (
        max(current_year_items, key=lambda item: item.effective.academic_year_start_date)
        if current_year_items
        else candidates[0]
    )

    period_type = selected.period_type
    prefix = "term" if period_type == "TERM" else "semester"
    label = "Term" if period_type == "TERM" else "Semester"
    max_number = PERIOD_COUNTS.get(period_type, 3)
    periods = []
    for number in range(1, max_number + 1):
        start = getattr(selected.effective, f"{prefix}_{number}_start_date", None) if selected.effective else None
        end = getattr(selected.effective, f"{prefix}_{number}_end_date", None) if selected.effective else None
        periods.append(
            {
                "value": number,
                "label": f"{label} {number}",
                "start_date": start.isoformat() if start else None,
                "end_date": end.isoformat() if end else None,
                "is_active": bool(start and end and start <= current <= end),
            }
        )

    active_index = next((index for index, period in enumerate(periods) if period["is_active"]), None)
    if active_index is None and periods:
        before_first = periods[0]["start_date"] and current.isoformat() < periods[0]["start_date"]
        after_last = periods[-1]["end_date"] and current.isoformat() > periods[-1]["end_date"]
        active_index = -1 if after_last else 0 if before_first else 0

    active_period = periods[active_index] if active_index is not None and periods else None
    return {
        "academic_year": selected.academic_year,
        "period_type": period_type,
        "term": active_period["value"] if active_period else None,
        "period_label": active_period["label"] if active_period else None,
        "is_active": bool(active_period and active_period["is_active"]),
        "periods": periods,
    }


class ReportPeriodError(ValueError):
    """Raised when an academic period cannot be resolved for report generation."""


def resolve_period_dates(
    effective: Optional[AcademicCalendarResponse],
    period_type: str,
    period_number: int,
) -> tuple[date, date]:
    """Return (start, end) for a term or semester number from an effective calendar."""
    if effective is None:
        raise ReportPeriodError("No academic calendar is configured for this academic year")
    max_number = PERIOD_COUNTS.get(period_type)
    if max_number is None or not 1 <= period_number <= max_number:
        raise ReportPeriodError(
            f"{period_type.lower()} number must be between 1 and {max_number} for this institution"
        )
    prefix = "term" if period_type == "TERM" else "semester"
    start = getattr(effective, f"{prefix}_{period_number}_start_date")
    end = getattr(effective, f"{prefix}_{period_number}_end_date")
    if start is None or end is None:
        label = "Term" if period_type == "TERM" else "Semester"
        raise ReportPeriodError(f"{label} {period_number} dates are not configured for this academic year")
    return start, end


async def resolve_report_period(
    db: AsyncSession, school_id: int, academic_year: str, period_number: int
) -> tuple[str, date, date]:
    """Resolve (period_type, start, end) for a report card; raises ReportPeriodError."""
    calendar = await get_effective_calendar(db, school_id, academic_year)
    start, end = resolve_period_dates(
        calendar.effective, calendar.period_type, period_number
    )
    return calendar.period_type, start, end


async def get_effective_calendar(
    db: AsyncSession, school_id: int, academic_year: str
) -> EffectiveAcademicCalendarResponse:
    institution_type_code = await get_institution_type_code(db, school_id)
    period_type = period_type_for(institution_type_code)
    platform = await get_platform_calendar(db, academic_year)
    override = await get_institution_override(db, school_id, academic_year)
    return build_effective(academic_year, period_type, platform, override)


async def list_effective_calendars(
    db: AsyncSession, school_id: int
) -> InstitutionAcademicCalendarListResponse:
    institution_type_code = await get_institution_type_code(db, school_id)
    period_type = period_type_for(institution_type_code)
    platform_calendars = await list_platform_calendars(db)
    overrides = await list_institution_overrides(db, school_id)
    platform_by_year = {calendar.academic_year: calendar for calendar in platform_calendars}
    override_by_year = {calendar.academic_year: calendar for calendar in overrides}
    years = sorted(
        set(platform_by_year) | set(override_by_year),
        reverse=True,
    )
    return InstitutionAcademicCalendarListResponse(
        institution_type_code=institution_type_code,
        period_type=period_type,
        items=[
            build_effective(
                academic_year,
                period_type,
                platform_by_year.get(academic_year),
                override_by_year.get(academic_year),
            )
            for academic_year in years
        ],
    )


async def upsert_institution_calendar(
    db: AsyncSession,
    school_id: int,
    academic_year: str,
    payload: AcademicCalendarPayload,
    actor_id: int,
) -> AcademicCalendar:
    validate_calendar_payload(payload, academic_year)
    calendar = await get_institution_override(db, school_id, academic_year)
    previous = calendar_values(calendar) if calendar is not None else None

    if calendar is None:
        calendar = AcademicCalendar(
            school_id=school_id,
            academic_year=academic_year,
            created_by=actor_id,
        )
        db.add(calendar)

    for key, value in payload.model_dump().items():
        setattr(calendar, key, value)
    calendar.updated_by = actor_id

    await record_authorization_audit(
        db,
        actor_id=actor_id,
        action="institution.academic_calendar.upsert",
        entity_type="academic_calendar",
        entity_id=academic_year,
        school_id=school_id,
        previous_value=previous,
        new_value=payload.model_dump(mode="json"),
    )
    from app.modules.access.academic_year import write_school_academic_year

    await write_school_academic_year(db, school_id, academic_year, actor_id)
    await db.commit()
    await db.refresh(calendar)
    return calendar


async def delete_institution_calendar(
    db: AsyncSession, school_id: int, academic_year: str, actor_id: int
) -> None:
    calendar = await get_institution_override(db, school_id, academic_year)
    if calendar is None:
        return
    previous = calendar_values(calendar)
    await db.delete(calendar)
    await record_authorization_audit(
        db,
        actor_id=actor_id,
        action="institution.academic_calendar.delete",
        entity_type="academic_calendar",
        entity_id=academic_year,
        school_id=school_id,
        previous_value=previous,
    )
    await db.commit()
