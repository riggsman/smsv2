"""Dependency to enforce tenant scoping on requests."""

from fastapi import Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.identity import InstitutionMembership, School, User


async def get_tenant_context(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Resolve and validate the school scope for a tenant user.

    Platform administrators manage schools and platform settings only. They must
    not access tenant-scoped academic, attendance, timetable, fee, or promotion
    data.

    Resolution order:
    1. Active institution membership for the token's school.
    2. Legacy users.school_id fallback when the user has no memberships yet.
    """
    if current_user.get("user_type") == "PLATFORM":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrators cannot access school-scoped data",
        )

    raw_school_id = current_user.get("school_id")
    if raw_school_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant user is not linked to a school",
        )
    if current_user.get("user_id") is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant user identity is missing",
        )

    user_id = int(current_user["user_id"])
    school_id = int(raw_school_id)

    membership = await db.scalar(
        select(InstitutionMembership).where(
            InstitutionMembership.user_id == user_id,
            InstitutionMembership.school_id == school_id,
        )
    )
    if membership is not None and membership.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institution membership is not active",
        )

    if membership is None:
        membership_count = await db.scalar(
            select(func.count(InstitutionMembership.id)).where(
                InstitutionMembership.user_id == user_id,
                InstitutionMembership.status == "ACTIVE",
            )
        )
        if membership_count:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No active membership for the selected institution",
            )

        user = await db.get(User, user_id)
        if user is None or user.school_id != school_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No active membership for the selected institution",
            )

    school = await db.get(School, school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    if school.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institution is not active",
        )
    from app.modules.subscriptions.access import ensure_subscription_allowed

    await ensure_subscription_allowed(
        db,
        school_id,
        institution_name=school.name,
        language=current_user.get("language") or "EN",
    )

    return {
        "school_id": school_id,
        "user_id": user_id,
        "role": current_user["role"],
        "user_type": current_user.get("user_type", "TENANT"),
    }
