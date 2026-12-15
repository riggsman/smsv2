"""Platform configuration settings (platform SUPER_ADMIN only)."""

import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.platform_settings import PlatformSetting
from app.modules.maintenance.service import maintenance_state, on_settings_changed
from app.schemas.platform_settings import (
    PlatformSettingResponse,
    PlatformSettingsResponse,
    PlatformSettingsUpdateRequest,
)

router = APIRouter()


DEFAULT_SETTINGS: Dict[str, Dict[str, Any]] = {
    # General
    "platform_name": {
        "value": "EduSphere",
        "description": "Name shown to platform administrators and on platform communications.",
        "type": "text",
        "max_length": 120,
    },
    "support_email": {
        "value": "support@edusphere.cm",
        "description": "Primary support contact for tenant administrators.",
        "type": "email",
    },
    "support_phone": {
        "value": "+237 6 00 00 00 00",
        "description": "Support phone number shown when an institution cannot be accessed.",
        "type": "text",
        "max_length": 50,
    },
    "default_language": {
        "value": "FR",
        "description": "Default interface language for newly provisioned tenants.",
        "type": "select",
        "options": ["FR", "EN"],
    },
    "timezone": {
        "value": "Africa/Douala",
        "description": "Default timezone used for platform timestamps.",
        "type": "select",
        "options": ["Africa/Douala", "Africa/Lagos", "UTC"],
    },
    "currency": {
        "value": "XAF",
        "description": "Default currency for tenant fee configuration.",
        "type": "select",
        "options": ["XAF", "EUR", "USD"],
    },
    "date_format": {
        "value": "DD/MM/YYYY",
        "description": "Default date presentation across the platform.",
        "type": "select",
        "options": ["DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD"],
    },
    # Tenant management
    "invitation_expiry_days": {
        "value": "7",
        "description": "Number of days a school invitation remains valid.",
        "type": "int",
        "min": 1,
        "max": 90,
    },
    "max_schools": {
        "value": "0",
        "description": "Maximum number of tenant schools. Use 0 for unlimited.",
        "type": "int",
        "min": 0,
        "max": 100000,
    },
    "allow_school_self_registration": {
        "value": "false",
        "description": "Allow schools to submit registration requests from the public site.",
        "type": "bool",
    },
    "auto_activate_schools": {
        "value": "false",
        "description": "Activate new tenant schools without manual platform approval.",
        "type": "bool",
    },
    "default_school_section": {
        "value": "BILINGUAL",
        "description": "Default language section assigned to new schools.",
        "type": "select",
        "options": ["FR", "EN", "BILINGUAL"],
    },
    # Modules
    "module_academics": {
        "value": "true",
        "description": "Allow tenants to use academic structure, grades and report cards.",
        "type": "bool",
    },
    "module_admission": {
        "value": "true",
        "description": "Allow tenants to use admissions and student registration.",
        "type": "bool",
    },
    "module_attendance": {
        "value": "true",
        "description": "Allow tenants to use attendance and timetable features.",
        "type": "bool",
    },
    "module_fees": {
        "value": "true",
        "description": "Allow tenants to use fees, invoices and payments.",
        "type": "bool",
    },
    "module_reports": {
        "value": "true",
        "description": "Allow tenants to use reports and analytics.",
        "type": "bool",
    },
    "module_promotion": {
        "value": "true",
        "description": "Allow tenants to use promotion rules and decisions.",
        "type": "bool",
    },
    "module_university": {
        "value": "false",
        "description": "Allow tenants to use university course enrollment.",
        "type": "bool",
    },
    "module_notifications": {
        "value": "true",
        "description": "Allow tenants to use notification templates and delivery.",
        "type": "bool",
    },
    "module_parent_portal": {
        "value": "true",
        "description": "Allow tenants to use the parent portal.",
        "type": "bool",
    },
    # Access control
    "password_min_length": {
        "value": "8",
        "description": "Minimum password length for platform and tenant accounts.",
        "type": "int",
        "min": 6,
        "max": 32,
    },
    "session_timeout_minutes": {
        "value": "1440",
        "description": "Access token lifetime in minutes.",
        "type": "int",
        "min": 15,
        "max": 10080,
    },
    "max_login_attempts": {
        "value": "5",
        "description": "Failed login attempts allowed before temporary lockout.",
        "type": "int",
        "min": 3,
        "max": 10,
    },
    "lockout_minutes": {
        "value": "15",
        "description": "Duration of a temporary login lockout in minutes.",
        "type": "int",
        "min": 5,
        "max": 120,
    },
    "mfa_required_platform": {
        "value": "false",
        "description": "Require multi-factor authentication for platform administrators.",
        "type": "bool",
    },
    # Academic defaults
    "default_pass_mark": {
        "value": "50",
        "description": "Default pass mark applied to new academic configurations.",
        "type": "int",
        "min": 0,
        "max": 100,
    },
    "attendance_threshold": {
        "value": "75",
        "description": "Default minimum attendance percentage for promotion review.",
        "type": "int",
        "min": 0,
        "max": 100,
    },
    "academic_year_start_month": {
        "value": "9",
        "description": "Deprecated: not used. Set academic year dates on the Academic Calendar page.",
        "type": "int",
        "min": 1,
        "max": 12,
    },
    "grading_scale": {
        "value": "20_POINT",
        "description": "Default grading scale for new tenant configurations.",
        "type": "select",
        "options": ["20_POINT", "100_POINT", "LETTER"],
    },
    "report_card_template": {
        "value": "STANDARD",
        "description": "Default report card template for new tenants.",
        "type": "select",
        "options": ["STANDARD", "COMPETENCY"],
    },
    # Communication
    "email_enabled": {
        "value": "true",
        "description": "Allow email delivery for platform and tenant notifications.",
        "type": "bool",
    },
    "sms_enabled": {
        "value": "false",
        "description": "Allow SMS delivery for tenant notifications.",
        "type": "bool",
    },
    "whatsapp_enabled": {
        "value": "false",
        "description": "Allow WhatsApp delivery for tenant notifications.",
        "type": "bool",
    },
    "notification_sender_name": {
        "value": "EduSphere",
        "description": "Sender name displayed on outbound notifications.",
        "type": "text",
        "max_length": 80,
    },
    "broadcast_notifications": {
        "value": "false",
        "description": "Send notifications through every enabled channel instead of fallback order.",
        "type": "bool",
    },
    "quiet_hours_start": {
        "value": "21:00",
        "description": "Start of the default quiet period for non-urgent notifications.",
        "type": "time",
    },
    "quiet_hours_end": {
        "value": "07:00",
        "description": "End of the default quiet period for non-urgent notifications.",
        "type": "time",
    },
    # System
    "maintenance_mode": {
        "value": "false",
        "description": "Temporarily restrict tenant access while platform maintenance is performed.",
        "type": "bool",
    },
    "maintenance_message": {
        "value": "EduSphere is undergoing scheduled maintenance. Please try again shortly.",
        "description": "Message displayed to users during platform maintenance.",
        "type": "text",
        "max_length": 500,
    },
    "backup_retention_days": {
        "value": "30",
        "description": "Number of days platform backups are retained.",
        "type": "int",
        "min": 7,
        "max": 365,
    },
    "audit_retention_days": {
        "value": "365",
        "description": "Number of days platform audit records are retained.",
        "type": "int",
        "min": 30,
        "max": 3650,
    },
    "health_contact": {
        "value": "ops@edusphere.cm",
        "description": "Contact address for platform health and incident alerts.",
        "type": "email",
    },
}


