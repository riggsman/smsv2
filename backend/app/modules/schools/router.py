"""Schools module - CRUD for schools (SUPER_ADMIN)."""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import List, Optional

from app.core.database import get_db
from app.core.config import settings
from app.modules.notifications.dispatch import notify_payload
from app.core.security import get_current_user, require_roles
from app.db.models.identity import InstitutionType, School, User
from app.modules.schools.codes import generate_institution_code
from app.schemas.schools import (
    SchoolCreateRequest,
    SchoolUpdateRequest,
    SchoolResponse,
    SchoolListResponse,
)

router = APIRouter()


# ============================================================
# SCHOOLS CRUD
# ============================================================

@router.post("", response_model=SchoolResponse, status_code=201, tags=["Schools"])
async def create_school(
    payload: SchoolCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Create a new school. Role: SUPER_ADMIN."""
    if current_user["role"] != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    if payload.institution_type_id is not None:
        institution_type = await db.get(InstitutionType, payload.institution_type_id)
        if institution_type is None:
            raise HTTPException(status_code=400, detail="Invalid institution type")
    if payload.code:
        existing = await db.scalar(select(School).where(School.code == payload.code))
        if existing:
            raise HTTPException(status_code=409, detail="School code already exists")

    obj = School(**payload.model_dump(), status="ACTIVE")
    db.add(obj)
    await db.flush()
    if not obj.code:
        obj.code = await generate_institution_code(db, obj.name, obj.id)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("", response_model=List[SchoolListResponse], tags=["Schools"])
async def list_schools(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List schools. Role: SUPER_ADMIN."""
    if current_user["role"] != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    stmt = select(School).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{school_id}", response_model=SchoolResponse, tags=["Schools"])
async def get_school(
    school_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Get a school by ID. Role: SUPER_ADMIN."""
    if current_user["role"] != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    obj = await db.get(School, school_id)
    if not obj:
        raise HTTPException(status_code=404, detail="School not found")
    return obj


@router.patch("/{school_id}", response_model=SchoolResponse, tags=["Schools"])
async def update_school(
    school_id: int,
    payload: SchoolUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Update a school. Role: SUPER_ADMIN."""
    if current_user["role"] != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    obj = await db.get(School, school_id)
    if not obj:
        raise HTTPException(status_code=404, detail="School not found")

    update_data = payload.model_dump(exclude_unset=True)
    if update_data.get("institution_type_id") is not None:
        institution_type = await db.get(InstitutionType, update_data["institution_type_id"])
        if institution_type is None:
            raise HTTPException(status_code=400, detail="Invalid institution type")
    if update_data.get("code"):
        existing = await db.scalar(
            select(School).where(
                School.code == update_data["code"],
                School.id != school_id,
            )
        )
        if existing:
            raise HTTPException(status_code=409, detail="School code already exists")
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


@router.patch("/{school_id}/activate", response_model=SchoolResponse, tags=["Schools"])
async def activate_school(
    school_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Activate a school and send notification email. Role: SUPER_ADMIN."""
    if current_user["role"] != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    obj = await db.get(School, school_id)
    if not obj:
        raise HTTPException(status_code=404, detail="School not found")

    obj.status = "ACTIVE"
    await db.commit()
    await db.refresh(obj)

    # Get admin user email for activation notification
    admin_user = await db.execute(
        select(User).where(
            and_(
                User.school_id == school_id,
                User.role == "SCHOOL_ADMIN",
            )
        )
    )
    admin = admin_user.scalar_one_or_none()
    admin_email = admin.email if admin and admin.email else None

    # Send activation email
    await notify_payload(db, school_id, {
                    "event_type": "registration_approved",
                    "recipients": [
                        {"type": "admin", "id": school_id, "email": admin_email},
                    ],
                    "variables": {
                        "schoolName": obj.name,
                        "adminName": admin.name if admin else "Administrator",
                        "loginUrl": f"{settings.FRONTEND_URL.rstrip('/')}/login",
                        "status": "ACTIVE",
                    },
                    "mode": "broadcast",
                })

    return obj


@router.patch("/{school_id}/deactivate", response_model=SchoolResponse, tags=["Schools"])
async def deactivate_school(
    school_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Deactivate a school. Role: SUPER_ADMIN."""
    if current_user["role"] != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    obj = await db.get(School, school_id)
    if not obj:
        raise HTTPException(status_code=404, detail="School not found")

    obj.status = "INACTIVE"
    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/{school_id}", status_code=204, tags=["Schools"])
async def delete_school(
    school_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Delete a school. Role: SUPER_ADMIN."""
    if current_user["role"] != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    obj = await db.get(School, school_id)
    if not obj:
        raise HTTPException(status_code=404, detail="School not found")

    await db.delete(obj)
    await db.commit()
    return None