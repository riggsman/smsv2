"""School invitations, public registration requests and platform management."""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.identity import InstitutionType, User
from app.db.models.invitations import SchoolInvitation, SchoolRegistrationRequest
from app.schemas.invitations import (
    InvitationCreate,
    InvitationFromRequest,
    RegistrationRequestCreate,
    RegistrationRequestDecision,
)
from app.modules.invitations.service import (
    create_platform_notifications,
    deliver_invitation,
    emit_platform_notifications,
    invitation_url,
    load_platform_communication_settings,
)

public_router = APIRouter()
platform_router = APIRouter()


def _require_platform_admin(current_user: dict) -> None:
    if (
        current_user.get("user_type") != "PLATFORM"
        or current_user.get("role") != "SUPER_ADMIN"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator access required",
        )


def _normalize_email(value: Any) -> str:
    return str(value or "").strip().lower()


async def _resolve_institution_code(db: AsyncSession, code: Optional[str]) -> str:
    normalized = (code or "SECONDARY").strip().upper()
    institution_type = await db.scalar(
        select(InstitutionType).where(
            InstitutionType.code == normalized,
            InstitutionType.status == "ACTIVE",
        )
    )
    if institution_type is None:
        raise HTTPException(status_code=400, detail="Invalid institution type")
    return institution_type.code


async def _ensure_email_available(db: AsyncSession, email: str) -> None:
    existing_user = await db.scalar(
        select(User.id).where(func.lower(User.email) == email)
    )
    if existing_user is not None:
        raise HTTPException(status_code=409, detail="Email already registered")

    pending_invitation = await db.scalar(
        select(SchoolInvitation.id).where(
            func.lower(SchoolInvitation.email) == email,
            SchoolInvitation.status == "PENDING",
            SchoolInvitation.expires_at > datetime.now(timezone.utc),
        )
    )
    if pending_invitation is not None:
        raise HTTPException(
            status_code=409,
            detail="An active invitation already exists for this email",
        )


async def _create_invitation(
    db: AsyncSession,
    *,
    school_name: str,
    institution_type_code: Optional[str],
    section: str,
    city: Optional[str],
    admin_name: str,
    email: str,
    whatsapp: Optional[str],
    created_by: Optional[int],
    registration_request_id: Optional[int] = None,
    resend: bool = False,
) -> SchoolInvitation:
    normalized_email = _normalize_email(email)
    resolved_type = await _resolve_institution_code(db, institution_type_code)
    if not resend:
        await _ensure_email_available(db, normalized_email)

    communication = await load_platform_communication_settings(db)
    now = datetime.now(timezone.utc)
    invitation = SchoolInvitation(
        registration_request_id=registration_request_id,
        school_name=school_name.strip(),
        institution_type_code=resolved_type,
        section=section,
        city=(city or "").strip() or None,
        admin_name=admin_name.strip(),
        email=normalized_email,
        whatsapp=(whatsapp or "").strip() or None,
        token=secrets.token_urlsafe(32),
        status="PENDING",
        expires_at=now + timedelta(days=communication["invitation_expiry_days"]),
        created_by=created_by,
    )
    db.add(invitation)
    await db.flush()
    await deliver_invitation(db, invitation)
    return invitation


def _effective_status(invitation: SchoolInvitation) -> str:
    if (
        invitation.status == "PENDING"
        and invitation.expires_at
        and invitation.expires_at <= datetime.now(timezone.utc)
    ):
        return "EXPIRED"
    return invitation.status


def _serialize_invitation(invitation: SchoolInvitation) -> dict[str, Any]:
    return {
        "id": invitation.id,
        "registration_request_id": invitation.registration_request_id,
        "school_name": invitation.school_name,
        "institution_type_code": invitation.institution_type_code,
        "section": invitation.section,
        "city": invitation.city,
        "admin_name": invitation.admin_name,
        "email": invitation.email,
        "whatsapp": invitation.whatsapp,
        "status": _effective_status(invitation),
        "expires_at": invitation.expires_at,
        "accepted_at": invitation.accepted_at,
        "last_sent_at": invitation.last_sent_at,
        "delivery": invitation.delivery or [],
        "invitation_url": invitation_url(invitation.token),
        "created_at": invitation.created_at,
        "updated_at": invitation.updated_at,
    }