def _forbid_non_platform(current_user: dict) -> None:
    if current_user.get("user_type") != "PLATFORM" or current_user.get("role") != "SUPER_ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator access required",
        )


def _normalize_bool(value: str) -> str:
    normalized = value.strip().lower()
    if normalized in ("true", "1", "yes", "on"):
        return "true"
    if normalized in ("false", "0", "no", "off"):
        return "false"
    raise ValueError("must be true or false")


def _validate_value(key: str, raw_value: str) -> str:
    definition = DEFAULT_SETTINGS[key]
    value = str(raw_value).strip()
    setting_type = definition["type"]

    if setting_type == "bool":
        return _normalize_bool(value)

    if setting_type == "int":
        try:
            number = int(value)
        except ValueError:
            raise ValueError("must be a whole number")
        if number < definition["min"] or number > definition["max"]:
            raise ValueError(
                f"must be between {definition['min']} and {definition['max']}"
            )
        return str(number)

    if setting_type == "select":
        if value not in definition["options"]:
            raise ValueError(f"must be one of {', '.join(definition['options'])}")
        return value

    if setting_type == "time":
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value):
            raise ValueError("must use HH:MM format")
        return value

    if setting_type == "email":
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("must be a valid email address")
        return value

    max_length = definition.get("max_length", 500)
    if not value:
        raise ValueError("cannot be empty")
    if len(value) > max_length:
        raise ValueError(f"must be at most {max_length} characters")
    return value


