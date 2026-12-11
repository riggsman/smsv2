"""Invitation delivery and platform notification helpers."""

import asyncio
import logging
from html import escape
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.email import EmailAdapter
from app.core.config import settings
from app.db.models.identity import User
from app.db.models.invitations import PlatformNotification, SchoolInvitation
from app.db.models.platform_settings import PlatformSetting
from app.modules.notifications.socket_server import send_notification_to_user

logger = logging.getLogger(__name__)

SETTING_FALLBACKS = {
    "invitation_expiry_days": "7",
    "email_enabled": "true",
    "sms_enabled": "false",
    "whatsapp_enabled": "false",
    "notification_sender_name": "EduSphere",
}


def _is_enabled(value: Optional[str], default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in ("true", "1", "yes", "on")


def _delivery(channel: str, status: str, recipient: Optional[str] = None, error: Optional[str] = None) -> dict[str, Any]:
    entry: dict[str, Any] = {"channel": channel, "status": status}
    if recipient:
        entry["recipient"] = recipient
    if error:
        entry["error"] = error
    return entry


def _send_email_sync(
    to_email: str,
    subject: str,
    body: str,
    body_html: Optional[str] = None,
) -> tuple[bool, Optional[str]]:
    adapter = EmailAdapter(
        smtp_host=settings.SMTP_HOST,
        smtp_port=settings.SMTP_PORT,
        smtp_username=settings.SMTP_USERNAME,
        smtp_password=settings.SMTP_PASSWORD,
        smtp_use_tls=settings.SMTP_USE_TLS,
        from_email=settings.SMTP_FROM_EMAIL,
        from_name=settings.SMTP_FROM_NAME,
    )
    ok = adapter.send(to_email=to_email, subject=subject, body_text=body, body_html=body_html)
    return (True, None) if ok else (False, "Email delivery failed")


async def _deliver_email(
    to_email: str,
    subject: str,
    body: str,
    body_html: Optional[str] = None,
) -> dict[str, Any]:
    if not settings.SMTP_USERNAME or not settings.SMTP_PASSWORD:
        return _delivery("email", "skipped", to_email, "SMTP credentials are not configured")
    try:
        ok, error = await asyncio.to_thread(_send_email_sync, to_email, subject, body, body_html)
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Platform email delivery failed")
        return _delivery("email", "failed", to_email, str(exc))
    return _delivery("email", "sent" if ok else "failed", to_email, error)


async def load_platform_communication_settings(db: AsyncSession) -> dict[str, Any]:
    result = await db.execute(
        select(PlatformSetting).where(
            PlatformSetting.key.in_(
                [
                    "invitation_expiry_days",
                    "email_enabled",
                    "sms_enabled",
                    "whatsapp_enabled",
                    "notification_sender_name",
                ]
            )
        )
    )
    values = {row.key: row.value for row in result.scalars().all()}

    try:
        expiry_days = int(values.get("invitation_expiry_days") or SETTING_FALLBACKS["invitation_expiry_days"])
    except (TypeError, ValueError):
        expiry_days = 7
    expiry_days = max(1, min(90, expiry_days))

    return {
        "invitation_expiry_days": expiry_days,
        "email_enabled": _is_enabled(values.get("email_enabled"), True),
        "sms_enabled": _is_enabled(values.get("sms_enabled"), False),
        "whatsapp_enabled": _is_enabled(values.get("whatsapp_enabled"), False),
        "sender_name": values.get("notification_sender_name")
        or SETTING_FALLBACKS["notification_sender_name"],
    }


async def create_platform_notifications(
    db: AsyncSession,
    *,
    event_type: str,
    title: str,
    body: str,
    data: dict[str, Any],
    external_subject: Optional[str] = None,
) -> list[tuple[int, PlatformNotification]]:
    """Persist one in-app notification per active platform administrator."""
    communication = await load_platform_communication_settings(db)
    admins = (
        await db.execute(
            select(User).where(User.user_type == "PLATFORM", User.status == "ACTIVE")
        )
    ).scalars().all()

    created: list[tuple[int, PlatformNotification]] = []
    for admin in admins:
        delivery: list[dict[str, Any]] = [_delivery("inapp", "sent")]

        if communication["email_enabled"] and admin.email:
            delivery.append(
                await _deliver_email(
                    admin.email,
                    external_subject or title,
                    f"{body}\n\n{communication['sender_name']}",
                )
            )

        for channel in ("sms", "whatsapp"):
            if not communication[f"{channel}_enabled"]:
                continue
            if not admin.phone:
                delivery.append(_delivery(channel, "skipped", None, "Administrator has no phone number"))
            else:
                delivery.append(
                    _delivery(channel, "skipped", admin.phone, "Provider is not configured")
                )

        notification = PlatformNotification(
            user_id=admin.id,
            event_type=event_type,
            title=title,
            body=body,
            data=data,
            delivery=delivery,
        )
        db.add(notification)
        created.append((admin.id, notification))

    await db.flush()
    return created


async def emit_platform_notifications(
    rows: list[tuple[int, PlatformNotification]]
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    for user_id, notification in rows:
        await send_notification_to_user(
            user_id,
            {
                "id": str(notification.id),
                "message_id": f"platform-{notification.id}",
                "event_type": notification.event_type,
                "title": notification.title,
                "message": notification.body,
                "body": notification.body,
                "data": notification.data or {},
                "timestamp": now,
            },
        )


def invitation_url(token: str) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}/register?invitation={token}"


async def deliver_invitation(
    db: AsyncSession,
    invitation: SchoolInvitation,
    *,
    resend: bool = False,
) -> list[dict[str, Any]]:
    communication = await load_platform_communication_settings(db)
    url = invitation_url(invitation.token)
    sender_name = communication["sender_name"]
    subject = f"{'Reminder: ' if resend else ''}Your {sender_name} invitation"
    safe_name = escape(invitation.admin_name)
    safe_school = escape(invitation.school_name)
    safe_url = escape(url, quote=True)
    safe_sender = escape(sender_name)
    expires = invitation.expires_at.strftime("%Y-%m-%d %H:%M UTC")
    body = (
        f"Hello {invitation.admin_name},\n\n"
        f"An account invitation is ready for {invitation.school_name} on {sender_name}.\n\n"
        f"Open this link to complete registration:\n{url}\n\n"
        f"This invitation expires on {expires}.\n\n"
        f"If you did not request this invitation, you can ignore this email.\n\n"
        f"{sender_name}"
    )
    body_html = (
        "<html><body style=\"font-family:Arial,sans-serif;font-size:14px;color:#222;\">"
        f"<p>Hello {safe_name},</p>"
        f"<p>An account invitation is ready for <strong>{safe_school}</strong> on {safe_sender}.</p>"
        f"<p><a href=\"{safe_url}\">Complete registration</a></p>"
        f"<p>This invitation expires on {escape(expires)}.</p>"
        "<p>If you did not request this invitation, you can ignore this email.</p>"
        f"<p>{safe_sender}</p>"
        "</body></html>"
    )

    delivery: list[dict[str, Any]] = []
    if communication["email_enabled"]:
        delivery.append(await _deliver_email(invitation.email, subject, body, body_html))
    else:
        delivery.append(_delivery("email", "skipped", invitation.email, "Email delivery is disabled"))

    if communication["whatsapp_enabled"] and invitation.whatsapp:
        delivery.append(
            _delivery("whatsapp", "skipped", invitation.whatsapp, "Provider is not configured")
        )
    if communication["sms_enabled"] and invitation.whatsapp:
        delivery.append(
            _delivery("sms", "skipped", invitation.whatsapp, "Provider is not configured")
        )

    invitation.delivery = delivery
    invitation.last_sent_at = datetime.now(timezone.utc)
    return delivery
