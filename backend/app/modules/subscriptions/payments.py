"""Subscription payment confirmation, failure handling and checkout records."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.fees import Invoice, Payment, Receipt
from app.db.models.identity import School, User
from app.db.models.subscriptions import SubscriptionPlan, TenantSubscription
from app.modules.notifications.dispatch import notify_payload
from app.modules.subscriptions.access import RENEWAL_URL, support_details

SUBSCRIPTION_PURPOSES = (
    "SUBSCRIPTION_NEW",
    "SUBSCRIPTION_RENEWAL",
    "SUBSCRIPTION_UPGRADE",
)


def is_subscription_payment(payment: Payment) -> bool:
    return payment.purpose in SUBSCRIPTION_PURPOSES


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def generate_receipt_number() -> str:
    return f"REC-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex[:8].upper()}"


async def _payment_recipient(db: AsyncSession, payment: Payment) -> dict[str, Any]:
    user = await db.get(User, payment.created_by) if payment.created_by else None
    return {
        "type": "admin",
        "id": user.id if user else None,
        "email": user.email if user else None,
        "phone": user.phone if user else None,
        "language": user.language or "FR" if user else "FR",
    }


async def create_subscription_checkout(
    db: AsyncSession,
    school_id: int,
    user_id: int,
    plan: SubscriptionPlan,
    action: str,
    method: str,
    phone_number: Optional[str] = None,
) -> Payment:
    now = datetime.now(timezone.utc)
    purpose = {
        "NEW": "SUBSCRIPTION_NEW",
        "RENEWAL": "SUBSCRIPTION_RENEWAL",
        "UPGRADE": "SUBSCRIPTION_UPGRADE",
    }.get(action, "SUBSCRIPTION_RENEWAL")
    subscription = await db.scalar(
        select(TenantSubscription).where(TenantSubscription.school_id == school_id)
    )
    invoice = Invoice(
        school_id=school_id,
        owner_type="TENANT_SUBSCRIPTION",
        student_id=None,
        subscription_id=subscription.id if subscription else None,
        plan_id=plan.id,
        academic_year=f"{now.year}-{now.year + 1}",
        period_start=now.date(),
        period_end=(now + timedelta(days=plan.duration_days)).date(),
        total_amount=plan.price_xaf,
        paid_amount=0,
        balance=plan.price_xaf,
        status="UNPAID",
    )
    db.add(invoice)
    await db.flush()

    payment = Payment(
        school_id=school_id,
        invoice_id=invoice.id,
        student_id=None,
        subscription_id=subscription.id if subscription else None,
        plan_id=plan.id,
        amount=plan.price_xaf,
        method=method,
        purpose=purpose,
        status="PENDING",
        created_by=user_id,
        provider_reference=f"SUB-{uuid.uuid4().hex}",
        notes=phone_number,
    )
    db.add(payment)
    await db.commit()
    await db.refresh(payment)
    return payment


async def confirm_subscription_payment(
    db: AsyncSession,
    payment: Payment,
    *,
    provider_reference: Optional[str] = None,
    transaction_id: Optional[str] = None,
) -> dict[str, Any]:
    if payment.status in ("CONFIRMED", "FAILED", "MISMATCH", "REVERSED"):
        return {"status": payment.status, "applied": False}

    effective_reference = provider_reference or payment.provider_reference
    if effective_reference:
        prior = await db.scalar(
            select(Payment).where(
                Payment.provider_reference == effective_reference,
                Payment.id != payment.id,
                Payment.status == "CONFIRMED",
            )
        )
        if prior is not None:
            return {"status": "CONFIRMED", "applied": False, "duplicate": True}

    now = datetime.now(timezone.utc)
    payment.status = "CONFIRMED"
    payment.confirmed_at = now
    payment.provider_reference = effective_reference
    if transaction_id:
        payment.momo_transaction_id = transaction_id

    invoice = await db.get(Invoice, payment.invoice_id)
    if invoice is not None:
        invoice.paid_amount += payment.amount
        invoice.balance = max(0, invoice.balance - payment.amount)
        invoice.status = "PAID" if invoice.balance == 0 else "PARTIAL"

    receipt = await db.scalar(select(Receipt).where(Receipt.payment_id == payment.id))
    if receipt is None:
        receipt = Receipt(
            school_id=payment.school_id,
            payment_id=payment.id,
            receipt_number=generate_receipt_number(),
            student_id=None,
            amount=payment.amount,
            method=payment.method,
            status="CONFIRMED",
            confirmed_at=now,
        )
        db.add(receipt)
        await db.flush()
    payment.receipt_number = receipt.receipt_number
    payment.receipt_pdf_url = f"/api/v1/fees/receipts/{receipt.id}/download"

    applied = False
    subscription = await db.scalar(
        select(TenantSubscription).where(TenantSubscription.school_id == payment.school_id)
    )
    plan_id = payment.plan_id or (subscription.plan_id if subscription else None)
    plan = await db.get(SubscriptionPlan, plan_id) if plan_id else None
    if subscription is None:
        if plan is not None:
            subscription = TenantSubscription(
                school_id=payment.school_id,
                plan_id=plan.id,
                status="ACTIVE",
                starts_at=now,
                expires_at=now + timedelta(days=plan.duration_days),
                last_payment_id=payment.id,
            )
            db.add(subscription)
            await db.flush()
            applied = True
    elif subscription.last_payment_id != payment.id and plan is not None:
        base = max(_aware(subscription.expires_at), now)
        subscription.expires_at = base + timedelta(days=plan.duration_days)
        subscription.plan_id = plan.id
        subscription.status = "ACTIVE"
        subscription.cancelled_at = None
        subscription.last_payment_id = payment.id
        applied = True

    await db.commit()

    school = await db.get(School, payment.school_id)
    plan = await db.get(SubscriptionPlan, payment.plan_id) if payment.plan_id else None
    recipient = await _payment_recipient(db, payment)
    recipient.update({
        "invoice_id": invoice.id if invoice else None,
        "receipt_id": receipt.id,
        "receipt_number": receipt.receipt_number,
    })
    variables = {
        "schoolName": school.name if school else "",
        "planName": plan.name if plan else "Subscription",
        "amount": payment.amount,
        "receiptNumber": receipt.receipt_number,
        "invoiceId": invoice.id if invoice else None,
        "receiptId": receipt.id,
        "renewalUrl": RENEWAL_URL,
    }
    for event_type in ("subscription_payment_succeeded", "payment_confirmed"):
        await notify_payload(db, payment.school_id, {
            "event_type": event_type,
            "recipients": [recipient],
            "variables": variables,
            "mode": "broadcast",
        })

    return {
        "status": "CONFIRMED",
        "applied": applied,
        "receipt_id": receipt.id,
        "receipt_number": receipt.receipt_number,
    }


async def fail_subscription_payment(
    db: AsyncSession,
    payment: Payment,
    failure_reason: str = "Payment failed",
) -> dict[str, Any]:
    if payment.status in ("CONFIRMED", "FAILED", "MISMATCH", "REVERSED"):
        return {"status": payment.status, "applied": False}

    payment.status = "FAILED"
    payment.failure_reason = failure_reason
    await db.commit()

    school = await db.get(School, payment.school_id)
    plan = await db.get(SubscriptionPlan, payment.plan_id) if payment.plan_id else None
    contacts = await support_details(db)
    variables = {
        "schoolName": school.name if school else "",
        "planName": plan.name if plan else "Subscription",
        "amount": payment.amount,
        "failureReason": failure_reason,
        "retryUrl": RENEWAL_URL,
        "renewalUrl": RENEWAL_URL,
        **contacts,
    }
    recipient = await _payment_recipient(db, payment)
    for event_type in ("subscription_payment_failed", "payment_failed"):
        await notify_payload(db, payment.school_id, {
            "event_type": event_type,
            "recipients": [recipient],
            "variables": variables,
            "mode": "broadcast",
        })

    return {"status": "FAILED", "applied": False}
