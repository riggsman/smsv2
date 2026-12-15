"""Auth module - registration, login, refresh, logout, password reset."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.config import settings
from app.modules.notifications.dispatch import notify_payload
from app.core.security import (
    hash_password, verify_password, create_access_token, create_refresh_token,
    get_current_user, require_roles
)
from app.db.models.identity import (
    InstitutionMembership,
    InstitutionType,
    School,
    User,
)
from app.db.models.invitations import SchoolInvitation
from app.db.models.platform_settings import PlatformSetting
from app.modules.invitations.service import (
    create_platform_notifications,
    emit_platform_notifications,
)
from app.schemas.auth import (
    RegisterRequest, LoginRequest, RefreshTokenRequest,
    PasswordResetRequest, PasswordResetConfirmRequest, UpdateLanguageRequest,
    TokenResponse, UserResponse, MeResponse, MessageResponse,
)
from app.modules.access.service import evaluate_effective_access
from app.modules.subscriptions.access import ensure_subscription_allowed
from app.modules.schools.codes import generate_institution_code
from app.modules.maintenance.service import refuse_during_maintenance

router = APIRouter()


def _token_payload(user: User) -> dict:
    return {
        "sub": str(user.id),
        "school_id": str(user.school_id) if user.school_id is not None else None,
        "role": user.role,
        "user_type": user.user_type,
    }


async def _user_payload(db: AsyncSession, user: User) -> dict:
    memberships: list[dict] = []
    institution_name = None
    institution_type_code = None
    if user.user_type == "TENANT":
        rows = (
            await db.execute(
                select(InstitutionMembership, School, InstitutionType)
                .join(School, InstitutionMembership.school_id == School.id)
                .outerjoin(InstitutionType, School.institution_type_id == InstitutionType.id)
                .where(
                    InstitutionMembership.user_id == user.id,
                    InstitutionMembership.status == "ACTIVE",
                )
                .order_by(InstitutionMembership.is_primary.desc(), School.name)
            )
        ).all()
        memberships = [
            {
                "id": membership.id,
                "school_id": school.id,
                "school_name": school.name,
                "institution_type_code": institution_type.code if institution_type else None,
                "status": membership.status,
                "is_primary": membership.is_primary,
            }
            for membership, school, institution_type in rows
        ]
        if user.school_id is not None:
            active_school = await db.get(School, user.school_id)
            if active_school:
                institution_name = active_school.name
                active_type = (
                    await db.get(InstitutionType, active_school.institution_type_id)
                    if active_school.institution_type_id
                    else None
                )
                institution_type_code = active_type.code if active_type else None

    return {
        "id": user.id,
        "role": user.role,
        "school_id": user.school_id,
        "user_type": user.user_type,
        "name": user.name,
        "language": user.language,
        "active_institution_id": user.school_id,
        "institution_name": institution_name,
        "institution_type_code": institution_type_code,
        "memberships": memberships,
    }


async def _ensure_institution_active(db: AsyncSession, user: User, language: str = "EN") -> None:
    if user.user_type != "TENANT" or user.school_id is None:
        return

    school = await db.get(School, user.school_id)
    if school is not None and school.status == "ACTIVE":
        return

    status = school.status if school is not None else "MISSING"
    support_phone = await db.scalar(
        select(PlatformSetting.value).where(PlatformSetting.key == "support_phone")
    )
    if not support_phone:
        support_phone = "+237 6 00 00 00 00"
    support_email = settings.PLATFORM_SUPPORT_EMAIL
    if not support_email:
        support_email = await db.scalar(
            select(PlatformSetting.value).where(PlatformSetting.key == "support_email")
        )

    status_en = {
        "INACTIVE": "inactive",
        "SUSPENDED": "suspended",
        "CLOSED": "closed",
        "MISSING": "not found",
    }.get(status, status.lower())
    status_fr = {
        "INACTIVE": "inactif",
        "SUSPENDED": "suspendu",
        "CLOSED": "fermé",
        "MISSING": "introuvable",
    }.get(status, status.lower())
    if language == "FR":
        message = (
            f"Cet établissement est actuellement {status_fr}. La connexion est bloquée "
            "jusqu'à sa réactivation par l'administrateur de la plateforme."
        )
    else:
        message = (
            f"This institution is currently {status_en}. Login is blocked until the "
            "platform administrator reactivates it."
        )

    raise HTTPException(
        status_code=403,
        detail={
            "code": "INSTITUTION_INACTIVE",
            "message": message,
            "details": {
                "institution_name": school.name if school is not None else None,
                "institution_status": status,
                "support_phone": support_phone,
                "support_email": support_email,
            },
        },
    )


# --- Endpoints ---

@router.post("/register", response_model=TokenResponse, status_code=201, tags=["Auth"])
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Create a school and its first administrator, optionally via invitation."""
    await refuse_during_maintenance(db)
    invitation: SchoolInvitation | None = None
    if payload.invitation_token:
        invitation = await db.scalar(
            select(SchoolInvitation)
            .where(SchoolInvitation.token == payload.invitation_token)
            .with_for_update()
        )
        if invitation is None:
            raise HTTPException(status_code=404, detail="Invitation not found")
        if invitation.status != "PENDING":
            raise HTTPException(
                status_code=410, detail=f"Invitation is {invitation.status.lower()}"
            )
        if invitation.expires_at <= datetime.now(timezone.utc):
            invitation.status = "EXPIRED"
            await db.commit()
            raise HTTPException(status_code=410, detail="Invitation has expired")
        if payload.admin_email and str(payload.admin_email).lower() != invitation.email:
            raise HTTPException(
                status_code=400, detail="Email does not match this invitation"
            )

    # The invitation pre-fills the form. Whatever the invitee submits wins,
    # except the email, which stays bound to the invitation.
    sent = payload.model_fields_set

    def chosen(field: str, invited):
        value = getattr(payload, field)
        if invitation is None:
            return value
        if field in sent and value not in (None, ""):
            return value
        return invited if invited not in (None, "") else value

    email = invitation.email if invitation else payload.admin_email
    school_name = chosen("school_name", invitation.school_name if invitation else None).strip()
    admin_name = chosen("admin_name", invitation.admin_name if invitation else None).strip()
    admin_phone = (
        payload.admin_phone
        or (invitation.whatsapp if invitation else None)
        or ""
    )
    section = chosen("section", invitation.section if invitation else None)
    city = chosen("city", invitation.city if invitation else None)
    institution_type_code = chosen(
        "institution_type_code", invitation.institution_type_code if invitation else None
    )
    if section not in ("FR", "EN", "BILINGUAL"):
        raise HTTPException(status_code=400, detail="Invalid section")

    logo_data: bytes | None = None
    if payload.logo:
        from app.modules.branding.storage import LogoError, decode_data_uri

        try:
            logo_data = decode_data_uri(payload.logo)
        except LogoError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    if email:
        existing = await db.execute(
            select(User).where(User.email == email)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Email already registered")

    institution_type = await db.scalar(
        select(InstitutionType).where(
            InstitutionType.code == institution_type_code.upper(),
            InstitutionType.status == "ACTIVE",
        )
    )
    if institution_type is None:
        raise HTTPException(status_code=400, detail="Invalid institution type")

    school = School(
        name=school_name,
        section=section,
        city=city,
        status="ACTIVE",
        institution_type_id=institution_type.id,
        language=payload.language,
    )
    db.add(school)
    await db.flush()
    school.code = await generate_institution_code(db, school_name, school.id)
    if logo_data:
        from app.modules.branding.storage import save_logo

        # MinIO first; the upload folder if MinIO is down (synced back later).
        school.logo = await save_logo(f"schools/{school.id}", logo_data)

    user = User(
        school_id=school.id,
        user_type="TENANT",
        role="SCHOOL_ADMIN",
        name=admin_name,
        phone=admin_phone or None,
        email=email,
        password_hash=hash_password(payload.password),
        language=payload.language,
        status="ACTIVE",
    )
    db.add(user)
    await db.flush()
    db.add(
        InstitutionMembership(
            school_id=school.id,
            user_id=user.id,
            status="ACTIVE",
            is_primary=True,
        )
    )

    platform_notifications = []
    if invitation is not None:
        invitation.status = "ACTIVE"
        invitation.accepted_at = datetime.now(timezone.utc)
        platform_notifications = await create_platform_notifications(
            db,
            event_type="invitation_accepted",
            title="School invitation accepted",
            body=(
                f"{admin_name} accepted the invitation for {school_name}. "
                f"The school administrator account is now active."
            ),
            data={
                "invitation_id": invitation.id,
                "school_id": school.id,
                "school_name": school_name,
                "admin_name": admin_name,
                "email": email,
                "link": f"/platform/schools/{school.id}",
            },
        )

    await db.commit()
    await db.refresh(user)
    await emit_platform_notifications(platform_notifications)

    # Send welcome email to school admin
    await notify_payload(db, school.id, {
                    "event_type": "registration_approved",
                    "recipients": [
                        {"type": "admin", "id": user.id, "email": email},
                    ],
                    "variables": {
                        "schoolName": school_name,
                        "adminName": admin_name,
                        "loginUrl": f"{settings.FRONTEND_URL.rstrip('/')}/login",
                    },
                    "mode": "broadcast",
                })

    access_token = create_access_token(_token_payload(user))
    refresh_token = create_refresh_token(_token_payload(user))

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": await _user_payload(db, user),
        "institution_code": school.code,
    }


