"""Tenant subscription read/payment endpoints."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.fees import Payment, Receipt
from app.db.models.subscriptions import SubscriptionPlan, TenantSubscription
from app.modules.subscriptions.access import get_subscription_access, subscription_details
from app.modules.subscriptions.payments import (
    create_subscription_checkout,
    is_subscription_payment,
)
from app.schemas.subscriptions import (
    SubscriptionCheckoutRequest,
    SubscriptionCheckoutResponse,
    SubscriptionCurrentResponse,
    SubscriptionPaymentResponse,
    SubscriptionPlanResponse,
)

router = APIRouter()

ADMIN_ROLES = ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL")


@router.get(
    "/subscriptions/current",
    response_model=SubscriptionCurrentResponse,
    tags=["Subscriptions"],
)
async def get_current_subscription(
    db: AsyncSession = Depends(get_db),
    tenant: dict = Depends(get_tenant_context),
):
    school_id = int(tenant["school_id"])
    access = await get_subscription_access(db, school_id)
    subscription = await db.scalar(
        select(TenantSubscription).where(TenantSubscription.school_id == school_id)
    )
    return SubscriptionCurrentResponse(
        access=access.to_dict(),
        school_id=school_id,
        starts_at=subscription.starts_at if subscription else None,
        expires_at=subscription.expires_at if subscription else None,
        cancelled_at=subscription.cancelled_at if subscription else None,
        last_payment_id=subscription.last_payment_id if subscription else None,
        details=await subscription_details(db, subscription),
    )


@router.get(
    "/subscriptions/plans",
    response_model=list[SubscriptionPlanResponse],
    tags=["Subscriptions"],
)
async def list_subscription_plans(
    db: AsyncSession = Depends(get_db),
    tenant: dict = Depends(get_tenant_context),
):
    return (
        await db.scalars(
            select(SubscriptionPlan)
            .where(SubscriptionPlan.is_active.is_(True))
            .order_by(SubscriptionPlan.sort_order, SubscriptionPlan.id)
        )
    ).all()


@router.post(
    "/subscriptions/checkout",
    response_model=SubscriptionCheckoutResponse,
    status_code=201,
    tags=["Subscriptions"],
)
async def checkout_subscription(
    payload: SubscriptionCheckoutRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    if current_user["role"] not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    plan = await db.get(SubscriptionPlan, payload.plan_id)
    if plan is None or not plan.is_active:
        raise HTTPException(status_code=404, detail="Subscription plan not found")

    payment = await create_subscription_checkout(
        db,
        int(tenant["school_id"]),
        int(current_user["user_id"]),
        plan,
        payload.action,
        payload.method,
        payload.phone_number,
    )
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    return SubscriptionCheckoutResponse(
        payment_id=payment.id,
        invoice_id=payment.invoice_id,
        amount=payment.amount,
        status=payment.status,
        purpose=payment.purpose,
        method=payment.method,
        provider_reference=payment.provider_reference,
        provider=payment.method,
        phone_number=payload.phone_number,
        expires_at=expires_at,
        expiresAt=expires_at,
        message="Approve the payment request to activate your subscription"
        if payment.method in ("MOMO", "ORANGE")
        else "Payment is pending confirmation by platform finance",
    )


@router.get(
    "/subscriptions/payments/{payment_id}",
    response_model=SubscriptionPaymentResponse,
    tags=["Subscriptions"],
)
async def get_subscription_payment(
    payment_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: dict = Depends(get_tenant_context),
):
    payment = await db.get(Payment, payment_id)
    if (
        payment is None
        or payment.school_id != int(tenant["school_id"])
        or not is_subscription_payment(payment)
    ):
        raise HTTPException(status_code=404, detail="Subscription payment not found")
    receipt = await db.scalar(select(Receipt).where(Receipt.payment_id == payment.id))
    return SubscriptionPaymentResponse(
        id=payment.id,
        invoice_id=payment.invoice_id,
        amount=payment.amount,
        method=payment.method,
        purpose=payment.purpose,
        status=payment.status,
        plan_id=payment.plan_id,
        provider_reference=payment.provider_reference,
        failure_reason=payment.failure_reason,
        confirmed_at=payment.confirmed_at,
        receipt_id=receipt.id if receipt else None,
        receipt_number=receipt.receipt_number if receipt else payment.receipt_number,
        receipt_pdf_url=(
            f"/api/v1/fees/receipts/{receipt.id}/download"
            if receipt
            else payment.receipt_pdf_url
        ),
    )
