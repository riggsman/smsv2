"""Platform-only subscription administration endpoints."""

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.fees import Payment
from app.db.models.identity import School
from app.db.models.subscriptions import SubscriptionPlan, TenantSubscription
from app.modules.subscriptions.access import RENEWAL_URL, get_subscription_access, subscription_details
from app.modules.branding.events import broadcast_institution_change
from app.modules.platform_scope.scope import changed_fields, record_tenant_change
from app.modules.subscriptions.payments import (
    confirm_subscription_payment,
    fail_subscription_payment,
    is_subscription_payment,
)
from app.schemas.subscriptions import (
    PlatformSubscriptionResponse,
    SubscriptionAdjustRequest,
    SubscriptionCurrentResponse,
    SubscriptionPlanCreateRequest,
    SubscriptionPlanResponse,
    SubscriptionPlanUpdateRequest,
    SubscriptionPolicyResponse,
)

router = APIRouter()


async def require_platform_admin(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if (
        current_user.get("user_type") != "PLATFORM"
        or current_user.get("role") != "SUPER_ADMIN"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator access required",
        )
    return current_user


@router.get(
    "/subscription-plans",
    response_model=list[SubscriptionPlanResponse],
    tags=["Platform Subscriptions"],
)
async def list_plans(
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_platform_admin),
    include_inactive: bool = False,
):
    stmt = select(SubscriptionPlan)
    if not include_inactive:
        stmt = stmt.where(SubscriptionPlan.is_active.is_(True))
    return (await db.scalars(stmt.order_by(SubscriptionPlan.sort_order, SubscriptionPlan.id))).all()


@router.post(
    "/subscription-plans",
    response_model=SubscriptionPlanResponse,
    status_code=201,
    tags=["Platform Subscriptions"],
)
async def create_plan(
    payload: SubscriptionPlanCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_platform_admin),
):
    existing = await db.scalar(
        select(SubscriptionPlan).where(SubscriptionPlan.code == payload.code.upper())
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Plan code already exists")
    data = payload.model_dump(exclude_unset=True)
    data["code"] = payload.code.upper()
    plan = SubscriptionPlan(
        **data,
        created_by=int(current_user["user_id"]),
        updated_by=int(current_user["user_id"]),
    )
    db.add(plan)
    await db.commit()
    await db.refresh(plan)
    return plan


@router.get(
    "/subscription-plans/{plan_id}",
    response_model=SubscriptionPlanResponse,
    tags=["Platform Subscriptions"],
)
async def get_plan(
    plan_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_platform_admin),
):
    plan = await db.get(SubscriptionPlan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Subscription plan not found")
    return plan


@router.patch(
    "/subscription-plans/{plan_id}",
    response_model=SubscriptionPlanResponse,
    tags=["Platform Subscriptions"],
)
async def update_plan(
    plan_id: int,
    payload: SubscriptionPlanUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_platform_admin),
):
    plan = await db.get(SubscriptionPlan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Subscription plan not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(plan, field, value)
    plan.updated_by = int(current_user["user_id"])
    await db.commit()
    await db.refresh(plan)
    return plan


@router.delete("/subscription-plans/{plan_id}", status_code=204, tags=["Platform Subscriptions"])
async def delete_plan(
    plan_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_platform_admin),
):
    plan = await db.get(SubscriptionPlan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Subscription plan not found")
    in_use = await db.scalar(
        select(func.count(TenantSubscription.id)).where(TenantSubscription.plan_id == plan_id)
    )
    if in_use:
        raise HTTPException(status_code=409, detail="Plan is assigned to one or more subscriptions")
    await db.delete(plan)
    await db.commit()
    return None


@router.get(
    "/subscriptions",
    response_model=list[PlatformSubscriptionResponse],
    tags=["Platform Subscriptions"],
)
async def list_subscriptions(
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_platform_admin),
):
    rows = (
        await db.execute(
            select(TenantSubscription, School, SubscriptionPlan)
            .join(School, TenantSubscription.school_id == School.id)
            .join(SubscriptionPlan, TenantSubscription.plan_id == SubscriptionPlan.id)
            .order_by(TenantSubscription.expires_at)
        )
    ).all()
    result = []
    for subscription, school, plan in rows:
        access = await get_subscription_access(db, subscription.school_id)
        result.append(PlatformSubscriptionResponse(
            id=subscription.id,
            school_id=subscription.school_id,
            school_name=school.name,
            plan_id=subscription.plan_id,
            plan_code=plan.code,
            plan_name=plan.name,
            status=subscription.status,
            starts_at=subscription.starts_at,
            expires_at=subscription.expires_at,
            cancelled_at=subscription.cancelled_at,
            last_payment_id=subscription.last_payment_id,
            access_state=access.state,
        ))
    return result


