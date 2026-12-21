"""Fee adjustments API, mounted under /api/v1/fees."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.fees import FeeAdjustment, Invoice
from app.db.models.identity import Student
from app.modules.audit.service import record_academic_audit
from app.modules.fees import adjustments as service

router = APIRouter()


class AdjustmentRequest(BaseModel):
    student_id: int
    academic_year: Optional[str] = Field(None, pattern=r"^\d{4}-\d{4}$")
    kind: Literal["DISCOUNT", "SCHOLARSHIP", "WAIVER", "EXEMPTION", "LIBRARY_FINE"]
    fee_type: Optional[str] = Field(None, max_length=30)
    mode: Literal["PERCENT", "AMOUNT"]
    value: Decimal = Field(..., gt=0)
    reason: str = Field(..., min_length=3, max_length=500)
    reference: Optional[str] = Field(None, max_length=120)
    # A decider may approve in the same step.
    approve: bool = False


class DecisionRequest(BaseModel):
    note: Optional[str] = Field(None, max_length=500)


def _require(current_user: dict, roles: set[str]) -> None:
    if current_user.get("role") not in roles:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


async def _invoice_for(db: AsyncSession, school_id: int, student_id: int, academic_year: Optional[str]) -> Invoice:
    stmt = select(Invoice).where(
        Invoice.school_id == school_id,
        Invoice.student_id == student_id,
        Invoice.owner_type != "TENANT_SUBSCRIPTION",
    )
    if academic_year:
        stmt = stmt.where(Invoice.academic_year == academic_year)
    invoice = await db.scalar(stmt.order_by(Invoice.academic_year.desc(), Invoice.id.desc()))
    if invoice is None:
        raise HTTPException(status_code=404, detail="No invoice found for this student and year")
    return invoice


async def _adjustment(db: AsyncSession, school_id: int, adjustment_id: int) -> FeeAdjustment:
    adjustment = await db.get(FeeAdjustment, adjustment_id)
    if adjustment is None or adjustment.school_id != school_id:
        raise HTTPException(status_code=404, detail="Adjustment not found")
    return adjustment


def _audit(db, current_user, adjustment: FeeAdjustment, action: str, old=None, new=None) -> None:
    record_academic_audit(
        db,
        school_id=adjustment.school_id,
        user_id=int(current_user["user_id"]),
        action=action,
        entity="fee_adjustment",
        entity_id=str(adjustment.id),
        academic_year=adjustment.academic_year,
        old_value=old,
        new_value=new,
    )


@router.post("/adjustments", status_code=201, tags=["Fees"])
async def request_adjustment(
    payload: AdjustmentRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Request a discount, scholarship, waiver, exemption or library fine for a student's invoice.
    Role: BURSAR | PRINCIPAL | SCHOOL_ADMIN. Set approve=true to approve at once."""
    _require(current_user, service.REQUESTERS)
    school_id = tenant["school_id"]
    student = await db.get(Student, payload.student_id)
    if student is None or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")
    if payload.mode == "PERCENT" and payload.value > 100:
        raise HTTPException(status_code=422, detail="A percentage cannot exceed 100")
    invoice = await _invoice_for(db, school_id, student.id, payload.academic_year)
    fee_type = payload.fee_type.upper() if payload.fee_type else None
    base = await service.adjustment_base(db, invoice, fee_type)
    amount = service.amount_for(payload.mode, payload.value, base)
    if amount <= 0:
        raise HTTPException(status_code=422, detail="The adjustment amount must be above zero")
    if payload.kind not in service.CHARGES:
        if amount > base:
            raise HTTPException(status_code=422, detail="Adjustments cannot exceed the fees charged")
        if payload.approve:
            await service.check_reductions_fit(db, invoice, amount)

    adjustment = FeeAdjustment(
        school_id=school_id,
        student_id=student.id,
        invoice_id=invoice.id,
        academic_year=invoice.academic_year,
        kind=payload.kind,
        fee_type=fee_type,
        mode=payload.mode,
        value=payload.value,
        amount=amount,
        reason=payload.reason,
        reference=payload.reference,
        status="PENDING",
        requested_by=int(current_user["user_id"]),
    )
    db.add(adjustment)
    await db.flush()
    _audit(db, current_user, adjustment, "FEE_ADJUSTMENT_REQUEST", new=service.payload(adjustment))
    if payload.approve:
        _require(current_user, service.DECIDERS)
        service.decide(adjustment, "APPROVED", int(current_user["user_id"]), None)
        await service.recalculate_invoice(db, invoice)
        _audit(db, current_user, adjustment, "FEE_ADJUSTMENT_APPROVE", new={"status": "APPROVED"})
    await db.commit()
    await db.refresh(adjustment)
    return service.payload(adjustment)