def _serialize_request(item: SchoolRegistrationRequest) -> dict[str, Any]:
    return {
        "id": item.id,
        "school_name": item.school_name,
        "institution_type_code": item.institution_type_code,
        "section": item.section,
        "city": item.city,
        "admin_name": item.admin_name,
        "email": item.email,
        "whatsapp": item.whatsapp,
        "message": item.message,
        "status": item.status,
        "review_notes": item.review_notes,
        "reviewed_by": item.reviewed_by,
        "reviewed_at": item.reviewed_at,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


async def _expire_stale_invitations(db: AsyncSession) -> None:
    now = datetime.now(timezone.utc)
    await db.execute(
        update(SchoolInvitation)
        .where(
            SchoolInvitation.status == "PENDING",
            SchoolInvitation.expires_at <= now,
        )
        .values(status="EXPIRED", updated_at=now)
    )


# --- Public endpoints -------------------------------------------------------


@public_router.get("/{token}", tags=["Invitations"])
async def get_public_invitation(
    token: str,
    db: AsyncSession = Depends(get_db),
):
    invitation = await db.scalar(
        select(SchoolInvitation).where(SchoolInvitation.token == token)
    )
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found")

    if _effective_status(invitation) == "EXPIRED" and invitation.status == "PENDING":
        invitation.status = "EXPIRED"
        await db.commit()

    effective = _effective_status(invitation)
    if effective != "PENDING":
        raise HTTPException(
            status_code=410,
            detail=f"This invitation is {effective.lower()}",
        )

    return {
        "school_name": invitation.school_name,
        "institution_type_code": invitation.institution_type_code,
        "section": invitation.section,
        "city": invitation.city,
        "admin_name": invitation.admin_name,
        "email": invitation.email,
        "whatsapp": invitation.whatsapp,
        "status": effective,
        "expires_at": invitation.expires_at,
    }


@public_router.post("/requests", status_code=201, tags=["Invitations"])
async def submit_registration_request(
    payload: RegistrationRequestCreate,
    db: AsyncSession = Depends(get_db),
):
    email = _normalize_email(payload.email)
    existing_request = await db.scalar(
        select(SchoolRegistrationRequest.id).where(
            func.lower(SchoolRegistrationRequest.email) == email,
            SchoolRegistrationRequest.status == "PENDING",
        )
    )
    if existing_request is not None:
        raise HTTPException(
            status_code=409,
            detail="A registration request is already pending for this email",
        )
    await _ensure_email_available(db, email)

    institution_code = await _resolve_institution_code(
        db, payload.institution_type_code
    )
    request = SchoolRegistrationRequest(
        school_name=payload.school_name.strip(),
        institution_type_code=institution_code,
        section=payload.section,
        city=(payload.city or "").strip() or None,
        admin_name=payload.admin_name.strip(),
        email=email,
        whatsapp=payload.whatsapp.strip(),
        message=(payload.message or "").strip() or None,
        status="PENDING",
    )
    db.add(request)
    await db.flush()

    notifications = await create_platform_notifications(
        db,
        event_type="registration_requested",
        title="New school registration request",
        body=(
            f"{request.admin_name} requested access for {request.school_name}. "
            f"Email: {request.email}; WhatsApp: {request.whatsapp}."
        ),
        data={
            "request_id": request.id,
            "school_name": request.school_name,
            "admin_name": request.admin_name,
            "email": request.email,
            "whatsapp": request.whatsapp,
            "institution_type_code": request.institution_type_code,
            "section": request.section,
            "city": request.city,
            "link": "/platform/invitations",
        },
    )
    await db.commit()
    await emit_platform_notifications(notifications)

    return {
        "message": "Registration request submitted",
        "request_id": request.id,
        "status": request.status,
    }


# --- Platform endpoints -----------------------------------------------------


@platform_router.get("", tags=["Platform Invitations"])
async def list_invitations(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    q: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    _require_platform_admin(current_user)
    await _expire_stale_invitations(db)
    await db.commit()

    conditions = []
    if status_filter:
        conditions.append(SchoolInvitation.status == status_filter.upper())
    if q:
        pattern = f"%{q.strip().lower()}%"
        conditions.append(
            or_(
                func.lower(SchoolInvitation.school_name).like(pattern),
                func.lower(SchoolInvitation.admin_name).like(pattern),
                func.lower(SchoolInvitation.email).like(pattern),
            )
        )

    base = select(SchoolInvitation)
    if conditions:
        base = base.where(*conditions)

    total = await db.scalar(select(func.count()).select_from(base.subquery()))
    rows = (
        await db.execute(
            base.order_by(SchoolInvitation.created_at.desc()).limit(limit).offset(offset)
        )
    ).scalars().all()
    return {
        "items": [_serialize_invitation(row) for row in rows],
        "total": total or 0,
    }


@platform_router.post("", status_code=201, tags=["Platform Invitations"])
async def create_invitation(
    payload: InvitationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    invitation = await _create_invitation(
        db,
        school_name=payload.school_name,
        institution_type_code=payload.institution_type_code,
        section=payload.section,
        city=payload.city,
        admin_name=payload.admin_name,
        email=str(payload.email),
        whatsapp=payload.whatsapp,
        created_by=current_user["id"],
    )
    await db.commit()
    await db.refresh(invitation)
    return _serialize_invitation(invitation)


@platform_router.post("/{invitation_id}/resend", tags=["Platform Invitations"])
async def resend_invitation(
    invitation_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    invitation = await db.get(SchoolInvitation, invitation_id)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found")
    if invitation.status != "PENDING":
        raise HTTPException(status_code=409, detail="Only pending invitations can be resent")

    now = datetime.now(timezone.utc)
    if invitation.expires_at <= now:
        communication = await load_platform_communication_settings(db)
        invitation.expires_at = now + timedelta(
            days=communication["invitation_expiry_days"]
        )
    await deliver_invitation(db, invitation, resend=True)
    await db.commit()
    await db.refresh(invitation)
    return _serialize_invitation(invitation)


@platform_router.post("/{invitation_id}/revoke", tags=["Platform Invitations"])
async def revoke_invitation(
    invitation_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    invitation = await db.get(SchoolInvitation, invitation_id)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found")
    if invitation.status != "PENDING":
        raise HTTPException(status_code=409, detail="Only pending invitations can be revoked")

    invitation.status = "REVOKED"
    await db.commit()
    await db.refresh(invitation)
    return _serialize_invitation(invitation)


@platform_router.get("/requests", tags=["Platform Invitations"])
async def list_registration_requests(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    q: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    _require_platform_admin(current_user)

    conditions = []
    if status_filter:
        conditions.append(SchoolRegistrationRequest.status == status_filter.upper())
    if q:
        pattern = f"%{q.strip().lower()}%"
        conditions.append(
            or_(
                func.lower(SchoolRegistrationRequest.school_name).like(pattern),
                func.lower(SchoolRegistrationRequest.admin_name).like(pattern),
                func.lower(SchoolRegistrationRequest.email).like(pattern),
                func.lower(SchoolRegistrationRequest.whatsapp).like(pattern),
            )
        )

    base = select(SchoolRegistrationRequest)
    if conditions:
        base = base.where(*conditions)

    total = await db.scalar(select(func.count()).select_from(base.subquery()))
    rows = (
        await db.execute(
            base.order_by(SchoolRegistrationRequest.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    ).scalars().all()
    return {
        "items": [_serialize_request(row) for row in rows],
        "total": total or 0,
    }


@platform_router.post(
    "/requests/{request_id}/invite", status_code=201, tags=["Platform Invitations"]
)
async def invite_from_request(
    request_id: int,
    payload: Optional[InvitationFromRequest] = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    registration_request = await db.get(SchoolRegistrationRequest, request_id)
    if registration_request is None:
        raise HTTPException(status_code=404, detail="Registration request not found")
    if registration_request.status != "PENDING":
        raise HTTPException(
            status_code=409,
            detail="Only pending registration requests can be invited",
        )

    invitation = await _create_invitation(
        db,
        school_name=registration_request.school_name,
        institution_type_code=(
            (payload.institution_type_code if payload else None)
            or registration_request.institution_type_code
        ),
        section=(payload.section if payload and payload.section else registration_request.section),
        city=registration_request.city,
        admin_name=registration_request.admin_name,
        email=registration_request.email,
        whatsapp=registration_request.whatsapp,
        created_by=current_user["id"],
        registration_request_id=registration_request.id,
    )
    registration_request.status = "INVITED"
    registration_request.reviewed_by = current_user["id"]
    registration_request.reviewed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(invitation)
    return _serialize_invitation(invitation)


@platform_router.post(
    "/requests/{request_id}/reject", tags=["Platform Invitations"]
)
async def reject_registration_request(
    request_id: int,
    payload: Optional[RegistrationRequestDecision] = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    registration_request = await db.get(SchoolRegistrationRequest, request_id)
    if registration_request is None:
        raise HTTPException(status_code=404, detail="Registration request not found")
    if registration_request.status not in ("PENDING", "INVITED"):
        raise HTTPException(status_code=409, detail="Request has already been decided")

    registration_request.status = "REJECTED"
    registration_request.review_notes = (
        payload.reason if payload and payload.reason else "Rejected by platform administrator"
    )
    registration_request.reviewed_by = current_user["id"]
    registration_request.reviewed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(registration_request)
    return _serialize_request(registration_request)
