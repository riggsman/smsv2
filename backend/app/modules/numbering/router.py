"""Admission numbering settings and number preview.

Institution (tenant) staff:
    GET   /api/v1/institution/numbering                         codes, branches, units, year codes
    POST  /api/v1/institution/numbering/branches                {name, city}
    PATCH /api/v1/institution/numbering/branches/{id}           {name, city, is_active}
    GET   /api/v1/institution/numbering/units/catalog           the system list of schools/faculties
    POST  /api/v1/institution/numbering/units                   {catalog_id} or {name}
    PATCH /api/v1/institution/numbering/units/{id}              {name, is_active}
    GET   /api/v1/institution/numbering/preview                 next number, nothing used up

Platform administrator:
    GET   /api/v1/platform/numbering/schools/{id}
    PUT   /api/v1/platform/numbering/schools/{id}/institution-code   {code}
    GET   /api/v1/platform/numbering/units                      system list
    POST  /api/v1/platform/numbering/units                      {name, code?}
    PATCH /api/v1/platform/numbering/units/{id}                 {name, is_active}
    GET   /api/v1/platform/numbering/academic-years             platform academic years and codes
    PUT   /api/v1/platform/numbering/academic-years/{calendar_id}/code   {year_code}
"""

from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.branding.events import broadcast_institution_change
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.academic_calendar import AcademicCalendar
from app.db.models.identity import School
from app.db.models.numbering import AcademicUnit, InstitutionCode, SchoolBranch
from app.modules.access.academic_year import read_school_academic_year
from app.modules.numbering import codes
from app.modules.platform_scope.scope import record_tenant_change
from app.modules.numbering.service import (
    ensure_institution_code,
    institution_is_university,
    preview_number,
    resolve_scope,
    unique_code,
    year_code,
)

institution_router = APIRouter()
platform_router = APIRouter()

MANAGERS = ("SCHOOL_ADMIN", "INSTITUTION_ADMIN", "PRINCIPAL")
READERS = MANAGERS + ("VICE_PRINCIPAL", "SUPER_ADMIN")
_YEAR_CODE = re.compile(r"^\d{2}$")


class BranchCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    city: Optional[str] = Field(default=None, max_length=100)


class BranchUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    city: Optional[str] = Field(default=None, max_length=100)
    is_active: Optional[bool] = None


class UnitCreate(BaseModel):
    catalog_id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)


class UnitUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    is_active: Optional[bool] = None


class SystemUnitCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    code: Optional[str] = Field(default=None, max_length=codes.UNIT_CODE_MAX)


class InstitutionCodeUpdate(BaseModel):
    code: str = Field(..., min_length=1, max_length=codes.INSTITUTION_CODE_MAX)


class YearCodeUpdate(BaseModel):
    year_code: str = Field(..., min_length=2, max_length=2)


def _require(user: dict, roles: tuple[str, ...]) -> None:
    if user.get("role") not in roles:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


def _require_platform_admin(user: dict) -> None:
    if user.get("user_type") != "PLATFORM" or user.get("role") != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Platform administrator access required")


def _branch(row: SchoolBranch) -> dict:
    return {"id": row.id, "name": row.name, "code": row.code, "city": row.city, "is_active": row.is_active}


def _unit(row: AcademicUnit) -> dict:
    return {"id": row.id, "name": row.name, "code": row.code, "is_active": row.is_active}


