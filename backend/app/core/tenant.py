"""Dependency to enforce tenant scoping on requests."""

from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.identity import InstitutionMembership, School, User


async def _branch_scope(db: AsyncSession, request: Optional[Request], school_id: int, user_id: int) -> tuple[Optional[list[int]], bool]:
    """Branches the request may see (0 = main campus), and whether the user is restricted.

    A user with branch scopes is limited to them; ``X-Branch-Id`` can only narrow that. An
    unrestricted user may pass ``X-Branch-Id`` (a branch of the school, or 0 for the main
    campus) to view one branch; without it they see everything (None)."""
    from app.core.branch_scope import set_branch_scope
    from app.db.models.numbering import SchoolBranch, UserBranchScope

    scopes = list((await db.scalars(select(UserBranchScope.branch_id).where(
        UserBranchScope.school_id == school_id, UserBranchScope.user_id == user_id))).all())
    raw = (request.headers.get("x-branch-id") or "").strip() if request is not None else ""
    requested: Optional[int] = None
    if raw and raw.lower() not in ("all", "*"):
        try:
            requested = int(raw)
        except ValueError:
            raise HTTPException(status_code=400, detail="X-Branch-Id must be a branch id, 0 or all")
        if requested and not await db.scalar(select(SchoolBranch.id).where(
                SchoolBranch.id == requested, SchoolBranch.school_id == school_id)):
            raise HTTPException(status_code=403, detail="This branch is not part of your institution")
    if scopes:
        if requested is not None and requested not in scopes:
            raise HTTPException(status_code=403, detail="You do not have access to this branch")
        allowed = [requested] if requested is not None else scopes
    else:
        allowed = [requested] if requested is not None else None
    set_branch_scope(db, allowed)
    return allowed, bool(scopes)


async def get_tenant_context(
    request: Request = None,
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

    branch_ids, restricted = await _branch_scope(db, request, school_id, user_id)
    return {
        "school_id": school_id,
        "user_id": user_id,
        "role": current_user["role"],
        "user_type": current_user.get("user_type", "TENANT"),
        "branch_ids": branch_ids,
        "branch_restricted": restricted,
    }
