"""Branches for the switcher, and which branches a staff member is limited to.
Mounted under /api/v1/institution. Branches themselves are created and renamed on the
numbering page (/institution/numbering/branches)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.identity import InstitutionMembership
from app.db.models.numbering import SchoolBranch, UserBranchScope
from app.modules.access.service import record_authorization_audit

router = APIRouter()
ADMINS = {"SCHOOL_ADMIN", "PRINCIPAL", "INSTITUTION_ADMIN"}


class BranchScopeBody(BaseModel):
    branch_ids: list[int] = []


@router.get("/branches", tags=["Institution Branches"])
async def list_branches(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """The school's branches, the caller's own limit (if any) and the branch being viewed."""
    rows = (await db.scalars(select(SchoolBranch).where(
        SchoolBranch.school_id == tenant["school_id"]).order_by(SchoolBranch.name))).all()
    restricted = tenant.get("branch_restricted", False)
    mine = [b for b in (tenant.get("branch_ids") or []) if b] if restricted else None
    return {
        "branches": [
            {"id": b.id, "name": b.name, "code": b.code, "city": b.city, "is_active": b.is_active}
            for b in rows if mine is None or b.id in mine
        ],
        "restricted": restricted,
        "viewing": tenant.get("branch_ids"),
    }


async def _membership(db: AsyncSession, school_id: int, membership_id: int) -> InstitutionMembership:
    membership = await db.get(InstitutionMembership, membership_id)
    if membership is None or membership.school_id != school_id:
        raise HTTPException(status_code=404, detail="Membership not found")
    return membership


def _require_admin(current_user: dict, tenant: dict) -> None:
    if current_user.get("role") not in ADMINS or tenant.get("branch_restricted"):
        raise HTTPException(status_code=403, detail="Only a school-wide administrator can do this")


@router.get("/memberships/{membership_id}/branches", tags=["Institution Branches"])
async def get_member_branches(
    membership_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require_admin(current_user, tenant)
    membership = await _membership(db, tenant["school_id"], membership_id)
    ids = (await db.scalars(select(UserBranchScope.branch_id).where(
        UserBranchScope.school_id == tenant["school_id"], UserBranchScope.user_id == membership.user_id))).all()
    return {"membership_id": membership.id, "user_id": membership.user_id, "branch_ids": sorted(ids)}


@router.put("/memberships/{membership_id}/branches", tags=["Institution Branches"])
async def set_member_branches(
    membership_id: int,
    body: BranchScopeBody,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Limit a staff member to some branches (they become a branch administrator for their
    role); an empty list gives back access to the whole school."""
    _require_admin(current_user, tenant)
    school_id = tenant["school_id"]
    membership = await _membership(db, school_id, membership_id)
    if membership.user_id == int(current_user["user_id"]):
        raise HTTPException(status_code=409, detail="You cannot limit your own access")
    wanted = sorted(set(body.branch_ids))
    if wanted:
        found = set((await db.scalars(select(SchoolBranch.id).where(
            SchoolBranch.school_id == school_id, SchoolBranch.id.in_(wanted)))).all())
        if found != set(wanted):
            raise HTTPException(status_code=422, detail="Choose branches of this school")
    previous = sorted((await db.scalars(select(UserBranchScope.branch_id).where(
        UserBranchScope.school_id == school_id, UserBranchScope.user_id == membership.user_id))).all())
    await db.execute(delete(UserBranchScope).where(
        UserBranchScope.school_id == school_id, UserBranchScope.user_id == membership.user_id))
    for branch_id in wanted:
        db.add(UserBranchScope(school_id=school_id, user_id=membership.user_id, branch_id=branch_id))
    await record_authorization_audit(
        db, actor_id=current_user.get("id") or current_user.get("user_id"), action="institution.member.branches",
        entity_type="institution_membership", entity_id=str(membership.id), school_id=school_id,
        previous_value={"branch_ids": previous}, new_value={"branch_ids": wanted},
    )
    await db.commit()
    return {"membership_id": membership.id, "user_id": membership.user_id, "branch_ids": wanted}
