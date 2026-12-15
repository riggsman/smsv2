"""Notification dispatch service (SRS v1.1 multi-channel engine).

Used both by the HTTP route POST /notifications/send and in-process by other
modules. Other modules must not call the HTTP route: it requires a signed-in
user, which internal events do not have.

- Ordered fallback: try channels in order, stop on first success.
- Broadcast: send on every activated channel.
- Every attempt is written to notification_logs.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
from io import BytesIO
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas as pdf_canvas
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.email import EmailAdapter
from app.modules.notifications.smtp import get_smtp_config
from app.db.models.notifications import (
    NotificationLog,
    NotificationSetting,
    NotificationTemplate,
)

logger = logging.getLogger(__name__)

DEFAULT_CHANNEL_ORDER = ["whatsapp", "sms", "email", "inapp"]
DEFAULT_ACTIVATED = ["sms", "inapp"]

DEFAULT_TEMPLATES = {
    "absence_recorded": {
        "FR": "Votre enfant {studentName} est absent en {subject} ({classDisplay}) le {date}. Motif : {reason}.",
        "EN": "Your child {studentName} is absent in {subject} ({classDisplay}) on {date}. Reason: {reason}.",
    },
    "payment_confirmed": {
        "FR": "Paiement confirme de {amount} XAF pour {studentName}. Recu : {receiptNumber}.",
        "EN": "Payment confirmed of {amount} XAF for {studentName}. Receipt: {receiptNumber}.",
    },
    "results_published": {
        "FR": "Les resultats du {term} sont disponibles pour {studentName}. Telechargez le bulletin.",
        "EN": "Results for {term} are available for {studentName}. Download your report card.",
    },
    "promotion_decision": {
        "FR": "Decision de promotion pour {studentName} : {decision}. Motif : {reason}.",
        "EN": "Promotion decision for {studentName}: {decision}. Reason: {reason}.",
    },
    "timetable_changed": {
        "FR": "L'emploi du temps a ete modifie pour {classDisplay}. Consultez votre nouveau planning.",
        "EN": "Timetable changed for {classDisplay}. Check your new schedule.",
    },
    "registration_approved": {
        "FR": "L'inscription de {studentName} a ete approuvee pour l'annee {academicYear}.",
        "EN": "Enrollment for {studentName} approved for {academicYear}.",
    },
    "subscription_expiring": {
        "FR": (
            "L'abonnement de {schoolName} expire le {expiresAt}. "
            "Renouvelez ou changez de formule ici : {renewalUrl}."
        ),
        "EN": (
            "The subscription for {schoolName} expires on {expiresAt}. "
            "Renew or upgrade here: {renewalUrl}."
        ),
    },
    "subscription_expired_soft": {
        "FR": (
            "L'abonnement de {schoolName} a expire. "
            "Renouvelez ou changez de formule pour retablir les telechargements : {renewalUrl}."
        ),
        "EN": (
            "The subscription for {schoolName} has expired. "
            "Renew or upgrade to restore downloads: {renewalUrl}."
        ),
    },
    "subscription_payment_succeeded": {
        "FR": (
            "Paiement d'abonnement confirme de {amount} XAF pour {planName}. "
            "Recu : {receiptNumber}."
        ),
        "EN": (
            "Subscription payment of {amount} XAF confirmed for {planName}. "
            "Receipt: {receiptNumber}."
        ),
    },
    "subscription_payment_failed": {
        "FR": (
            "Le paiement d'abonnement de {amount} XAF a echoue ({failureReason}). "
            "Reessayez ici : {renewalUrl}. Assistance : {supportEmail} / {supportPhone}."
        ),
        "EN": (
            "The subscription payment of {amount} XAF failed ({failureReason}). "
            "Retry here: {renewalUrl}. Support: {supportEmail} / {supportPhone}."
        ),
    },
}


def render_template(text: str, variables: Optional[Dict[str, Any]]) -> str:
    if not variables:
        return text
    result = text
    for key, val in variables.items():
        result = result.replace("{" + key + "}", str(val))
    return result


def post_webhook(url: str, token: Optional[str], payload: Dict[str, Any]) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            return 200 <= response.status < 300
    except Exception as exc:
        logger.warning("Notification webhook delivery failed for %s: %s", parsed.netloc, exc)
        return False


async def get_template(
    db: AsyncSession,
    school_id: int,
    event_type: str,
    channel: str,
    language: str,
) -> Optional[str]:
    """Template from the database for this school, else the built-in default."""
    result = await db.execute(
        select(NotificationTemplate).where(
            and_(
                NotificationTemplate.school_id == school_id,
                NotificationTemplate.event_type == event_type,
                NotificationTemplate.channel == channel,
                NotificationTemplate.language == language,
                NotificationTemplate.is_active == True,  # noqa: E712
            )
        )
    )
    template = result.scalar_one_or_none()
    if template:
        return template.template_text
    return DEFAULT_TEMPLATES.get(event_type, {}).get(language)


def log_notification(
    db: AsyncSession,
    school_id: int,
    event_type: str,
    recipient_type: str,
    recipient_id: Optional[int],
    channel: str,
    status: str,
    provider_id: Optional[str] = None,
    error_message: Optional[str] = None,
) -> None:
    db.add(NotificationLog(
        school_id=school_id,
        event_type=event_type,
        recipient_type=recipient_type,
        recipient_id=recipient_id,
        channel=channel,
        status=status,
        provider_id=provider_id,
        error_message=error_message,
    ))


async def dispatch_channel(
    school_id: int,
    event_type: str,
    channel: str,
    recipient: Dict[str, Any],
    variables: Optional[Dict[str, Any]],
    db: AsyncSession,
) -> bool:
    """Send on one channel. Returns True only when a provider accepted the message."""
    phone = recipient.get("phone")
    email_addr = recipient.get("email")
    language = recipient.get("language") or "FR"
    setting = (await db.execute(
        select(NotificationSetting).where(NotificationSetting.school_id == school_id)
    )).scalar_one_or_none()

    if channel == "inapp":
        return True
    if channel not in ("sms", "whatsapp", "email"):
        return False

    if channel in ("sms", "whatsapp"):
        if not phone or not setting:
            return False
        url = setting.sms_webhook_url if channel == "sms" else setting.whatsapp_webhook_url
        token = setting.sms_webhook_token if channel == "sms" else setting.whatsapp_webhook_token
        if not url:
            return False
        template_text = await get_template(db, school_id, event_type, channel, language)
        if not template_text:
            return False
        payload = {
            "event_type": event_type,
            "channel": channel,
            "school_id": school_id,
            "to": phone,
            "message": render_template(template_text, variables),
            "recipient_type": recipient.get("type", "parent"),
            "recipient_id": recipient.get("id"),
        }
        return await asyncio.to_thread(post_webhook, url, token, payload)

    smtp = get_smtp_config(setting)
    if not email_addr or not smtp["host"]:
        return False

    adapter = EmailAdapter(
        smtp_host=smtp["host"],
        smtp_port=smtp["port"],
        smtp_username=smtp["username"] or "",
        smtp_password=smtp["password"] or "",
        smtp_use_tls=smtp["use_tls"],
        from_email=smtp["from_email"] or "noreply@schoolsystem.local",
        from_name=smtp["from_name"] or "CBS School Management",
    )

    template_text = await get_template(db, school_id, event_type, "email", language)
    if not template_text:
        return False

    text_body = render_template(template_text, variables)
    html_body = f"<html><body><pre>{text_body}</pre></body></html>"
    subject = f"[{smtp['from_name'] or 'CBS'}] {event_type.replace('_', ' ').title()}"

    if event_type in (
        "payment_confirmed",
        "receipt_generated",
        "subscription_payment_succeeded",
    ) and recipient.get("invoice_id"):
        pdf_buffer = BytesIO()
        c = pdf_canvas.Canvas(pdf_buffer, pagesize=letter)
        _, height = letter
        from app.modules.branding.watermark import draw_watermark, school_logo

        draw_watermark(c, await school_logo(db, school_id), *letter)  # school logo behind the receipt
        vars_ = variables or {}
        c.setFont("Helvetica-Bold", 20)
        c.drawString(1 * inch, height - 1 * inch, "RECEIPT")
        c.setFont("Helvetica", 12)
        c.drawString(1 * inch, height - 1.3 * inch, f"Receipt Number: {recipient.get('receipt_number', 'N/A')}")
        c.drawString(1 * inch, height - 1.6 * inch, f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}")
        c.drawString(1 * inch, height - 2.2 * inch, f"School ID: {school_id}")
        c.drawString(1 * inch, height - 2.8 * inch, f"Student ID: {recipient.get('id', 'N/A')}")
        c.drawString(1 * inch, height - 3.4 * inch, "Payment Details:")
        c.drawString(1 * inch, height - 3.8 * inch, f"  Amount: {vars_.get('amount', 0)} XAF")
        c.drawString(1 * inch, height - 4.5 * inch, "  Status: CONFIRMED")
        c.drawString(1 * inch, height - 5.2 * inch, "Thank you for your payment!")
        c.showPage()
        c.save()
        pdf_buffer.seek(0)
        return await asyncio.to_thread(
            adapter.send_with_pdf_attachment,
            email_addr,
            subject,
            text_body,
            pdf_buffer.read(),
            f"receipt_{recipient.get('receipt_id', recipient.get('id'))}.pdf",
            html_body,
        )

    return await asyncio.to_thread(adapter.send, email_addr, subject, text_body, html_body)


async def dispatch_event(
    db: AsyncSession,
    school_id: int,
    event_type: str,
    recipients: List[Dict[str, Any]],
    variables: Optional[Dict[str, Any]] = None,
    mode: Optional[str] = None,
) -> Dict[str, Any]:
    """Deliver one event to each recipient and commit the notification log."""
    setting = (await db.execute(
        select(NotificationSetting).where(NotificationSetting.school_id == school_id)
    )).scalar_one_or_none()

    resolved_mode = mode or (setting.mode if setting else "ordered_fallback")
    channel_order = setting.channel_order if setting else DEFAULT_CHANNEL_ORDER
    activated = setting.activated_channels if setting else DEFAULT_ACTIVATED

    results: List[Dict[str, Any]] = []
    for recipient in recipients:
        recipient_type = recipient.get("type", "parent")
        recipient_id = recipient.get("id")

        if resolved_mode == "broadcast":
            channels = [ch for ch in activated]
            stop_on_success = False
        else:
            channels = [ch for ch in channel_order if ch in activated]
            stop_on_success = True

        for ch in channels:
            success = await dispatch_channel(school_id, event_type, ch, recipient, variables, db)
            log_notification(
                db, school_id, event_type, recipient_type, recipient_id, ch,
                "sent" if success else "failed",
                f"{ch.upper()}-{event_type}" if success else None,
                None if success else "Channel not delivered",
            )
            results.append({
                "recipient": recipient_type,
                "channel": ch,
                "status": "sent" if success else "failed",
            })
            if success and stop_on_success:
                break

    await db.commit()
    return {"mode": resolved_mode, "results": results, "total_recipients": len(recipients)}


async def notify_payload(db: AsyncSession, school_id: int, payload: Dict[str, Any]) -> None:
    """Fire-and-forget entry point for module events.

    Failures are logged, never raised, so a notification problem cannot fail the
    business operation that already committed.
    """
    try:
        await dispatch_event(
            db,
            school_id,
            payload["event_type"],
            payload.get("recipients", []),
            payload.get("variables"),
            payload.get("mode"),
        )
    except Exception:
        logger.exception("notification dispatch failed for event %s", payload.get("event_type"))
        await db.rollback()