@router.patch(
    "/subscriptions/{subscription_id}",
    response_model=PlatformSubscriptionResponse,
    tags=["Platform Subscriptions"],
)
async def adjust_subscription(
    subscription_id: int,
    payload: SubscriptionAdjustRequest,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_platform_admin),
):
    subscription = await db.get(TenantSubscription, subscription_id)
    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")
    if payload.plan_id is not None and await db.get(SubscriptionPlan, payload.plan_id) is None:
        raise HTTPException(status_code=404, detail="Subscription plan not found")
    changes = payload.model_dump(exclude_unset=True)
    before = {field: getattr(subscription, field) for field in changes}
    for field, value in changes.items():
        setattr(subscription, field, value)
    if subscription.status == "CANCELLED" and subscription.cancelled_at is None:
        subscription.cancelled_at = datetime.now(timezone.utc)
    elif subscription.status == "ACTIVE":
        subscription.cancelled_at = None
    previous, new = changed_fields(before, changes)
    if new:
        await record_tenant_change(
            db,
            actor_id=_admin.get("id"),
            school_id=subscription.school_id,
            action="PLATFORM_SUBSCRIPTION_UPDATE",
            entity_type="tenant_subscription",
            entity_id=str(subscription.id),
            previous=previous,
            new=new,
        )
    await db.commit()
    await db.refresh(subscription)
    await broadcast_institution_change(subscription.school_id)
    return await _platform_subscription_payload(db, subscription)


@router.get(
    "/institutions/{school_id}/subscription",
    response_model=SubscriptionCurrentResponse,
    tags=["Platform Subscriptions"],
)
async def get_institution_subscription(
    school_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_platform_admin),
):
    """One institution's subscription, shaped like the tenant's /subscriptions/current."""
    if await db.get(School, school_id) is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    access = await get_subscription_access(db, school_id)
    subscription = await db.scalar(
        select(TenantSubscription).where(TenantSubscription.school_id == school_id)
    )
    return {
        "access": access.to_dict(),
        "school_id": school_id,
        "starts_at": subscription.starts_at if subscription else None,
        "expires_at": subscription.expires_at if subscription else None,
        "cancelled_at": subscription.cancelled_at if subscription else None,
        "last_payment_id": subscription.last_payment_id if subscription else None,
        "details": await subscription_details(db, subscription),
    }


async def _platform_subscription_payload(
    db: AsyncSession, subscription: TenantSubscription
) -> PlatformSubscriptionResponse:
    school = await db.get(School, subscription.school_id)
    plan = await db.get(SubscriptionPlan, subscription.plan_id)
    access = await get_subscription_access(db, subscription.school_id)
    return PlatformSubscriptionResponse(
        id=subscription.id,
        school_id=subscription.school_id,
        school_name=school.name if school else None,
        plan_id=subscription.plan_id,
        plan_code=plan.code if plan else None,
        plan_name=plan.name if plan else None,
        status=subscription.status,
        starts_at=subscription.starts_at,
        expires_at=subscription.expires_at,
        cancelled_at=subscription.cancelled_at,
        last_payment_id=subscription.last_payment_id,
        access_state=access.state,
    )


@router.post("/subscriptions/payments/{payment_id}/confirm", tags=["Platform Subscriptions"])
async def confirm_subscription_payment_callback(
    payment_id: int,
    provider_reference: Optional[str] = None,
    transaction_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_platform_admin),
):
    payment = await db.get(Payment, payment_id)
    if payment is None or not is_subscription_payment(payment):
        raise HTTPException(status_code=404, detail="Subscription payment not found")
    await _log_payment(db, _admin, payment, "PLATFORM_SUBSCRIPTION_PAYMENT_CONFIRM", {"provider_reference": provider_reference})
    result = await confirm_subscription_payment(
        db,
        payment,
        provider_reference=provider_reference,
        transaction_id=transaction_id,
    )
    await broadcast_institution_change(payment.school_id)
    return result


@router.post("/subscriptions/payments/{payment_id}/fail", tags=["Platform Subscriptions"])
async def fail_subscription_payment_callback(
    payment_id: int,
    failure_reason: str = "Payment failed",
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_platform_admin),
):
    payment = await db.get(Payment, payment_id)
    if payment is None or not is_subscription_payment(payment):
        raise HTTPException(status_code=404, detail="Subscription payment not found")
    await _log_payment(db, _admin, payment, "PLATFORM_SUBSCRIPTION_PAYMENT_FAIL", {"failure_reason": failure_reason})
    return await fail_subscription_payment(db, payment, failure_reason)


async def _log_payment(db: AsyncSession, admin: dict, payment: Payment, action: str, extra: dict) -> None:
    """Logged against the school; committed together with the payment update."""
    await record_tenant_change(
        db,
        actor_id=admin.get("id"),
        school_id=payment.school_id,
        action=action,
        entity_type="subscription_payment",
        entity_id=str(payment.id),
        previous={"status": payment.status},
        new={key: value for key, value in extra.items() if value is not None},
    )


@router.get(
    "/subscription-policy",
    response_model=SubscriptionPolicyResponse,
    tags=["Platform Subscriptions"],
)
async def get_subscription_policy(
    _admin: dict = Depends(require_platform_admin),
):
    return SubscriptionPolicyResponse(
        grace_days=settings.SUBSCRIPTION_GRACE_DAYS,
        reminder_lead_days=settings.SUBSCRIPTION_REMINDER_LEAD_DAYS_LIST,
        reminders_enabled=settings.SUBSCRIPTION_REMINDERS_ENABLED,
        reminder_check_hours=settings.SUBSCRIPTION_REMINDER_CHECK_HOURS,
        renewal_url=RENEWAL_URL,
        support_email=settings.PLATFORM_SUPPORT_EMAIL,
    )
