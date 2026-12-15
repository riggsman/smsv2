"""Notification emails (platform SUPER_ADMIN only), mounted at /api/v1/platform.

Addresses that receive system event emails (database backups ready / deleted,
restores...) in addition to the platform administrators' own email.

    GET    /notification-recipients              the list, the administrators and whether email works
    POST   /notification-recipients              add an address {email, name}
    PATCH  /notification-recipients/{id}         {name?, enabled?}
    DELETE /notification-recipients/{id}
    POST   /notification-recipients/{id}/test    send a test email now
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.db.models.identity import User
from app.db.models.system_notifications import SystemNotificationRecipient
from app.modules.access.service import record_authorization_audit
from app.modules.backups.router import require_platform_admin
from app.modules.invitations.service import (
    _deliver_email,
    load_platform_communication_settings,
    system_email_html,
)

router = APIRouter()
MAX_RECIPIENTS = 50


def _error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message, "details": None})


def _iso(value: Optional[datetime]) -> Optional[str]:
    if value is None:
        return None
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()


def _serialize(row: SystemNotificationRecipient) -> dict:
    return {
        "id": row.id,
        "email": row.email,
        "name": row.name,
        "enabled": row.enabled,
        "created_at": _iso(row.created_at),
        "last_sent_at": _iso(row.last_sent_at),
        "last_status": row.last_status,
        "last_error": row.last_error,
        "last_subject": row.last_subject,
    }


async def _audit(db: AsyncSession, admin: dict, action: str, row: SystemNotificationRecipient, new: Optional[dict] = None) -> None:
    await record_authorization_audit(
        db,
        actor_id=int(admin["id"]),
        action=action,
        entity_type="system_notification_recipient",
        entity_id=str(row.id),
        new_value=new or {"email": row.email, "enabled": row.enabled},
    )


async def _get(db: AsyncSession, recipient_id: int) -> SystemNotificationRecipient:
    row = await db.get(SystemNotificationRecipient, recipient_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Recipient not found")
    return row


@router.get("/notification-recipients", tags=["Notification Emails"])
async def list_recipients(db: AsyncSession = Depends(get_db), _admin: dict = Depends(require_platform_admin)):
    rows = (await db.scalars(select(SystemNotificationRecipient).order_by(SystemNotificationRecipient.created_at))).all()
    admins = (
        await db.scalars(select(User).where(User.user_type == "PLATFORM", User.status == "ACTIVE").order_by(User.name))
    ).all()
    communication = await load_platform_communication_settings(db)
    sender = (settings.SMTP_FROM_EMAIL or "").lower()
    return {
        "items": [_serialize(row) for row in rows],
        "administrators": [
            {
                "id": admin.id,
                "name": admin.name,
                "email": admin.email,
                # Gmail files mail an account sends to itself under Sent, not the inbox.
                "same_as_sender": bool(admin.email and sender and admin.email.lower() == sender),
            }
            for admin in admins
        ],
        "email_enabled": communication["email_enabled"],
        "smtp_configured": bool(settings.SMTP_USERNAME and settings.SMTP_PASSWORD),
        "sender_email": settings.SMTP_FROM_EMAIL or None,
        "events": [
            "A database backup is ready to download, or failed",
            "A backup was downloaded and deleted from the server",
            "A backup was deleted without download, or removed automatically",
            "The database was restored",
        ],
    }


class RecipientCreate(BaseModel):
    email: EmailStr
    name: Optional[str] = Field(None, max_length=120)


@router.post("/notification-recipients", status_code=201, tags=["Notification Emails"])
async def add_recipient(payload: RecipientCreate, db: AsyncSession = Depends(get_db), admin: dict = Depends(require_platform_admin)):
    email = str(payload.email).strip().lower()
    exists = await db.scalar(select(SystemNotificationRecipient.id).where(func.lower(SystemNotificationRecipient.email) == email))
    if exists:
        raise _error(409, "RECIPIENT_EXISTS", "This email address is already in the list.")
    count = await db.scalar(select(func.count()).select_from(SystemNotificationRecipient))
    if (count or 0) >= MAX_RECIPIENTS:
        raise _error(409, "TOO_MANY_RECIPIENTS", f"At most {MAX_RECIPIENTS} addresses can be registered.")
    row = SystemNotificationRecipient(email=email, name=(payload.name or "").strip() or None, enabled=True, created_by=int(admin["id"]))
    db.add(row)
    await db.flush()
    await _audit(db, admin, "PLATFORM_NOTIFICATION_RECIPIENT_ADD", row)
    await db.commit()
    await db.refresh(row)
    return _serialize(row)


class RecipientUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=120)
    enabled: Optional[bool] = None


@router.patch("/notification-recipients/{recipient_id}", tags=["Notification Emails"])
async def update_recipient(
    recipient_id: int,
    payload: RecipientUpdate,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_platform_admin),
):
    row = await _get(db, recipient_id)
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes:
        row.name = (changes["name"] or "").strip() or None
    if changes.get("enabled") is not None:
        row.enabled = bool(changes["enabled"])
    await _audit(db, admin, "PLATFORM_NOTIFICATION_RECIPIENT_UPDATE", row, {"email": row.email, **changes})
    await db.commit()
    await db.refresh(row)
    return _serialize(row)


@router.delete("/notification-recipients/{recipient_id}", tags=["Notification Emails"])
async def delete_recipient(recipient_id: int, db: AsyncSession = Depends(get_db), admin: dict = Depends(require_platform_admin)):
    row = await _get(db, recipient_id)
    await _audit(db, admin, "PLATFORM_NOTIFICATION_RECIPIENT_REMOVE", row)
    await db.delete(row)
    await db.commit()
    return {"id": recipient_id, "deleted": True}


@router.post("/notification-recipients/{recipient_id}/test", tags=["Notification Emails"])
async def test_recipient(recipient_id: int, db: AsyncSession = Depends(get_db), admin: dict = Depends(require_platform_admin)):
    row = await _get(db, recipient_id)
    communication = await load_platform_communication_settings(db)
    subject = f"{communication['sender_name']}: test notification"
    body = (
        "This is a test of the system notification emails. This address will receive emails when a database "
        "backup is ready, downloaded or deleted, and when the database is restored."
    )
    result = await _deliver_email(
        row.email,
        subject,
        f"{body}\n\n{communication['sender_name']}",
        system_email_html("Test notification", body, communication["sender_name"], f"{settings.FRONTEND_URL.rstrip('/')}/platform/configuration"),
    )
    row.last_sent_at = datetime.now(timezone.utc)
    row.last_status = result["status"]
    row.last_error = result.get("error")
    row.last_subject = subject[:255]
    await db.commit()
    await db.refresh(row)
    return {"delivery": result, "recipient": _serialize(row)}
