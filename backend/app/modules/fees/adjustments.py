"""Fee adjustments: discounts, scholarships, waivers and exemptions lower an invoice; a
library fine raises it. Only APPROVED adjustments count, and the invoice total, balance
and status are always recomputed by `recalculate_invoice`, so every screen and rule
(owner finance, promotion, the outstanding-fee block) sees the adjusted figures."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.enrollment import Enrollment
from app.db.models.fees import FeeAdjustment, FeeStructure, Invoice

REDUCTIONS = ("DISCOUNT", "SCHOLARSHIP", "WAIVER", "EXEMPTION")
CHARGES = ("LIBRARY_FINE",)
KINDS = REDUCTIONS + CHARGES
MODES = ("PERCENT", "AMOUNT")
# Decision 1 (17/12/2026): the bursar may approve, as may the principal and admins.
REQUESTERS = {"BURSAR", "PRINCIPAL", "SCHOOL_ADMIN", "INSTITUTION_ADMIN", "SUPER_ADMIN"}
DECIDERS = {"BURSAR", "PRINCIPAL", "SCHOOL_ADMIN", "INSTITUTION_ADMIN", "SUPER_ADMIN"}
VIEWERS = DECIDERS | {"PROPRIETOR", "VICE_PRINCIPAL"}


def settle(invoice: Invoice) -> None:
    """Balance and status from the current total and paid amounts."""
    total = int(invoice.total_amount or 0)
    paid = int(invoice.paid_amount or 0)
    invoice.balance = total - paid
    if paid <= 0:
        invoice.status = "UNPAID" if total > 0 else "PAID"
    elif paid < total:
        invoice.status = "PARTIAL"
    elif paid == total:
        invoice.status = "PAID"
    else:
        invoice.status = "OVERPAID"


def gross_of(invoice: Invoice) -> int:
    if invoice.gross_amount is not None:
        return int(invoice.gross_amount)
    return int(invoice.total_amount or 0) + int(invoice.adjustment_amount or 0)


async def fee_lines(db: AsyncSession, invoice: Invoice) -> dict[str, int]:
    """Fee type -> amount for the student's class and year (the invoice's gross lines)."""
    enrollment = await db.scalar(
        select(Enrollment).where(
            Enrollment.school_id == invoice.school_id,
            Enrollment.student_id == invoice.student_id,
            Enrollment.academic_year == invoice.academic_year,
        ).order_by((Enrollment.status == "ACTIVE").desc())
    )
    if enrollment is None:
        return {}
    lines: dict[str, int] = {}
    for structure in (
        await db.scalars(
            select(FeeStructure).where(
                FeeStructure.school_id == invoice.school_id,
                FeeStructure.academic_year == invoice.academic_year,
                FeeStructure.class_id == enrollment.class_id,
            )
        )
    ).all():
        lines[structure.fee_type] = lines.get(structure.fee_type, 0) + int(structure.amount)
    return lines


def amount_for(mode: str, value: Decimal, base: int) -> int:
    if mode == "PERCENT":
        return int((Decimal(base) * Decimal(value) / Decimal(100)).to_integral_value())
    return int(Decimal(value).to_integral_value())


async def approved_adjustments(db: AsyncSession, invoice_id: int) -> list[FeeAdjustment]:
    return list(
        (
            await db.scalars(
                select(FeeAdjustment).where(
                    FeeAdjustment.invoice_id == invoice_id, FeeAdjustment.status == "APPROVED"
                )
            )
        ).all()
    )


async def recalculate_invoice(db: AsyncSession, invoice: Invoice) -> None:
    """Total = gross - approved reductions + approved charges; then balance and status."""
    gross = gross_of(invoice)
    invoice.gross_amount = gross
    reductions = charges = 0
    for adjustment in await approved_adjustments(db, invoice.id):
        if adjustment.kind in CHARGES:
            charges += int(adjustment.amount)
        else:
            reductions += int(adjustment.amount)
    reductions = min(reductions, gross)
    invoice.adjustment_amount = reductions - charges
    invoice.total_amount = gross - invoice.adjustment_amount
    settle(invoice)


async def adjustment_base(db: AsyncSession, invoice: Invoice, fee_type: Optional[str]) -> int:
    if fee_type is None:
        return gross_of(invoice)
    lines = await fee_lines(db, invoice)
    if fee_type not in lines:
        raise HTTPException(status_code=422, detail=f"The invoice has no {fee_type} fee")
    return lines[fee_type]


async def check_reductions_fit(db: AsyncSession, invoice: Invoice, extra: int) -> None:
    approved = sum(int(a.amount) for a in await approved_adjustments(db, invoice.id) if a.kind not in CHARGES)
    if approved + extra > gross_of(invoice):
        raise HTTPException(status_code=422, detail="Adjustments cannot exceed the fees charged")


def decide(adjustment: FeeAdjustment, status: str, user_id: int, note: Optional[str]) -> None:
    adjustment.status = status
    adjustment.decided_by = user_id
    adjustment.decided_at = datetime.now(timezone.utc)
    adjustment.decision_note = note


def payload(adjustment: FeeAdjustment) -> dict:
    return {
        "id": adjustment.id,
        "student_id": adjustment.student_id,
        "invoice_id": adjustment.invoice_id,
        "academic_year": adjustment.academic_year,
        "kind": adjustment.kind,
        "direction": "CHARGE" if adjustment.kind in CHARGES else "REDUCTION",
        "fee_type": adjustment.fee_type,
        "mode": adjustment.mode,
        "value": float(adjustment.value),
        "amount": int(adjustment.amount),
        "reason": adjustment.reason,
        "reference": adjustment.reference,
        "status": adjustment.status,
        "requested_by": adjustment.requested_by,
        "decided_by": adjustment.decided_by,
        "decided_at": adjustment.decided_at.isoformat() if adjustment.decided_at else None,
        "decision_note": adjustment.decision_note,
        "created_at": adjustment.created_at.isoformat() if adjustment.created_at else None,
    }
