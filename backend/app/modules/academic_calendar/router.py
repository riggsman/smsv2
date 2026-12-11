"""Platform and institution academic calendar endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.modules.academic_calendar.service import (
    delete_institution_calendar,
    delete_platform_calendar,
    get_effective_calendar,
    get_platform_calendar,
    list_effective_calendars,
    list_platform_calendars,
    normalize_academic_year,
    serialize,
    upsert_institution_calendar,
    upsert_platform_calendar,
)
from app.schemas.academic_calendar import (
    AcademicCalendarPayload,
    AcademicCalendarResponse,
    EffectiveAcademicCalendarResponse,
    InstitutionAcademicCalendarListResponse,
)

platform_router = APIRouter()
router = APIRouter()


def _require_platform_admin(current_user: dict[str, Any]) -> None:
    if current_user.get("user_type") != "PLATFORM" or current_user.get("role") not in (
        "SUPER_ADMIN",
        "PLATFORM_ADMIN",
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator access required",
        )


def _require_institution_admin(context: dict[str, Any]) -> None:
    if context.get("role") not in ("SCHOOL_ADMIN", "INSTITUTION_ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institution administrator access required",
        )


def _normalized_year(value: str) -> str:
    try:
        return normalize_academic_year(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )


@platform_router.get("", response_model=list[AcademicCalendarResponse])
async def get_platform_academic_calendars(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    return [serialize(calendar) for calendar in await list_platform_calendars(db)]


@platform_router.get("/{academic_year}", response_model=AcademicCalendarResponse)
async def get_platform_academic_calendar(
    academic_year: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    calendar = await get_platform_calendar(db, _normalized_year(academic_year))
    if calendar is None:
        raise HTTPException(status_code=404, detail="Academic calendar not found")
    return serialize(calendar)


@platform_router.put("/{academic_year}", response_model=AcademicCalendarResponse)
async def put_platform_academic_calendar(
    academic_year: str,
    payload: AcademicCalendarPayload,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    try:
        calendar = await upsert_platform_calendar(
            db,
            _normalized_year(academic_year),
            payload,
            current_user["id"],
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )
    return serialize(calendar)


@platform_router.delete("/{academic_year}", status_code=204)
async def remove_platform_academic_calendar(
    academic_year: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    await delete_platform_calendar(
        db, _normalized_year(academic_year), current_user["id"]
    )
    return None


@router.get("", response_model=InstitutionAcademicCalendarListResponse)
async def get_institution_academic_calendars(
    db: AsyncSession = Depends(get_db),
    context: dict = Depends(get_tenant_context),
):
    _require_institution_admin(context)
    return await list_effective_calendars(db, context["school_id"])


@router.get("/{academic_year}", response_model=EffectiveAcademicCalendarResponse)
async def get_institution_academic_calendar(
    academic_year: str,
    db: AsyncSession = Depends(get_db),
    context: dict = Depends(get_tenant_context),
):
    _require_institution_admin(context)
    return await get_effective_calendar(
        db, context["school_id"], _normalized_year(academic_year)
    )


@router.put("/{academic_year}", response_model=AcademicCalendarResponse)
async def put_institution_academic_calendar(
    academic_year: str,
    payload: AcademicCalendarPayload,
    db: AsyncSession = Depends(get_db),
    context: dict = Depends(get_tenant_context),
):
    _require_institution_admin(context)
    try:
        calendar = await upsert_institution_calendar(
            db,
            context["school_id"],
            _normalized_year(academic_year),
            payload,
            context["user_id"],
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )
    return serialize(calendar)


@router.delete("/{academic_year}", status_code=204)
async def remove_institution_academic_calendar(
    academic_year: str,
    db: AsyncSession = Depends(get_db),
    context: dict = Depends(get_tenant_context),
):
    _require_institution_admin(context)
    await delete_institution_calendar(
        db,
        context["school_id"],
        _normalized_year(academic_year),
        context["user_id"],
    )
    return None
