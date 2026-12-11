"""Notifications module — Multi-channel engine (SRS v1.1).

New endpoints only — no existing routes modified.
- Ordered Fallback mode: try channels in order, stop on first success
- Broadcast mode: send to all activated channels
- Template rendering with {{variables}}
- Immutable audit logging to notification_logs
- Email delivery via SMTP adapter
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.core.tenant import get_tenant_context
from app.db.models.notifications import (
    NotificationSetting,
    NotificationTemplate,
    NotificationLog,
    InAppNotification,
)
from app.db.models.identity import User, School
from app.schemas.notifications import (
    NotificationSettingsRequest,
    NotificationTemplateRequest,
    NotificationSendRequest,
    NotificationLogsFilterRequest,
    NotificationSettingsResponse,
    NotificationTemplateResponse,
    NotificationSendResponse,
    NotificationLogResponse,
    NotificationLogListResponse,
)
from app.modules.notifications.dispatch import dispatch_event
from app.modules.notifications.smtp import (
    get_smtp_config,
    resolve_notification_overrides,
    smtp_is_configured,
    smtp_password_is_configured,
    smtp_status,
)

router = APIRouter()


def _settings_response(setting: NotificationSetting) -> NotificationSettingsResponse:
    """Return effective settings without exposing stored credentials."""
    data = NotificationSettingsResponse.model_validate(setting).model_dump()
    smtp = get_smtp_config(setting)
    password_configured = smtp_password_is_configured(setting)
    data.update(
        {
            "smtp_host": smtp["host"],
            "smtp_port": smtp["port"],
            "smtp_username": smtp["username"],
            "smtp_password": "********" if password_configured else None,
            "smtp_use_tls": smtp["use_tls"],
            "smtp_from_email": smtp["from_email"],
            "smtp_from_name": smtp["from_name"],
            "smtp_configured": smtp_is_configured(setting),
            "smtp_password_configured": password_configured,
            "smtp_status": smtp_status(setting),
            "sms_webhook_configured": bool(setting.sms_webhook_url),
            "whatsapp_webhook_configured": bool(setting.whatsapp_webhook_url),
        }
    )
    return NotificationSettingsResponse(**data)


# ============================================================
# SETTINGS
# ============================================================

@router.post("/settings", response_model=NotificationSettingsResponse, status_code=201, tags=["Notifications"])
async def save_notification_settings(
    payload: NotificationSettingsRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Configure notification settings per school (SRS v1.1 FR-11.1 to FR-11.12).
    Role: SCHOOL_ADMIN | PRINCIPAL | SUPER_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    # Upsert: update if exists, create if not
    result = await db.execute(
        select(NotificationSetting).where(NotificationSetting.school_id == school_id)
    )
    setting = result.scalar_one_or_none()
    overrides = resolve_notification_overrides(payload, setting)

    if setting:
        setting.mode = payload.mode
        setting.channel_order = payload.channel_order
        setting.activated_channels = payload.activated_channels
        setting.whatsapp_enabled = payload.whatsapp_enabled
        setting.sms_enabled = payload.sms_enabled
        setting.email_enabled = payload.email_enabled
        setting.inapp_enabled = payload.inapp_enabled
        setting.quiet_hours_start = payload.quiet_hours_start
        setting.quiet_hours_end = payload.quiet_hours_end
        for field, value in overrides.items():
            setattr(setting, field, value)
    else:
        setting = NotificationSetting(
            school_id=school_id,
            mode=payload.mode,
            channel_order=payload.channel_order,
            activated_channels=payload.activated_channels,
            whatsapp_enabled=payload.whatsapp_enabled,
            sms_enabled=payload.sms_enabled,
            email_enabled=payload.email_enabled,
            inapp_enabled=payload.inapp_enabled,
            quiet_hours_start=payload.quiet_hours_start,
            quiet_hours_end=payload.quiet_hours_end,
            **overrides,
        )
        db.add(setting)

    await db.commit()
    await db.refresh(setting)
    return _settings_response(setting)


@router.get("/settings", response_model=NotificationSettingsResponse, tags=["Notifications"])
async def get_notification_settings(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get notification settings for the current school."""
    school_id = tenant["school_id"]

    result = await db.execute(
        select(NotificationSetting).where(NotificationSetting.school_id == school_id)
    )
    setting = result.scalar_one_or_none()

    if not setting:
        smtp = get_smtp_config(None)
        password_configured = smtp_password_is_configured(None)
        return NotificationSettingsResponse(
            id=0,
            school_id=school_id,
            mode="ordered_fallback",
            channel_order=["whatsapp", "sms", "email", "inapp"],
            activated_channels=["sms", "inapp"],
            whatsapp_enabled=False,
            sms_enabled=True,
            email_enabled=False,
            inapp_enabled=True,
            smtp_host=smtp["host"],
            smtp_port=smtp["port"],
            smtp_username=smtp["username"],
            smtp_password="********" if password_configured else None,
            smtp_use_tls=smtp["use_tls"],
            smtp_from_email=smtp["from_email"],
            smtp_from_name=smtp["from_name"],
            smtp_configured=smtp_is_configured(None),
            smtp_password_configured=password_configured,
            smtp_status=smtp_status(None),
            sms_webhook_url=None,
            whatsapp_webhook_url=None,
            sms_webhook_configured=False,
            whatsapp_webhook_configured=False,
            quiet_hours_start=None,
            quiet_hours_end=None,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

    return _settings_response(setting)


# ============================================================
# TEMPLATES
# ============================================================

@router.post("/templates", response_model=NotificationTemplateResponse, status_code=201, tags=["Notifications"])
async def create_notification_template(
    payload: NotificationTemplateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create a notification template (FR/EN). Role: SCHOOL_ADMIN | PRINCIPAL | SUPER_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    template = NotificationTemplate(
        school_id=school_id,
        event_type=payload.event_type,
        channel=payload.channel,
        language=payload.language,
        template_text=payload.template_text,
        is_active=payload.is_active,
    )
    db.add(template)
    await db.commit()
    await db.refresh(template)
    return template


@router.get("/templates", response_model=List[NotificationTemplateResponse], tags=["Notifications"])
async def list_notification_templates(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    event_type: Optional[str] = Query(None),
    channel: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List notification templates for the current school."""
    school_id = tenant["school_id"]
    stmt = select(NotificationTemplate).where(NotificationTemplate.school_id == school_id)
    if event_type:
        stmt = stmt.where(NotificationTemplate.event_type == event_type)
    if channel:
        stmt = stmt.where(NotificationTemplate.channel == channel)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


# ============================================================
# SEND (multi-channel engine: ordered fallback + broadcast)
# ============================================================

@router.post("/send", response_model=NotificationSendResponse, tags=["Notifications"])
async def send_notification(
    payload: NotificationSendRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Send notification via multi-channel engine.
    Mode A - Ordered Fallback: try channels in order, stop on first success.
    Mode B - Broadcast: send to all activated channels.
    (SRS v1.1 FR-11.1 to FR-11.12)"""
    school_id = tenant["school_id"]
    outcome = await dispatch_event(
        db,
        school_id,
        payload.event_type,
        payload.recipients,
        payload.variables,
        payload.mode,
    )

    results = outcome["results"]
    sent_count = sum(1 for item in results if item.get("status") == "sent")
    failed_count = sum(1 for item in results if item.get("status") == "failed")
    if sent_count and failed_count:
        send_status = "partial"
    elif sent_count:
        send_status = "sent"
    elif failed_count:
        send_status = "failed"
    else:
        send_status = "skipped"

    return NotificationSendResponse(
        event_type=payload.event_type,
        status=send_status,
        total_recipients=len(payload.recipients),
        sent_count=sent_count,
        failed_count=failed_count,
        results=results,
        mode_used=outcome["mode"],
    )


# ============================================================
# LOGS
# ============================================================

@router.get("/logs", response_model=NotificationLogListResponse, tags=["Notifications"])
async def get_notification_logs(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    event_type: Optional[str] = Query(None),
    channel: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    """Get notification delivery logs (immutable audit).
    Role: SCHOOL_ADMIN | PRINCIPAL | SUPER_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    stmt = select(NotificationLog).where(NotificationLog.school_id == school_id)

    if event_type:
        stmt = stmt.where(NotificationLog.event_type == event_type)
    if channel:
        stmt = stmt.where(NotificationLog.channel == channel)
    if status:
        stmt = stmt.where(NotificationLog.status == status)
    if from_date:
        stmt = stmt.where(NotificationLog.created_at >= from_date)
    if to_date:
        stmt = stmt.where(NotificationLog.created_at <= to_date)

    stmt = stmt.order_by(desc(NotificationLog.created_at))

    total_result = await db.execute(select(func.count()).select_from(stmt.subquery()))
    total = total_result.scalar() or 0

    stmt = stmt.offset((page - 1) * limit).limit(limit)
    result = await db.execute(stmt)
    items = result.scalars().all()

    return NotificationLogListResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
    )


def _inbox_item(note: InAppNotification) -> dict:
    href = None
    lines = []
    for line in (note.body or "").splitlines():
        if line.startswith("RECEIPT:"):
            href = line.split(":", 1)[1]
        else:
            lines.append(line)
    return {
        "id": note.id,
        "event_type": note.event_type,
        "title": note.title,
        "body": "\n".join(lines).strip(),
        "href": href,
        "read_at": note.read_at.isoformat() if note.read_at else None,
        "created_at": note.created_at.isoformat() if note.created_at else None,
    }


@router.get("/inbox", tags=["Notifications"])
async def list_inbox(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    limit: int = Query(30, ge=1, le=100),
):
    """In-app notices for the signed-in user."""
    school_id = tenant.get("school_id")
    if school_id is None:
        return {"items": [], "unread_count": 0}
    rows = (await db.scalars(
        select(InAppNotification)
        .where(
            InAppNotification.school_id == int(school_id),
            InAppNotification.user_id == int(current_user["user_id"]),
        )
        .order_by(InAppNotification.created_at.desc())
        .limit(limit)
    )).all()
    unread = sum(1 for row in rows if row.read_at is None)
    return {"items": [_inbox_item(row) for row in rows], "unread_count": unread}


@router.post("/inbox/read-all", tags=["Notifications"])
async def mark_inbox_read(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    school_id = tenant.get("school_id")
    if school_id is None:
        return {"updated": 0}
    rows = (await db.scalars(
        select(InAppNotification).where(
            InAppNotification.school_id == int(school_id),
            InAppNotification.user_id == int(current_user["user_id"]),
            InAppNotification.read_at.is_(None),
        )
    )).all()
    now = datetime.now(timezone.utc)
    for row in rows:
        row.read_at = now
    await db.commit()
    return {"updated": len(rows)}


@router.post("/inbox/{notification_id}/read", tags=["Notifications"])
async def mark_inbox_item_read(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    note = await db.get(InAppNotification, notification_id)
    school_id = tenant.get("school_id")
    if note is None or school_id is None or note.school_id != int(school_id) or note.user_id != int(current_user["user_id"]):
        raise HTTPException(status_code=404, detail="Notification not found")
    if note.read_at is None:
        note.read_at = datetime.now(timezone.utc)
        await db.commit()
    return _inbox_item(note)