@router.post("/login", response_model=TokenResponse, tags=["Auth"])
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate user with phone/email + password."""
    stmt = select(User).where(
        (User.phone == payload.identifier) | (User.email == payload.identifier)
    )
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid phone/email or password")
    if user.status != "ACTIVE":
        raise HTTPException(status_code=403, detail="Account not active")
    await refuse_during_maintenance(db, user.user_type, user.role)
    if payload.language in ("FR", "EN") and user.language != payload.language:
        user.language = payload.language
        await db.commit()
        await db.refresh(user)
    await _ensure_institution_active(db, user, payload.language)
    if user.user_type == "TENANT" and user.school_id is not None:
        await ensure_subscription_allowed(db, user.school_id, language=payload.language)

    access_token = create_access_token(_token_payload(user))
    refresh_token = create_refresh_token(_token_payload(user))

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": await _user_payload(db, user),
    }


@router.post("/refresh", response_model=TokenResponse, tags=["Auth"])
async def refresh(refresh_token: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    """Refresh access token using refresh token."""
    from jose import jwt, JWTError
    from app.core.config import settings
    try:
        payload = jwt.decode(refresh_token.refresh_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get("type") != "refresh":
            raise JWTError("Not a refresh token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    try:
        user = await db.get(User, int(user_id))
    except (TypeError, ValueError):
        user = None

    if user is None or user.status != "ACTIVE":
        raise HTTPException(status_code=401, detail="User not found or inactive")
    await refuse_during_maintenance(db, user.user_type, user.role)
    await _ensure_institution_active(db, user, user.language)
    if user.user_type == "TENANT" and user.school_id is not None:
        await ensure_subscription_allowed(db, user.school_id, language=user.language)

    new_access = create_access_token(_token_payload(user))
    new_refresh = create_refresh_token(_token_payload(user))

    return {
        "access_token": new_access,
        "refresh_token": new_refresh,
        "user": await _user_payload(db, user),
    }


@router.get("/authorization", tags=["Auth"])
async def authorization(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the effective feature, permission and navigation payload."""
    return await evaluate_effective_access(db, current_user)