@router.get("/adjustments", tags=["Fees"])
async def list_adjustments(
    student_id: Optional[int] = None,
    status: Optional[str] = None,
    kind: Optional[str] = None,
    academic_year: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Adjustments of this school. Finance staff, principal and proprietor."""
    _require(current_user, service.VIEWERS)
    stmt = select(FeeAdjustment).where(FeeAdjustment.school_id == tenant["school_id"])
    if student_id:
        stmt = stmt.where(FeeAdjustment.student_id == student_id)
    if status:
        stmt = stmt.where(FeeAdjustment.status == status.upper())
    if kind:
        stmt = stmt.where(FeeAdjustment.kind == kind.upper())
    if academic_year:
        stmt = stmt.where(FeeAdjustment.academic_year == academic_year)
    rows = (await db.scalars(stmt.order_by(FeeAdjustment.created_at.desc()))).all()
    return [service.payload(row) for row in rows]


async def _decide(adjustment_id, payload, target, allowed_from, action, db, current_user, tenant, note_required=False):
    _require(current_user, service.DECIDERS)
    adjustment = await _adjustment(db, tenant["school_id"], adjustment_id)
    if adjustment.status not in allowed_from:
        raise HTTPException(status_code=409, detail=f"A {adjustment.status.lower()} adjustment cannot be {target.lower()}")
    if note_required and not (payload.note or "").strip():
        raise HTTPException(status_code=422, detail="A reason is required")
    invoice = await db.get(Invoice, adjustment.invoice_id)
    if target == "APPROVED" and adjustment.kind not in service.CHARGES:
        await service.check_reductions_fit(db, invoice, int(adjustment.amount))
    previous = adjustment.status
    service.decide(adjustment, target, int(current_user["user_id"]), payload.note)
    await db.flush()
    await service.recalculate_invoice(db, invoice)
    _audit(db, current_user, adjustment, action, old={"status": previous}, new={"status": target, "note": payload.note})
    await db.commit()
    await db.refresh(adjustment)
    return service.payload(adjustment)


@router.post("/adjustments/{adjustment_id}/approve", tags=["Fees"])
async def approve_adjustment(
    adjustment_id: int,
    payload: DecisionRequest = DecisionRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Approve a pending adjustment; the invoice total, balance and status are recomputed."""
    return await _decide(adjustment_id, payload, "APPROVED", {"PENDING"}, "FEE_ADJUSTMENT_APPROVE", db, current_user, tenant)


@router.post("/adjustments/{adjustment_id}/reject", tags=["Fees"])
async def reject_adjustment(
    adjustment_id: int,
    payload: DecisionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Reject a pending adjustment (reason required)."""
    return await _decide(adjustment_id, payload, "REJECTED", {"PENDING"}, "FEE_ADJUSTMENT_REJECT", db, current_user, tenant, True)


@router.post("/adjustments/{adjustment_id}/revoke", tags=["Fees"])
async def revoke_adjustment(
    adjustment_id: int,
    payload: DecisionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Withdraw an approved adjustment (reason required); the invoice returns to its previous total."""
    return await _decide(adjustment_id, payload, "REVOKED", {"APPROVED"}, "FEE_ADJUSTMENT_REVOKE", db, current_user, tenant, True)
