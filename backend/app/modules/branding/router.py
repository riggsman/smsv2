"""Logos for the platform and for each institution.

Public (no login; logos are shown on the login page and on verified documents):
    GET /api/v1/branding/platform                  {has_logo, version, logo_url}
    GET /api/v1/branding/platform/logo             image
    GET /api/v1/branding/schools/{id}              {has_own_logo, uses_platform_logo, version, logo_url}
    GET /api/v1/branding/schools/{id}/logo         image: the school's own logo, else the platform logo

Platform administrator:
    PUT/DELETE /api/v1/platform/branding/logo
    PUT/DELETE /api/v1/platform/branding/schools/{id}/logo

Institution administrators:
    PUT/DELETE /api/v1/institution/branding/logo
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.identity import School
from app.db.models.platform_settings import PlatformSetting
from app.modules.branding import storage
from app.modules.branding.events import broadcast_branding_change, version_of

public_router = APIRouter()
platform_router = APIRouter()
institution_router = APIRouter()

TENANT_LOGO_ROLES = ("SCHOOL_ADMIN", "INSTITUTION_ADMIN", "PRINCIPAL")


def _image(data: bytes, versioned: bool) -> Response:
    return Response(
        content=data,
        media_type=storage.content_type_of(data),
        headers={
            # A versioned URL never changes content, so browsers may keep it.
            "Cache-Control": "public, max-age=31536000, immutable" if versioned else "no-cache",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'",
        },
    )


async def _read_upload(file: UploadFile) -> bytes:
    data = await file.read(storage.MAX_BYTES + 1)
    try:
        storage.sniff(data)
    except storage.LogoError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return data


async def _school(db: AsyncSession, school_id: int) -> School:
    school = await db.get(School, school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    return school


def _require_platform_admin(user: dict) -> None:
    if user.get("user_type") != "PLATFORM" or user.get("role") != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Platform administrator access required")


def _require_tenant_admin(user: dict) -> int:
    if user.get("user_type") != "TENANT" or user.get("role") not in TENANT_LOGO_ROLES or not user.get("school_id"):
        raise HTTPException(status_code=403, detail="Only institution administrators can change the logo")
    return int(user["school_id"])


# --- Summaries used by the frontend ----------------------------------------------------


async def platform_summary(db: AsyncSession) -> dict:
    location = await storage.platform_logo_location(db)
    version = version_of(location)
    return {
        "has_logo": bool(location),
        "version": version,
        "logo_url": f"/api/v1/branding/platform/logo?v={version}" if location else None,
    }


async def school_summary(db: AsyncSession, school: School) -> dict:
    platform = await storage.platform_logo_location(db)
    own = bool(school.logo)
    effective = school.logo if own else platform
    version = version_of(effective)
    return {
        "school_id": school.id,
        "has_own_logo": own,
        "uses_platform_logo": not own and bool(platform),
        "version": version,
        "logo_url": f"/api/v1/branding/schools/{school.id}/logo?v={version}" if effective else None,
    }


# --- Public ----------------------------------------------------------------------------


@public_router.get("/platform", tags=["Branding"])
async def get_platform_branding(db: AsyncSession = Depends(get_db)):
    return await platform_summary(db)


@public_router.get("/platform/logo", tags=["Branding"])
async def get_platform_logo(v: Optional[str] = Query(None), db: AsyncSession = Depends(get_db)):
    data = await storage.read_logo(await storage.platform_logo_location(db))
    if not data:
        raise HTTPException(status_code=404, detail="No platform logo")
    return _image(data, versioned=bool(v))


@public_router.get("/schools/{school_id}", tags=["Branding"])
async def get_school_branding(school_id: int, db: AsyncSession = Depends(get_db)):
    return await school_summary(db, await _school(db, school_id))


@public_router.get("/schools/{school_id}/logo", tags=["Branding"])
async def get_school_logo(school_id: int, v: Optional[str] = Query(None), db: AsyncSession = Depends(get_db)):
    data = await storage.logo_for_school(db, await _school(db, school_id))
    if not data:
        raise HTTPException(status_code=404, detail="No logo")
    return _image(data, versioned=bool(v))


# --- Shared update logic --------------------------------------------------------------


async def set_school_logo(
    db: AsyncSession, school: School, data: Optional[bytes], platform_actor_id: Optional[int] = None
) -> dict:
    """Replace (or with None, remove) a school's logo, then notify its open sessions.

    platform_actor_id: a platform administrator made the change; it is logged
    against the school.
    """
    previous = school.logo
    school.logo = await storage.save_logo(f"schools/{school.id}", data) if data else None
    if platform_actor_id is not None:
        from app.modules.platform_scope.scope import record_tenant_change

        await record_tenant_change(
            db,
            actor_id=platform_actor_id,
            school_id=school.id,
            action="PLATFORM_INSTITUTION_LOGO_UPDATE" if data else "PLATFORM_INSTITUTION_LOGO_REMOVE",
            entity_type="school_logo",
            entity_id=str(school.id),
            previous={"has_logo": bool(previous)},
            new={"has_logo": bool(school.logo)},
        )
    await db.commit()
    if previous and previous != school.logo:
        await storage.delete_logo(previous)
    summary = await school_summary(db, school)
    await broadcast_branding_change(school.id, summary["version"])
    return summary


async def set_platform_logo(db: AsyncSession, data: Optional[bytes], user_id: Optional[int]) -> dict:
    row = await storage.platform_logo_row(db)
    previous = row.value if row else None
    location = await storage.save_logo("platform", data) if data else None
    if row is None:
        row = PlatformSetting(
            key=storage.PLATFORM_LOGO_KEY,
            description="Platform logo; shown wherever an institution has none",
        )
        db.add(row)
    row.value = location
    row.updated_by = user_id
    await db.commit()
    if previous and previous != location:
        await storage.delete_logo(previous)
    summary = await platform_summary(db)
    await broadcast_branding_change(None, summary["version"])
    return summary


# --- Platform administrator -----------------------------------------------------------


@platform_router.put("/branding/logo", tags=["Branding"])
async def upload_platform_logo(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    return await set_platform_logo(db, await _read_upload(file), int(current_user["user_id"]))


@platform_router.delete("/branding/logo", tags=["Branding"])
async def remove_platform_logo(db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user)):
    _require_platform_admin(current_user)
    return await set_platform_logo(db, None, int(current_user["user_id"]))


@platform_router.put("/branding/schools/{school_id}/logo", tags=["Branding"])
async def upload_school_logo_as_platform(
    school_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    return await set_school_logo(
        db, await _school(db, school_id), await _read_upload(file), platform_actor_id=int(current_user["id"])
    )


@platform_router.delete("/branding/schools/{school_id}/logo", tags=["Branding"])
async def remove_school_logo_as_platform(
    school_id: int, db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user)
):
    _require_platform_admin(current_user)
    return await set_school_logo(db, await _school(db, school_id), None, platform_actor_id=int(current_user["id"]))


# --- Institution administrators -------------------------------------------------------


@institution_router.get("/branding", tags=["Branding"])
async def get_own_branding(db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user)):
    if not current_user.get("school_id"):
        raise HTTPException(status_code=403, detail="Institution users only")
    return await school_summary(db, await _school(db, int(current_user["school_id"])))


@institution_router.put("/branding/logo", tags=["Branding"])
async def upload_own_logo(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    school_id = _require_tenant_admin(current_user)
    return await set_school_logo(db, await _school(db, school_id), await _read_upload(file))


@institution_router.delete("/branding/logo", tags=["Branding"])
async def remove_own_logo(db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user)):
    school_id = _require_tenant_admin(current_user)
    return await set_school_logo(db, await _school(db, school_id), None)
