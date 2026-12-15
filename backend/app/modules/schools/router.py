"""Schools module - CRUD for schools (SUPER_ADMIN)."""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import List, Optional

from app.modules.branding.events import broadcast_institution_change
from app.core.database import get_db
from app.core.config import settings
from app.modules.notifications.dispatch import notify_payload
from app.core.security import get_current_user, require_roles
from app.db.models.identity import InstitutionType, School, User
from app.modules.schools.codes import generate_institution_code
from app.modules.access.service import record_authorization_audit
from app.modules.platform_scope.scope import changed_fields, record_tenant_change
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
    before = {field: getattr(obj, field) for field in update_data}
    for field, value in update_data.items():
        setattr(obj, field, value)
    previous, new = changed_fields(before, update_data)
    if new:
        await record_tenant_change(
            db,
            actor_id=current_user["id"],
            school_id=obj.id,
            action="PLATFORM_INSTITUTION_UPDATE",
            entity_type="school",
            entity_id=str(obj.id),
            previous=previous,
            new=new,
        )

    await db.commit()
    await broadcast_institution_change(school_id)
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

    previous_status = obj.status
    obj.status = "ACTIVE"
    await record_tenant_change(
        db,
        actor_id=current_user["id"],
        school_id=obj.id,
        action="PLATFORM_INSTITUTION_ACTIVATE",
        entity_type="school",
        entity_id=str(obj.id),
        previous={"status": previous_status},
        new={"status": "ACTIVE"},
    )
    await db.commit()
    await broadcast_institution_change(school_id)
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

    previous_status = obj.status
    obj.status = "INACTIVE"
    await record_tenant_change(
        db,
        actor_id=current_user["id"],
        school_id=obj.id,
        action="PLATFORM_INSTITUTION_DEACTIVATE",
        entity_type="school",
        entity_id=str(obj.id),
        previous={"status": previous_status},
        new={"status": "INACTIVE"},
    )
    await db.commit()
    await broadcast_institution_change(school_id)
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

    # The tenant's own records go with it, so the deletion is kept in the platform log.
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="PLATFORM_INSTITUTION_DELETE",
        entity_type="school",
        entity_id=str(obj.id),
        previous_value={"name": obj.name, "code": obj.code},
    )
    await db.delete(obj)
    await db.commit()
    return None