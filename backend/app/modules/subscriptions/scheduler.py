"""Lightweight asyncio expiry reminder scheduler."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.db.models.identity import School, User
from app.db.models.notifications import NotificationSetting
from app.db.models.subscriptions import (
    SubscriptionPlan,
    SubscriptionReminderLog,
    TenantSubscription,
)
from app.modules.notifications.dispatch import DEFAULT_ACTIVATED, notify_payload
from app.modules.subscriptions.access import RENEWAL_URL, support_details

logger = logging.getLogger(__name__)

CATCHUP_WINDOW = timedelta(hours=24)


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


async def _channels(db: AsyncSession, school_id: int) -> list[str]:
    setting = await db.scalar(
        select(NotificationSetting).where(NotificationSetting.school_id == school_id)
    )
    channels = setting.activated_channels if setting else DEFAULT_ACTIVATED
    result = []
    for channel in channels or []:
        if channel not in result:
            result.append(channel)
    return result or list(DEFAULT_ACTIVATED)


async def _recipients(db: AsyncSession, school_id: int) -> list[dict]:
    users = (
        await db.scalars(
            select(User).where(
                User.school_id == school_id,
                User.user_type == "TENANT",
                User.status == "ACTIVE",
                User.role.in_(("SCHOOL_ADMIN", "PRINCIPAL", "SUPER_ADMIN")),
            )
        )
    ).all()
    return [
        {
            "type": "admin",
            "id": user.id,
            "email": user.email,
            "phone": user.phone,
            "language": user.language or "FR",
        }
        for user in users
    ]


async def _claim_reminder(
    db: AsyncSession,
    subscription: TenantSubscription,
    expires_at: datetime,
    lead_days: int,
    channels: list[str],
) -> list[int]:
    claimed: list[int] = []
    for channel in channels:
        statement = (
            insert(SubscriptionReminderLog)
            .values(
                school_id=subscription.school_id,
                subscription_id=subscription.id,
                expires_at=expires_at,
                lead_days=lead_days,
                channel=channel,
                status="PENDING",
            )
            .on_conflict_do_nothing(
                index_elements=["subscription_id", "expires_at", "lead_days", "channel"]
            )
            .returning(SubscriptionReminderLog.id)
        )
        row = (await db.execute(statement)).scalar_one_or_none()
        if row is not None:
            claimed.append(row)
    await db.commit()
    return claimed


async def _sweep(db: AsyncSession, now: Optional[datetime]) -> int:
    current = _aware(now or datetime.now(timezone.utc))
    grace_days = max(0, settings.SUBSCRIPTION_GRACE_DAYS or 0)
    sent = 0

    subscriptions = (
        await db.scalars(
            select(TenantSubscription).where(TenantSubscription.status == "ACTIVE")
        )
    ).all()
    for subscription in subscriptions:
        expires_at = _aware(subscription.expires_at)
        lead_days_list = settings.SUBSCRIPTION_REMINDER_LEAD_DAYS_LIST
        earliest_due = expires_at - timedelta(days=max(lead_days_list, default=7))
        if current < earliest_due - CATCHUP_WINDOW:
            continue
        if current >= expires_at + timedelta(days=grace_days) + CATCHUP_WINDOW:
            continue
        school = await db.get(School, subscription.school_id)
        plan = await db.get(SubscriptionPlan, subscription.plan_id)
        channels = await _channels(db, subscription.school_id)
        recipients = await _recipients(db, subscription.school_id)
        if not recipients:
            continue
        contacts = await support_details(db)
        variables = {
            "schoolName": school.name if school else "",
            "planName": plan.name if plan else "Subscription",
            "expiresAt": expires_at.isoformat(),
            "expiryDate": expires_at.strftime("%Y-%m-%d"),
            "daysRemaining": max(0, (expires_at - current).days),
            "renewalUrl": RENEWAL_URL,
            **contacts,
        }

        due_reminders: list[tuple[int, str]] = []
        if current < expires_at:
            for lead_days in lead_days_list:
                due_at = expires_at - timedelta(days=lead_days)
                if due_at <= current < due_at + CATCHUP_WINDOW:
                    due_reminders.append((lead_days, "subscription_expiring"))
        elif grace_days > 0 and current < expires_at + timedelta(days=grace_days):
            due_at = expires_at
            if due_at <= current < due_at + CATCHUP_WINDOW:
                due_reminders.append((0, "subscription_expired_soft"))

        for lead_days, event_type in due_reminders:
            claimed = await _claim_reminder(
                db, subscription, expires_at, lead_days, channels
            )
            if not claimed:
                continue
            try:
                await notify_payload(db, subscription.school_id, {
                    "event_type": event_type,
                    "recipients": recipients,
                    "variables": variables,
                    "mode": "broadcast",
                })
                status = "SENT"
            except Exception:
                logger.exception(
                    "subscription reminder dispatch failed for subscription %s lead %s",
                    subscription.id,
                    lead_days,
                )
                status = "FAILED"
            await db.execute(
                update(SubscriptionReminderLog)
                .where(SubscriptionReminderLog.id.in_(claimed))
                .values(status=status, sent_at=datetime.now(timezone.utc))
            )
            await db.commit()
            sent += 1
    return sent


async def send_due_reminders(
    now: Optional[datetime] = None,
    db: Optional[AsyncSession] = None,
) -> int:
    if db is not None:
        return await _sweep(db, now)
    async with AsyncSessionLocal() as session:
        return await _sweep(session, now)


async def _reminder_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        if settings.SUBSCRIPTION_REMINDERS_ENABLED:
            try:
                await send_due_reminders()
            except Exception:
                logger.exception("subscription reminder sweep failed")
        interval = max(1, settings.SUBSCRIPTION_REMINDER_CHECK_HOURS or 1) * 3600
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except asyncio.TimeoutError:
            pass


def start_reminder_scheduler() -> tuple[asyncio.Task, asyncio.Event]:
    stop = asyncio.Event()
    task = asyncio.create_task(_reminder_loop(stop), name="subscription-reminders")
    return task, stop


async def stop_reminder_scheduler(task: asyncio.Task, stop: asyncio.Event) -> None:
    stop.set()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
