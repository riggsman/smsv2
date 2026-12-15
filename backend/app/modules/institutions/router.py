"""Institution types, institution profiles and memberships."""

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.branding.events import broadcast_institution_change
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.identity import InstitutionMembership, InstitutionType, School, User
from app.modules.platform_scope.scope import changed_fields, record_tenant_change
from app.schemas.institutions import (
    InstitutionListResponse,
    InstitutionResponse,
    InstitutionTypeCreateRequest,
    InstitutionTypeResponse,
    InstitutionTypeUpdateRequest,
    InstitutionUpdateRequest,
    MembershipCreateRequest,
    MembershipResponse,
    MembershipUpdateRequest,
)

router = APIRouter()
platform_router = APIRouter()


def require_platform_admin(current_user: dict[str, Any]) -> dict[str, Any]:
    if current_user.get("user_type") != "PLATFORM" or current_user.get("role") not in (
        "SUPER_ADMIN",
        "PLATFORM_ADMIN",
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator access required",
        )
    return current_user


def require_institution_admin(context: dict[str, Any]) -> dict[str, Any]:
    if context.get("role") not in ("SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institution administrator access required",
        )
    return context


async def get_institution_type_or_404(
    db: AsyncSession, institution_type_id: int
) -> InstitutionType:
    obj = await db.get(InstitutionType, institution_type_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Institution type not found")
    return obj


async def membership_count_subquery():
    return (
        select(
            InstitutionMembership.school_id.label("school_id"),
            func.count(InstitutionMembership.id).label("membership_count"),
        )
        .group_by(InstitutionMembership.school_id)
        .subquery()
    )


async def serialize_institution(
    db: AsyncSession, school: School, institution_type: Optional[InstitutionType] = None
) -> InstitutionResponse:
    if institution_type is None and school.institution_type_id:
        institution_type = await db.get(InstitutionType, school.institution_type_id)
    count = await db.scalar(
        select(func.count(InstitutionMembership.id)).where(
            InstitutionMembership.school_id == school.id,
            InstitutionMembership.status == "ACTIVE",
        )
    )
    return InstitutionResponse(
        id=school.id,
        name=school.name,
        section=school.section,
        city=school.city,
        phone=school.phone,
        logo=school.logo,
        status=school.status,
        institution_type_id=school.institution_type_id,
        institution_type_code=institution_type.code if institution_type else None,
        institution_type_name=institution_type.name if institution_type else None,
        code=school.code,
        email=school.email,
        address=school.address,
        motto=school.motto,
        language=school.language,
        timezone=school.timezone,
        membership_count=count or 0,
        created_at=school.created_at,
        updated_at=school.updated_at,
    )


# ============================================================
# Platform: institution types
# ============================================================


@platform_router.get(
    "/institution-types",
    response_model=list[InstitutionTypeResponse],
    tags=["Platform Institutions"],
)
async def list_institution_types(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    result = await db.execute(select(InstitutionType).order_by(InstitutionType.name))
    return result.scalars().all()


@platform_router.post(
    "/institution-types",
    response_model=InstitutionTypeResponse,
    status_code=201,
    tags=["Platform Institutions"],
)
async def create_institution_type(
    payload: InstitutionTypeCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    code = payload.code.strip().upper()
    existing = await db.scalar(select(InstitutionType).where(InstitutionType.code == code))
    if existing:
        raise HTTPException(status_code=409, detail="Institution type code already exists")

    obj = InstitutionType(
        code=code,
        name=payload.name.strip(),
        description=payload.description,
        status=payload.status,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@platform_router.patch(
    "/institution-types/{institution_type_id}",
    response_model=InstitutionTypeResponse,
    tags=["Platform Institutions"],
)
async def update_institution_type(
    institution_type_id: int,
    payload: InstitutionTypeUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    obj = await get_institution_type_or_404(db, institution_type_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(obj, field, value.strip() if isinstance(value, str) else value)
    await db.commit()
    await db.refresh(obj)
    return obj


# ============================================================
# Platform: institutions
# ============================================================


@platform_router.get(
    "/institutions",
    response_model=list[InstitutionListResponse],
    tags=["Platform Institutions"],
)
async def list_institutions(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    require_platform_admin(current_user)
    counts = await membership_count_subquery()
    stmt = (
        select(School, InstitutionType, func.coalesce(counts.c.membership_count, 0))
        .outerjoin(InstitutionType, School.institution_type_id == InstitutionType.id)
        .outerjoin(counts, counts.c.school_id == School.id)
        .order_by(School.name)
        .offset(skip)
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    return [
        InstitutionListResponse(
            id=school.id,
            name=school.name,
            section=school.section,
            city=school.city,
            status=school.status,
            institution_type_id=school.institution_type_id,
            institution_type_code=institution_type.code if institution_type else None,
            institution_type_name=institution_type.name if institution_type else None,
            code=school.code,
            membership_count=count,
        )
        for school, institution_type, count in rows
    ]


@platform_router.get(
    "/institutions/{school_id}",
    response_model=InstitutionResponse,
    tags=["Platform Institutions"],
)
async def get_institution(
    school_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    school = await db.get(School, school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    return await serialize_institution(db, school)


@platform_router.get(
    "/institutions/{school_id}/memberships",
    response_model=list[MembershipResponse],
    tags=["Platform Institutions"],
)
async def list_institution_memberships_for_platform(
    school_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    school = await db.get(School, school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    rows = (
        await db.execute(
            select(InstitutionMembership, User)
            .join(User, InstitutionMembership.user_id == User.id)
            .where(InstitutionMembership.school_id == school_id)
            .order_by(InstitutionMembership.is_primary.desc(), User.name)
        )
    ).all()
    return [await serialize_membership(membership, user) for membership, user in rows]


@platform_router.patch(
    "/institutions/{school_id}",
    response_model=InstitutionResponse,
    tags=["Platform Institutions"],
)
async def update_institution(
    school_id: int,
    payload: InstitutionUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    school = await db.get(School, school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")

    data = payload.model_dump(exclude_unset=True)
    if "institution_type_id" in data and data["institution_type_id"] is not None:
        await get_institution_type_or_404(db, data["institution_type_id"])
    if "code" in data and data["code"]:
        existing = await db.scalar(
            select(School).where(School.code == data["code"], School.id != school_id)
        )
        if existing:
            raise HTTPException(status_code=409, detail="Institution code already exists")

    before = {field: getattr(school, field) for field in data}
    for field, value in data.items():
        setattr(school, field, value)
    previous, new = changed_fields(before, data)
    if new:
        await record_tenant_change(
            db,
            actor_id=current_user["id"],
            school_id=school.id,
            action="PLATFORM_INSTITUTION_UPDATE",
            entity_type="school",
            entity_id=str(school.id),
            previous=previous,
            new=new,
        )
    await db.commit()
    await broadcast_institution_change(school.id)
    await db.refresh(school)
    return await serialize_institution(db, school)


# ============================================================
# Institution profile
# ============================================================


@router.get("/profile", response_model=InstitutionResponse, tags=["Institution"])
async def get_institution_profile(
    db: AsyncSession = Depends(get_db),
    context: dict = Depends(get_tenant_context),
):
    school = await db.get(School, context["school_id"])
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    return await serialize_institution(db, school)


@router.patch("/profile", response_model=InstitutionResponse, tags=["Institution"])
async def update_institution_profile(
    payload: InstitutionUpdateRequest,
    db: AsyncSession = Depends(get_db),
    context: dict = Depends(get_tenant_context),
):
    require_institution_admin(context)
    school = await db.get(School, context["school_id"])
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")

    data = payload.model_dump(exclude_unset=True)
    data.pop("institution_type_id", None)
    if "code" in data and data["code"]:
        existing = await db.scalar(
            select(School).where(School.code == data["code"], School.id != school.id)
        )
        if existing:
            raise HTTPException(status_code=409, detail="Institution code already exists")

    for field, value in data.items():
        setattr(school, field, value)
    await db.commit()
    await broadcast_institution_change(school.id)
    await db.refresh(school)
    return await serialize_institution(db, school)


# ============================================================
# Institution memberships
# ============================================================


async def serialize_membership(
    membership: InstitutionMembership, user: User
) -> MembershipResponse:
    return MembershipResponse(
        id=membership.id,
        school_id=membership.school_id,
        user_id=membership.user_id,
        user_name=user.name,
        user_email=user.email,
        user_phone=user.phone,
        user_role=user.role,
        status=membership.status,
        is_primary=membership.is_primary,
        created_at=membership.created_at,
        updated_at=membership.updated_at,
    )


@router.get(
    "/memberships",
    response_model=list[MembershipResponse],
    tags=["Institution"],
)
async def list_memberships(
    db: AsyncSession = Depends(get_db),
    context: dict = Depends(get_tenant_context),
):
    if context.get("role") not in ("SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "PROPRIETOR"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institution administrator access required",
        )
    result = await db.execute(
        select(InstitutionMembership, User)
        .join(User, InstitutionMembership.user_id == User.id)
        .where(InstitutionMembership.school_id == context["school_id"])
        .order_by(InstitutionMembership.is_primary.desc(), User.name)
    )
    return [await serialize_membership(m, u) for m, u in result.all()]


@router.post(
    "/memberships",
    response_model=MembershipResponse,
    status_code=201,
    tags=["Institution"],
)
async def add_membership(
    payload: MembershipCreateRequest,
    db: AsyncSession = Depends(get_db),
    context: dict = Depends(get_tenant_context),
):
    require_institution_admin(context)

    user: Optional[User] = None
    if payload.user_id is not None:
        user = await db.get(User, payload.user_id)
    elif payload.identifier:
        user = await db.scalar(
            select(User).where(
                (User.email == payload.identifier) | (User.phone == payload.identifier)
            )
        )
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.user_type == "PLATFORM":
        raise HTTPException(status_code=400, detail="Platform users cannot be tenant members")

    existing = await db.scalar(
        select(InstitutionMembership).where(
            InstitutionMembership.school_id == context["school_id"],
            InstitutionMembership.user_id == user.id,
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="User is already a member")

    active_count = await db.scalar(
        select(func.count(InstitutionMembership.id)).where(
            InstitutionMembership.user_id == user.id,
            InstitutionMembership.status == "ACTIVE",
        )
    )
    make_primary = payload.is_primary or not active_count
    if make_primary:
        primaries = (
            await db.execute(
                select(InstitutionMembership).where(
                    InstitutionMembership.user_id == user.id,
                    InstitutionMembership.is_primary.is_(True),
                )
            )
        ).scalars()
        for primary in primaries:
            primary.is_primary = False

    membership = InstitutionMembership(
        school_id=context["school_id"],
        user_id=user.id,
        status="ACTIVE",
        is_primary=make_primary,
    )
    db.add(membership)
    await db.commit()
    await db.refresh(membership)
    return await serialize_membership(membership, user)


@router.patch(
    "/memberships/{membership_id}",
    response_model=MembershipResponse,
    tags=["Institution"],
)
async def update_membership(
    membership_id: int,
    payload: MembershipUpdateRequest,
    db: AsyncSession = Depends(get_db),
    context: dict = Depends(get_tenant_context),
):
    require_institution_admin(context)
    membership = await db.get(InstitutionMembership, membership_id)
    if membership is None or membership.school_id != context["school_id"]:
        raise HTTPException(status_code=404, detail="Membership not found")
    user = await db.get(User, membership.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    data = payload.model_dump(exclude_unset=True)
    if data.get("is_primary") is True:
        primaries = (
            await db.execute(
                select(InstitutionMembership).where(
                    InstitutionMembership.user_id == membership.user_id,
                    InstitutionMembership.id != membership.id,
                    InstitutionMembership.is_primary.is_(True),
                )
            )
        ).scalars()
        for primary in primaries:
            primary.is_primary = False
    for field, value in data.items():
        setattr(membership, field, value)
    await db.commit()
    await db.refresh(membership)
    return await serialize_membership(membership, user)


@router.delete(
    "/memberships/{membership_id}",
    status_code=204,
    tags=["Institution"],
)
async def deactivate_membership(
    membership_id: int,
    db: AsyncSession = Depends(get_db),
    context: dict = Depends(get_tenant_context),
):
    require_institution_admin(context)
    membership = await db.get(InstitutionMembership, membership_id)
    if membership is None or membership.school_id != context["school_id"]:
        raise HTTPException(status_code=404, detail="Membership not found")
    membership.status = "INACTIVE"
    membership.is_primary = False
    await db.commit()
    return None
