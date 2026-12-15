"""Derived subscription access state shared by auth, tenant context and guards."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models.identity import School
from app.db.models.platform_settings import PlatformSetting
from app.db.models.subscriptions import SubscriptionPlan, TenantSubscription

RENEWAL_URL = "/subscription"
DEFAULT_SUPPORT_PHONE = "+237 6 00 00 00 00"


@dataclass
class SubscriptionAccess:
    state: str
    expires_at: Optional[str]
    hard_block_at: Optional[str]
    allow_login: bool
    allow_downloads: bool
    plan: Optional[dict[str, Any]]
    renewal_url: str
    message: Optional[str]
    school_id: Optional[int] = None
    subscription_id: Optional[int] = None
    status: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        plan_name = self.plan.get("name") if isinstance(self.plan, dict) else None
        return {
            "id": self.subscription_id,
            "state": self.state,
            "expires_at": self.expires_at,
            "hard_block_at": self.hard_block_at,
            "allow_login": self.allow_login,
            "allow_downloads": self.allow_downloads,
            "plan": plan_name,
            "plan_details": self.plan,
            "renewal_url": self.renewal_url,
            "message": self.message,
            "school_id": self.school_id,
            "subscription_id": self.subscription_id,
            "status": self.status,
        }


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _iso(value: Optional[datetime]) -> Optional[str]:
    return _aware(value).isoformat() if value is not None else None


def _plan_payload(plan: Optional[SubscriptionPlan]) -> Optional[dict[str, Any]]:
    if plan is None:
        return None
    return {
        "id": plan.id,
        "code": plan.code,
        "name": plan.name,
        "price_xaf": plan.price_xaf,
        "billing_period": plan.billing_period,
        "duration_days": plan.duration_days,
    }


async def get_subscription_access(
    db: AsyncSession,
    school_id: int,
    now: Optional[datetime] = None,
) -> SubscriptionAccess:
    current = _aware(now or datetime.now(timezone.utc))
    subscription = await db.scalar(
        select(TenantSubscription).where(TenantSubscription.school_id == school_id)
    )

    if subscription is None:
        return SubscriptionAccess(
            state="ACTIVE",
            expires_at=None,
            hard_block_at=None,
            allow_login=True,
            allow_downloads=True,
            plan=None,
            renewal_url=RENEWAL_URL,
            message=None,
            school_id=school_id,
        )

    plan = await db.get(SubscriptionPlan, subscription.plan_id)
    expires_at = _aware(subscription.expires_at)
    grace_days = max(0, settings.SUBSCRIPTION_GRACE_DAYS or 0)
    hard_block_at = expires_at + timedelta(days=grace_days)
    lead_days = max(settings.SUBSCRIPTION_REMINDER_LEAD_DAYS_LIST, default=7)
    warning_at = expires_at - timedelta(days=lead_days)

    if subscription.status == "CANCELLED":
        state = "CANCELLED"
    elif current < warning_at:
        state = "ACTIVE"
    elif current < expires_at:
        state = "EXPIRING_SOON"
    elif current < hard_block_at:
        state = "EXPIRED_SOFT"
    else:
        state = "EXPIRED_HARD"

    allow_login = state in ("ACTIVE", "EXPIRING_SOON", "EXPIRED_SOFT")
    allow_downloads = state in ("ACTIVE", "EXPIRING_SOON")
    if state == "CANCELLED":
        message = "This subscription was cancelled. Contact support to restore access."
    elif state == "EXPIRED_HARD":
        message = "This subscription has expired. Contact support to restore access."
    elif state == "EXPIRED_SOFT":
        message = (
            "Your account has expired. Resubscribe or upgrade to restore downloads."
        )
    elif state == "EXPIRING_SOON":
        message = "Your subscription expires soon. Renew or upgrade to avoid interruption."
    else:
        message = None

    return SubscriptionAccess(
        state=state,
        expires_at=_iso(expires_at),
        hard_block_at=_iso(hard_block_at),
        allow_login=allow_login,
        allow_downloads=allow_downloads,
        plan=_plan_payload(plan),
        renewal_url=RENEWAL_URL,
        message=message,
        school_id=school_id,
        subscription_id=subscription.id,
        status=subscription.status,
    )


async def support_details(db: AsyncSession) -> dict[str, Any]:
    support_phone = await db.scalar(
        select(PlatformSetting.value).where(PlatformSetting.key == "support_phone")
    )
    return {
        "support_phone": support_phone or DEFAULT_SUPPORT_PHONE,
        "support_email": settings.PLATFORM_SUPPORT_EMAIL,
        "renewal_url": RENEWAL_URL,
    }


async def ensure_subscription_allowed(
    db: AsyncSession,
    school_id: int,
    *,
    institution_name: Optional[str] = None,
    language: str = "EN",
) -> SubscriptionAccess:
    access = await get_subscription_access(db, school_id)
    if access.allow_login:
        return access

    if institution_name is None:
        school = await db.get(School, school_id)
        institution_name = school.name if school is not None else None

    contacts = await support_details(db)
    if language == "FR":
        message = (
            "L'abonnement de cet etablissement a expire ou a ete annule. "
            "La connexion est bloquee jusqu'a la regularisation."
        )
    else:
        message = (
            "This institution's subscription has expired or was cancelled. "
            "Login is blocked until access is restored."
        )

    raise HTTPException(
        status_code=403,
        detail={
            "code": "TENANT_SUBSCRIPTION_HARD_BLOCKED",
            "message": message,
            "details": {
                "institution_name": institution_name,
                "subscription_state": access.state,
                "expires_at": access.expires_at,
                "hard_block_at": access.hard_block_at,
                **contacts,
            },
        },
    )


async def subscription_details(
    db: AsyncSession, subscription: Optional[TenantSubscription]
) -> Optional[dict[str, Any]]:
    """What this institution actually has, as opposed to the plan's catalogue values.

    price_xaf: the amount of the payment that last renewed the subscription, or the
    plan price when no payment is recorded (assigned plans, legacy subscriptions).
    duration_days: the real length of the current period, start to expiry, which
    differs from the plan when a platform administrator adjusted the dates or
    renewals were stacked.
    """
    if subscription is None:
        return None
    from app.db.models.fees import Payment  # fees imports are heavy; only needed here

    plan = await db.get(SubscriptionPlan, subscription.plan_id)
    payment = await db.get(Payment, subscription.last_payment_id) if subscription.last_payment_id else None
    paid = payment is not None and payment.status == "CONFIRMED"
    starts_at = _aware(subscription.starts_at)
    expires_at = _aware(subscription.expires_at)
    return {
        "subscription_id": subscription.id,
        "status": subscription.status,
        "plan_id": subscription.plan_id,
        "plan_code": plan.code if plan else None,
        "plan_name": plan.name if plan else None,
        "billing_period": plan.billing_period if plan else None,
        "price_xaf": payment.amount if paid else (plan.price_xaf if plan else None),
        "price_source": "PAYMENT" if paid else "PLAN",
        "plan_price_xaf": plan.price_xaf if plan else None,
        "duration_days": max(0, round((expires_at - starts_at).total_seconds() / 86400)),
        "plan_duration_days": plan.duration_days if plan else None,
        "starts_at": _iso(starts_at),
        "expires_at": _iso(expires_at),
        "last_payment": {
            "id": payment.id,
            "amount": payment.amount,
            "method": payment.method,
            "status": payment.status,
            "confirmed_at": _iso(payment.confirmed_at),
        } if payment is not None else None,
    }