async def _school(db: AsyncSession, school_id: int) -> School:
    school = await db.get(School, school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    return school


async def _years(db: AsyncSession, school_id: int) -> list[dict]:
    """Academic years known to the institution (its own or the platform's) with codes."""
    rows = (
        await db.execute(
            select(AcademicCalendar)
            .where(or_(AcademicCalendar.school_id == school_id, AcademicCalendar.school_id.is_(None)))
            .order_by(AcademicCalendar.academic_year.desc())
        )
    ).scalars().all()
    years: dict[str, dict] = {}
    for row in rows:
        entry = years.setdefault(row.academic_year, {"academic_year": row.academic_year})
        if row.school_id is not None or "year_code" not in entry:
            entry["year_code"] = row.year_code or codes.year_code_from(row.academic_year)
    return list(years.values())


async def _summary(db: AsyncSession, school: School) -> dict:
    current = await read_school_academic_year(db, school.id)
    branches = (
        await db.scalars(select(SchoolBranch).where(SchoolBranch.school_id == school.id).order_by(SchoolBranch.name))
    ).all()
    units = (
        await db.scalars(select(AcademicUnit).where(AcademicUnit.school_id == school.id).order_by(AcademicUnit.name))
    ).all()
    university = await institution_is_university(db, school)
    return {
        "school_id": school.id,
        "institution_code": await ensure_institution_code(db, school),
        "is_university": university,
        "format": "{INSTITUTION}{BRANCH}{YY}{UNIT}{NNNN}" if university else "{INSTITUTION}{BRANCH}{YY}{NNNN}",
        "current_academic_year": current,
        "current_year_code": await year_code(db, school.id, current) if current else None,
        "years": await _years(db, school.id),
        "branches": [_branch(row) for row in branches],
        "units": [_unit(row) for row in units],
    }


# --- Institution ------------------------------------------------------------------------


@institution_router.get("/numbering")
async def numbering_summary(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, READERS)
    result = await _summary(db, await _school(db, tenant["school_id"]))
    await db.commit()
    return result


@institution_router.post("/numbering/branches", status_code=201)
async def create_branch(
    payload: BranchCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, MANAGERS)
    school_id = tenant["school_id"]
    name = payload.name.strip()
    clash = await db.scalar(
        select(SchoolBranch.id).where(SchoolBranch.school_id == school_id, SchoolBranch.name == name)
    )
    if clash:
        raise HTTPException(status_code=409, detail="A branch with this name already exists")
    code = await unique_code(db, SchoolBranch, school_id, codes.branch_code_candidates(name))
    row = SchoolBranch(school_id=school_id, name=name, code=code, city=(payload.city or "").strip() or None)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _branch(row)


@institution_router.patch("/numbering/branches/{branch_id}")
async def update_branch(
    branch_id: int,
    payload: BranchUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Names and cities can change; the code stays so issued numbers keep their meaning."""
    _require(current_user, MANAGERS)
    row = await db.get(SchoolBranch, branch_id)
    if row is None or row.school_id != tenant["school_id"]:
        raise HTTPException(status_code=404, detail="Branch not found")
    values = payload.model_dump(exclude_unset=True)
    if "name" in values and values["name"]:
        row.name = values["name"].strip()
    if "city" in values:
        row.city = (values["city"] or "").strip() or None
    if values.get("is_active") is not None:
        row.is_active = values["is_active"]
    await db.commit()
    await db.refresh(row)
    return _branch(row)


@institution_router.get("/numbering/units/catalog")
async def unit_catalog(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, READERS)
    taken = set(
        (await db.scalars(select(AcademicUnit.code).where(AcademicUnit.school_id == tenant["school_id"]))).all()
    )
    rows = (
        await db.scalars(
            select(AcademicUnit)
            .where(AcademicUnit.school_id.is_(None), AcademicUnit.is_active.is_(True))
            .order_by(AcademicUnit.name)
        )
    ).all()
    return [{**_unit(row), "added": row.code in taken} for row in rows]


@institution_router.post("/numbering/units", status_code=201)
async def create_unit(
    payload: UnitCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Add a school/faculty from the system list, or a custom one with a generated code."""
    _require(current_user, MANAGERS)
    school_id = tenant["school_id"]
    if payload.catalog_id:
        system = await db.get(AcademicUnit, payload.catalog_id)
        if system is None or system.school_id is not None or not system.is_active:
            raise HTTPException(status_code=404, detail="School or faculty not found in the system list")
        name, code = system.name, system.code
        if await db.scalar(
            select(AcademicUnit.id).where(AcademicUnit.school_id == school_id, AcademicUnit.code == code)
        ):
            raise HTTPException(status_code=409, detail=f"{code} is already used by this institution")
    elif payload.name:
        name = payload.name.strip()
        code = await unique_code(db, AcademicUnit, school_id, codes.unit_code_candidates(name))
    else:
        raise HTTPException(status_code=422, detail="Pick a school or faculty from the list or type a name")
    row = AcademicUnit(school_id=school_id, name=name, code=code)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _unit(row)


@institution_router.patch("/numbering/units/{unit_id}")
async def update_unit(
    unit_id: int,
    payload: UnitUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, MANAGERS)
    row = await db.get(AcademicUnit, unit_id)
    if row is None or row.school_id != tenant["school_id"]:
        raise HTTPException(status_code=404, detail="School or faculty not found")
    values = payload.model_dump(exclude_unset=True)
    if values.get("name"):
        row.name = values["name"].strip()
    if values.get("is_active") is not None:
        row.is_active = values["is_active"]
    await db.commit()
    await db.refresh(row)
    return _unit(row)


@institution_router.get("/numbering/preview")
async def preview(
    academic_year: Optional[str] = Query(None),
    branch_id: Optional[int] = Query(None),
    academic_unit_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, READERS)
    scope = await resolve_scope(
        db,
        tenant["school_id"],
        academic_year=academic_year,
        branch_id=branch_id,
        academic_unit_id=academic_unit_id,
    )
    number = await preview_number(db, scope)
    await db.commit()
    return {"number": number, "academic_year": scope.academic_year}


# --- Platform ---------------------------------------------------------------------------


@platform_router.get("/numbering/schools/{school_id}")
async def platform_school_numbering(
    school_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    result = await _summary(db, await _school(db, school_id))
    await db.commit()
    return result


@platform_router.put("/numbering/schools/{school_id}/institution-code")
async def set_institution_code(
    school_id: int,
    payload: InstitutionCodeUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Numbers already issued keep their old prefix."""
    _require_platform_admin(current_user)
    school = await _school(db, school_id)
    code = codes.clean_code(payload.code, codes.INSTITUTION_CODE_MAX)
    if code is None:
        raise HTTPException(status_code=422, detail="Use 1 to 6 letters, without digits or spaces")
    clash = await db.scalar(
        select(InstitutionCode.school_id).where(InstitutionCode.code == code, InstitutionCode.school_id != school.id)
    )
    if clash:
        raise HTTPException(status_code=409, detail=f"{code} is already used by another institution")
    row = await db.scalar(select(InstitutionCode).where(InstitutionCode.school_id == school.id))
    previous = row.code if row is not None else None
    if row is None:
        db.add(InstitutionCode(school_id=school.id, code=code))
    else:
        row.code = code
    if previous != code:
        await record_tenant_change(
            db,
            actor_id=current_user["id"],
            school_id=school.id,
            action="PLATFORM_INSTITUTION_CODE_UPDATE",
            entity_type="institution_code",
            entity_id=str(school.id),
            previous={"institution_code": previous},
            new={"institution_code": code},
        )
    await db.commit()
    await broadcast_institution_change(school.id)
    return {"school_id": school.id, "institution_code": code}


@platform_router.get("/numbering/units")
async def platform_units(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    rows = (
        await db.scalars(select(AcademicUnit).where(AcademicUnit.school_id.is_(None)).order_by(AcademicUnit.name))
    ).all()
    return [_unit(row) for row in rows]


@platform_router.post("/numbering/units", status_code=201)
async def platform_create_unit(
    payload: SystemUnitCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    name = payload.name.strip()
    if payload.code:
        code = codes.clean_code(payload.code, codes.UNIT_CODE_MAX)
        if code is None or len(code) < 2:
            raise HTTPException(status_code=422, detail="Use 2 to 4 letters, without digits or spaces")
        if await db.scalar(
            select(AcademicUnit.id).where(AcademicUnit.school_id.is_(None), AcademicUnit.code == code)
        ):
            raise HTTPException(status_code=409, detail=f"{code} is already in the system list")
    else:
        code = await unique_code(db, AcademicUnit, None, codes.unit_code_candidates(name))
    row = AcademicUnit(school_id=None, name=name, code=code)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _unit(row)


@platform_router.patch("/numbering/units/{unit_id}")
async def platform_update_unit(
    unit_id: int,
    payload: UnitUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    row = await db.get(AcademicUnit, unit_id)
    if row is None or row.school_id is not None:
        raise HTTPException(status_code=404, detail="System school or faculty not found")
    values = payload.model_dump(exclude_unset=True)
    if values.get("name"):
        row.name = values["name"].strip()
    if values.get("is_active") is not None:
        row.is_active = values["is_active"]
    await db.commit()
    await db.refresh(row)
    return _unit(row)


@platform_router.get("/numbering/academic-years")
async def platform_years(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    rows = (
        await db.scalars(
            select(AcademicCalendar)
            .where(AcademicCalendar.school_id.is_(None))
            .order_by(AcademicCalendar.academic_year.desc())
        )
    ).all()
    return [
        {"id": row.id, "academic_year": row.academic_year, "year_code": row.year_code}
        for row in rows
    ]


@platform_router.put("/numbering/academic-years/{calendar_id}/code")
async def set_year_code(
    calendar_id: int,
    payload: YearCodeUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    if _YEAR_CODE.fullmatch(payload.year_code.strip()) is None:
        raise HTTPException(status_code=422, detail="A year code is two digits, such as 26")
    row = await db.get(AcademicCalendar, calendar_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Academic year not found")
    row.year_code = payload.year_code.strip()
    await db.commit()
    return {"id": row.id, "academic_year": row.academic_year, "year_code": row.year_code}
