"""One-time codes for parent Mobile Money payments.

The payment itself is created only after the code is accepted. A wrong code
raises the parent's fraud count and is not a payment. Three failures pause
payments for three days.
"""

import asyncio
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.email import EmailAdapter
from app.core.config import settings
from app.db.models.fees import ParentPaymentGuard, PaymentOtpChallenge
from app.db.models.identity import User
from app.db.models.notifications import NotificationSetting
from app.modules.notifications.dispatch import post_webhook
from app.modules.notifications.smtp import get_smtp_config
from app.modules.subscriptions.access import support_details

OTP_MINUTES = 10
LOCK_DAYS = 3
MAX_FAILURES = 3
PHONE_CHANNELS = ("sms", "whatsapp")
DELIVERY_CHANNELS = ("sms", "whatsapp", "email")


def new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _hash(value: str) -> str:
    return hashlib.sha256(f"{settings.SECRET_KEY}:{value}".encode()).hexdigest()


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _mask_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) < 4:
        return "your phone"
    return f"{digits[:2]}***{digits[-2:]}"


def _mask_email(email: str) -> str:
    name, _, domain = email.partition("@")
    if not domain:
        return "your email"
    return f"{name[:1]}***@{domain}"


def _whatsapp_link(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    return f"https://wa.me/{digits}" if digits else ""


async def _guard(db: AsyncSession, school_id: int, user_id: int) -> ParentPaymentGuard:
    row = await db.scalar(
        select(ParentPaymentGuard).where(
            ParentPaymentGuard.school_id == school_id,
            ParentPaymentGuard.user_id == user_id,
        )
    )
    if row is None:
        row = ParentPaymentGuard(school_id=school_id, user_id=user_id, failed_attempts=0)
        db.add(row)
        await db.flush()
    now = datetime.now(timezone.utc)
    if row.suspended_until is not None and _aware(row.suspended_until) <= now:
        row.suspended_until = None
        row.failed_attempts = 0
    return row


async def suspension_error(db: AsyncSession, guard: ParentPaymentGuard) -> Optional[HTTPException]:
    if guard.suspended_until is None or _aware(guard.suspended_until) <= datetime.now(timezone.utc):
        return None
    contacts = await support_details(db)
    until = _aware(guard.suspended_until).strftime("%d %b %Y")
    return HTTPException(
        status_code=403,
        detail={
            "code": "PAYMENT_SUSPENDED",
            "message": (
                f"Payments are paused until {until}. Contact platform administration on WhatsApp "
                "or by email for help restoring access, or wait until that date and access returns on its own."
            ),
            "details": {
                "suspended_until": _aware(guard.suspended_until).isoformat(),
                "support_phone": contacts["support_phone"],
                "support_email": contacts["support_email"],
                "support_whatsapp": _whatsapp_link(contacts["support_phone"]),
            },
        },
    )


async def _channels(db: AsyncSession, school_id: int) -> list[str]:
    setting = await db.scalar(select(NotificationSetting).where(NotificationSetting.school_id == school_id))
    order = list(setting.channel_order) if setting and setting.channel_order else ["whatsapp", "sms", "email", "inapp"]
    activated = set(setting.activated_channels) if setting and setting.activated_channels else {"sms", "inapp"}
    return [channel for channel in order if channel in activated and channel in DELIVERY_CHANNELS]


async def _send_channel(
    db: AsyncSession,
    school_id: int,
    channel: str,
    phone: str,
    email: Optional[str],
    code: str,
) -> bool:
    setting = await db.scalar(select(NotificationSetting).where(NotificationSetting.school_id == school_id))
    message = f"Your payment code is {code}. It expires in {OTP_MINUTES} minutes. Do not share it."
    if channel in PHONE_CHANNELS:
        if setting is None:
            return False
        url = setting.sms_webhook_url if channel == "sms" else setting.whatsapp_webhook_url
        token = setting.sms_webhook_token if channel == "sms" else setting.whatsapp_webhook_token
        if not url or not phone:
            return False
        return await asyncio.to_thread(
            post_webhook,
            url,
            token,
            {"event_type": "payment_otp", "channel": channel, "to": phone, "message": message, "school_id": school_id},
        )
    if channel != "email" or not email:
        return False
    smtp = get_smtp_config(setting)
    if not smtp.get("host"):
        return False
    adapter = EmailAdapter(
        smtp_host=smtp["host"],
        smtp_port=int(smtp["port"] or 587),
        smtp_username=smtp["username"] or "",
        smtp_password=smtp["password"] or "",
        smtp_use_tls=bool(smtp["use_tls"]),
        from_email=smtp["from_email"] or "noreply@schoolsystem.local",
        from_name=smtp["from_name"] or "CBS School Management",
    )
    return await asyncio.to_thread(adapter.send, email, "Payment code", message)


async def issue_otp(
    db: AsyncSession,
    school_id: int,
    user_id: int,
    invoice_id: int,
    admission_number: str,
    amount: int,
    provider: str,
    phone_number: str,
) -> dict:
    guard = await _guard(db, school_id, user_id)
    blocked = await suspension_error(db, guard)
    if blocked is not None:
        raise blocked
    user = await db.get(User, user_id)
    email = user.email if user is not None else None
    code = new_code()
    delivered = None
    for channel in await _channels(db, school_id):
        if await _send_channel(db, school_id, channel, phone_number, email, code):
            delivered = channel
            break
    if delivered is None:
        raise HTTPException(status_code=503, detail="The confirmation code could not be sent. Check the school's notification channels.")
    now = datetime.now(timezone.utc)
    open_rows = (await db.scalars(
        select(PaymentOtpChallenge).where(
            PaymentOtpChallenge.school_id == school_id,
            PaymentOtpChallenge.user_id == user_id,
            PaymentOtpChallenge.consumed_at.is_(None),
        )
    )).all()
    for row in open_rows:
        row.consumed_at = now
    challenge = PaymentOtpChallenge(
        school_id=school_id,
        user_id=user_id,
        invoice_id=invoice_id,
        admission_number=admission_number,
        amount=amount,
        provider=provider,
        phone_number=phone_number,
        code_hash=_hash(code),
        channel=delivered,
        expires_at=now + timedelta(minutes=OTP_MINUTES),
    )
    db.add(challenge)
    await db.commit()
    await db.refresh(challenge)
    hint = _mask_email(email) if delivered == "email" and email else _mask_phone(phone_number)
    return {"challenge_id": challenge.id, "channel": delivered, "destination": hint, "expires_in_minutes": OTP_MINUTES}


async def verify_otp(db: AsyncSession, school_id: int, user_id: int, challenge_id: int, code: str) -> dict:
    guard = await _guard(db, school_id, user_id)
    blocked = await suspension_error(db, guard)
    if blocked is not None:
        raise blocked
    challenge = await db.get(PaymentOtpChallenge, challenge_id)
    now = datetime.now(timezone.utc)
    valid = (
        challenge is not None
        and challenge.school_id == school_id
        and challenge.user_id == user_id
        and challenge.consumed_at is None
        and challenge.verified_at is None
        and _aware(challenge.expires_at) > now
        and secrets.compare_digest(challenge.code_hash, _hash(code.strip()))
    )
    if not valid:
        guard.failed_attempts += 1
        remaining = max(0, MAX_FAILURES - guard.failed_attempts)
        if guard.failed_attempts >= MAX_FAILURES:
            guard.suspended_until = now + timedelta(days=LOCK_DAYS)
            await db.commit()
            blocked = await suspension_error(db, guard)
            raise blocked
        await db.commit()
        raise HTTPException(
            status_code=401,
            detail={
                "code": "OTP_INCORRECT",
                "message": f"That code is incorrect. The payment was not sent. {remaining} attempt(s) left before payments are paused.",
                "details": {"attempts": guard.failed_attempts, "remaining": remaining, "suspended": False},
            },
        )
    token = secrets.token_urlsafe(32)
    challenge.token_hash = _hash(token)
    challenge.verified_at = now
    guard.failed_attempts = 0
    guard.suspended_until = None
    await db.commit()
    return {"otp_token": token}


async def consume_otp_token(
    db: AsyncSession,
    school_id: int,
    user_id: int,
    token: str,
    invoice_id: int,
    admission_number: str,
    amount: int,
    provider: str,
    phone_number: str,
) -> None:
    guard = await _guard(db, school_id, user_id)
    blocked = await suspension_error(db, guard)
    if blocked is not None:
        raise blocked
    now = datetime.now(timezone.utc)
    challenge = await db.scalar(
        select(PaymentOtpChallenge).where(
            PaymentOtpChallenge.school_id == school_id,
            PaymentOtpChallenge.user_id == user_id,
            PaymentOtpChallenge.token_hash == _hash(token),
            PaymentOtpChallenge.consumed_at.is_(None),
            PaymentOtpChallenge.verified_at.is_not(None),
        )
    )
    if (
        challenge is None
        or _aware(challenge.expires_at) <= now
        or challenge.invoice_id != invoice_id
        or challenge.admission_number.strip().lower() != admission_number.strip().lower()
        or challenge.amount != amount
        or challenge.provider != provider
        or challenge.phone_number != phone_number
    ):
        raise HTTPException(status_code=401, detail="Confirm the payment code before the payment can be sent")
    challenge.consumed_at = now