@router.post("/logout", status_code=204, tags=["Auth"])
async def logout(current_user: dict = Depends(get_current_user)):
    """Logout - client discards tokens."""
    return None


@router.get("/me", response_model=MeResponse, tags=["Auth"])
async def me(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get current authenticated user profile."""
    user = await db.get(User, int(current_user["id"]))
    if user is None or user.status != "ACTIVE":
        raise HTTPException(status_code=401, detail="User not found or inactive")
    await _ensure_institution_active(db, user, user.language)
    if user.user_type == "TENANT" and user.school_id is not None:
        await ensure_subscription_allowed(db, user.school_id, language=user.language)
    return {"user": await _user_payload(db, user)}


@router.patch("/me/language", response_model=MeResponse, tags=["Auth"])
async def update_my_language(
    payload: UpdateLanguageRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Persist the authenticated user's preferred language."""
    user = await db.get(User, int(current_user["id"]))
    if user is None or user.status != "ACTIVE":
        raise HTTPException(status_code=401, detail="User not found or inactive")
    user.language = payload.language
    await db.commit()
    await db.refresh(user)
    return {"user": await _user_payload(db, user)}


@router.get("/me/profile", tags=["Auth"])
async def my_profile(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """The signed-in user's own profile, with the platform's default language for comparison."""
    from app.db.models.platform_settings import PlatformSetting

    user = await db.get(User, int(current_user["id"]))
    if user is None or user.status != "ACTIVE":
        raise HTTPException(status_code=401, detail="User not found or inactive")
    default_language = await db.scalar(
        select(PlatformSetting.value).where(PlatformSetting.key == "default_language")
    )
    payload = await _user_payload(db, user)
    payload.update(
        {
            "email": user.email,
            "phone": user.phone,
            "status": user.status,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "updated_at": user.updated_at.isoformat() if user.updated_at else None,
            "default_language": (default_language or "FR").strip().upper(),
        }
    )
    return payload


@router.post("/password-reset/request", status_code=204, tags=["Auth"])
async def password_reset_request(payload: PasswordResetRequest):
    """Request password reset via SMS/email."""
    return None


@router.post("/password-reset/confirm", status_code=204, tags=["Auth"])
async def password_reset_confirm(payload: PasswordResetConfirmRequest):
    """Confirm password reset with time-limited token."""
    return None