def _serialize(row: PlatformSetting) -> PlatformSettingResponse:
    return PlatformSettingResponse.model_validate(row)


async def _ensure_defaults(db: AsyncSession) -> None:
    existing_result = await db.execute(select(PlatformSetting.key))
    existing = set(existing_result.scalars().all())
    missing = [key for key in DEFAULT_SETTINGS if key not in existing]

    if not missing:
        return

    for key in missing:
        definition = DEFAULT_SETTINGS[key]
        db.add(
            PlatformSetting(
                key=key,
                value=definition["value"],
                description=definition["description"],
            )
        )
    await db.commit()


async def _load_settings(db: AsyncSession) -> PlatformSettingsResponse:
    await _ensure_defaults(db)
    result = await db.execute(select(PlatformSetting).order_by(PlatformSetting.key))
    rows = result.scalars().all()
    last_updated_at: Optional[datetime] = max(
        (row.updated_at for row in rows if row.updated_at), default=None
    )
    return PlatformSettingsResponse(
        items=[_serialize(row) for row in rows],
        last_updated_at=last_updated_at,
    )


@router.get("", response_model=PlatformSettingsResponse, tags=["Platform Settings"])
async def get_platform_settings(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Read global platform configuration. Role: platform SUPER_ADMIN."""
    _forbid_non_platform(current_user)
    return await _load_settings(db)


@router.put("", response_model=PlatformSettingsResponse, tags=["Platform Settings"])
async def update_platform_settings(
    payload: PlatformSettingsUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Update global platform configuration. Role: platform SUPER_ADMIN."""
    _forbid_non_platform(current_user)

    unknown = sorted(set(payload.values) - set(DEFAULT_SETTINGS))
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown platform setting(s): {', '.join(unknown)}",
        )

    normalized: Dict[str, str] = {}
    for key, value in payload.values.items():
        try:
            normalized[key] = _validate_value(key, value)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid value for {key}: {exc}",
            )

    previous = await maintenance_state(db, fresh=True)
    await _ensure_defaults(db)
    result = await db.execute(
        select(PlatformSetting).where(PlatformSetting.key.in_(normalized.keys()))
    )
    rows = {row.key: row for row in result.scalars().all()}
    now = datetime.now(timezone.utc)

    for key, value in normalized.items():
        row = rows.get(key)
        if row is None:
            row = PlatformSetting(key=key, description=DEFAULT_SETTINGS[key]["description"])
            db.add(row)
        row.value = value
        row.updated_by = current_user["id"]
        row.updated_at = now

    await db.commit()
    await on_settings_changed(db, previous)
    return await _load_settings(db)


@router.post("/reset", response_model=PlatformSettingsResponse, tags=["Platform Settings"])
async def reset_platform_settings(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Reset global platform configuration to defaults. Role: platform SUPER_ADMIN."""
    _forbid_non_platform(current_user)

    previous = await maintenance_state(db, fresh=True)
    await _ensure_defaults(db)
    result = await db.execute(select(PlatformSetting))
    rows = {row.key: row for row in result.scalars().all()}
    now = datetime.now(timezone.utc)

    for key, definition in DEFAULT_SETTINGS.items():
        row = rows.get(key)
        if row is None:
            row = PlatformSetting(key=key, description=definition["description"])
            db.add(row)
        row.value = definition["value"]
        row.description = definition["description"]
        row.updated_by = current_user["id"]
        row.updated_at = now

    await db.commit()
    await on_settings_changed(db, previous)
    return await _load_settings(db)
