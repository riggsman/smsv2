"""Issue admission (matricule) numbers from codes stored in the database."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.academic_calendar import AcademicCalendar
from app.db.models.admission import StudentProfile
from app.db.models.identity import InstitutionType, School
from app.db.models.numbering import (
    AcademicUnit,
    InstitutionCode,
    RegistrationSequence,
    SchoolBranch,
)
from app.modules.access.academic_year import read_school_academic_year, valid_academic_year
from app.modules.numbering import codes

MAX_SKIPS = 200


@dataclass(frozen=True)
class NumberScope:
    """Everything that decides which counter a number comes from."""

    school_id: int
    institution_code: str
    academic_year: str
    year_code: str
    branch: Optional[SchoolBranch]
    unit: Optional[AcademicUnit]

    @property
    def branch_key(self) -> int:
        return self.branch.id if self.branch else 0

    @property
    def unit_key(self) -> int:
        return self.unit.id if self.unit else 0

    def number(self, serial: int) -> str:
        return codes.compose(
            self.institution_code,
            self.year_code,
            serial,
            branch=self.branch.code if self.branch else None,
            unit=self.unit.code if self.unit else None,
        )


def _unprocessable(message: str) -> HTTPException:
    return HTTPException(status_code=422, detail=message)


async def institution_is_university(db: AsyncSession, school: School) -> bool:
    if school.institution_type_id is None:
        return False
    type_code = await db.scalar(
        select(InstitutionType.code).where(InstitutionType.id == school.institution_type_id)
    )
    return codes.is_university(type_code)


async def ensure_institution_code(db: AsyncSession, school: School) -> str:
    """The institution's code, created from its current code or name if missing."""
    existing = await db.scalar(
        select(InstitutionCode.code).where(InstitutionCode.school_id == school.id)
    )
    if existing:
        return existing
    base = codes.institution_letters(school.code, school.name)
    for candidate in codes.institution_code_candidates(base):
        taken = await db.scalar(select(InstitutionCode.id).where(InstitutionCode.code == candidate))
        if taken:
            continue
        await db.execute(
            insert(InstitutionCode)
            .values(school_id=school.id, code=candidate)
            .on_conflict_do_nothing()
        )
        stored = await db.scalar(
            select(InstitutionCode.code).where(InstitutionCode.school_id == school.id)
        )
        if stored:
            return stored
    raise _unprocessable("No institution code is available; ask the platform administrator to set one")


async def year_code(db: AsyncSession, school_id: int, academic_year: str) -> Optional[str]:
    """The year code saved for the institution's year, else the platform's, else derived."""
    rows = await db.execute(
        select(AcademicCalendar.school_id, AcademicCalendar.year_code).where(
            AcademicCalendar.academic_year == academic_year,
            (AcademicCalendar.school_id == school_id) | AcademicCalendar.school_id.is_(None),
        )
    )
    found = {school: code for school, code in rows.all() if code}
    return found.get(school_id) or found.get(None) or codes.year_code_from(academic_year)


async def resolve_scope(
    db: AsyncSession,
    school_id: int,
    *,
    academic_year: Optional[str] = None,
    branch_id: Optional[int] = None,
    academic_unit_id: Optional[int] = None,
) -> NumberScope:
    school = await db.get(School, school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")

    year = valid_academic_year(academic_year) or await read_school_academic_year(db, school_id)
    if not year:
        raise _unprocessable("Set the institution's academic year before admitting students")
    year_digits = await year_code(db, school_id, year)
    if not year_digits:
        raise _unprocessable(f"Academic year {year} has no year code")

    branch = None
    if branch_id:
        branch = await db.get(SchoolBranch, branch_id)
        if branch is None or branch.school_id != school_id:
            raise _unprocessable("Branch not found in this institution")
        if not branch.is_active:
            raise _unprocessable(f"Branch {branch.name} is inactive")

    unit = None
    if await institution_is_university(db, school):
        if not academic_unit_id:
            raise _unprocessable("Choose the student's school or faculty")
        unit = await db.get(AcademicUnit, academic_unit_id)
        if unit is None or unit.school_id != school_id:
            raise _unprocessable("School or faculty not found in this institution")
        if not unit.is_active:
            raise _unprocessable(f"{unit.name} is inactive")

    return NumberScope(
        school_id=school_id,
        institution_code=await ensure_institution_code(db, school),
        academic_year=year,
        year_code=year_digits,
        branch=branch,
        unit=unit,
    )


async def _number_taken(db: AsyncSession, school_id: int, number: str) -> bool:
    return bool(
        await db.scalar(
            select(StudentProfile.id).where(
                StudentProfile.school_id == school_id,
                StudentProfile.registration_number == number,
            )
        )
    )


async def _bump(db: AsyncSession, scope: NumberScope) -> int:
    """Add one to the scope's counter atomically and return the new value."""
    statement = (
        insert(RegistrationSequence)
        .values(
            school_id=scope.school_id,
            branch_id=scope.branch_key,
            academic_year=scope.academic_year,
            unit_id=scope.unit_key,
            last_value=1,
        )
        .on_conflict_do_update(
            constraint="registration_sequences_scope_unique",
            set_={"last_value": RegistrationSequence.last_value + 1},
        )
        .returning(RegistrationSequence.last_value)
    )
    return int((await db.execute(statement)).scalar_one())


async def issue_number(db: AsyncSession, scope: NumberScope) -> str:
    """The next free number in the scope. The counter row stays locked until commit."""
    for _ in range(MAX_SKIPS):
        number = scope.number(await _bump(db, scope))
        if not await _number_taken(db, scope.school_id, number):
            return number
    raise HTTPException(status_code=409, detail="Could not find a free admission number")


async def preview_number(db: AsyncSession, scope: NumberScope) -> str:
    """The number the next admission in the scope would get; nothing is used up."""
    last = await db.scalar(
        select(RegistrationSequence.last_value).where(
            RegistrationSequence.school_id == scope.school_id,
            RegistrationSequence.branch_id == scope.branch_key,
            RegistrationSequence.academic_year == scope.academic_year,
            RegistrationSequence.unit_id == scope.unit_key,
        )
    )
    serial = int(last or 0) + 1
    for _ in range(MAX_SKIPS):
        number = scope.number(serial)
        if not await _number_taken(db, scope.school_id, number):
            return number
        serial += 1
    return scope.number(serial)


async def generate_registration_number(
    db: AsyncSession,
    school_id: int,
    *,
    academic_year: Optional[str] = None,
    branch_id: Optional[int] = None,
    academic_unit_id: Optional[int] = None,
) -> tuple[str, NumberScope]:
    scope = await resolve_scope(
        db,
        school_id,
        academic_year=academic_year,
        branch_id=branch_id,
        academic_unit_id=academic_unit_id,
    )
    return await issue_number(db, scope), scope


async def unique_code(db: AsyncSession, model, school_id: Optional[int], candidates) -> str:
    """The first candidate code not yet used by the institution (or the system list)."""
    owner = model.school_id.is_(None) if school_id is None else model.school_id == school_id
    used = set((await db.scalars(select(model.code).where(owner))).all())
    for candidate in candidates:
        if candidate not in used:
            return candidate
    raise _unprocessable("No free code is left for this name")
