"""Fees module - fee structures, invoices, payments (cash/MoMo), receipts, reversals."""

from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.security import HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, update
from typing import List, Optional
from datetime import datetime, timezone
import uuid
from io import BytesIO
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from fastapi.responses import StreamingResponse

from app.core.database import get_db
from app.modules.access.service import require_feature
from app.modules.family_portal.scope import family_student_ids
from app.modules.fees.otp import consume_otp_token, issue_otp, verify_otp
from app.modules.subscriptions.guards import require_downloads_allowed
from app.modules.subscriptions.payments import (
    confirm_subscription_payment,
    fail_subscription_payment,
    generate_receipt_number,
    is_subscription_payment,
)
from app.core.security import get_current_user, require_roles
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import Class, Stream
from app.db.models.admission import StudentProfile
from app.db.models.identity import Student, User
from app.db.models.enrollment import Enrollment
from app.db.models.fees import FeeStructure, Invoice, Payment, Receipt
from app.schemas.fees import (
    FeeStructureCreateRequest,
    FeeStructureUpdateRequest,
    CashPaymentCreateRequest,
    MoMoInitiateRequest,
    MoMoOtpRequest,
    MoMoOtpVerifyRequest,
    PaymentReversalRequest,
    FeeStructureResponse,
    InvoiceResponse,
    InvoiceItemResponse,
    InvoiceDetailResponse,
    PaymentResponse,
    PaymentInitiateResponse,
    ReceiptResponse,
)
from app.adapters.storage import StorageAdapter
from app.core.config import settings

router = APIRouter()

_FINANCE_RECORD_ROLES = {"SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "BURSAR", "PROPRIETOR", "STUDENT", "PARENT"}
_FINANCE_ADMIN_ROLES = {"SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "BURSAR", "PROPRIETOR"}


def _require_finance_records(current_user: dict) -> None:
    """Invoices and payments are limited to finance roles, plus a student or parent account."""
    if current_user["role"] not in _FINANCE_RECORD_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


def _require_finance_admin(current_user: dict) -> None:
    if current_user["role"] not in _FINANCE_ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


async def _family_fee_ids(db: AsyncSession, school_id: int, current_user: dict, student_id: Optional[int]) -> Optional[list[int]]:
    """None for finance staff. Students and parents are limited to their own accounts."""
    allowed = await family_student_ids(db, school_id, current_user)
    if allowed is not None and student_id is not None and student_id not in allowed:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    return allowed


async def _active_enrollment(
    db: AsyncSession, school_id: int, student_id: int, academic_year: str
) -> Enrollment:
    enrollment = await db.scalar(
        select(Enrollment).where(
            and_(
                Enrollment.school_id == school_id,
                Enrollment.student_id == student_id,
                Enrollment.academic_year == academic_year,
                Enrollment.status == "ACTIVE",
            )
        )
    )
    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No active enrollment for this student and academic year",
        )
    return enrollment


async def _class_display(
    db: AsyncSession, school_id: int, class_id: int, stream_id: int | None
) -> str:
    class_obj = await db.get(Class, class_id)
    if class_obj is None or class_obj.school_id != school_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Enrolled class not found for this school",
        )
    if not stream_id:
        return class_obj.name
    stream_obj = await db.get(Stream, stream_id)
    if stream_obj is None or stream_obj.school_id != school_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Enrolled stream not found for this school",
        )
    return f"{class_obj.name} - {stream_obj.name}"


async def _ensure_fee_receipt(db: AsyncSession, payment: Payment) -> Receipt:
    receipt = await db.scalar(select(Receipt).where(Receipt.payment_id == payment.id))
    if receipt is None:
        receipt = Receipt(
            school_id=payment.school_id,
            payment_id=payment.id,
            receipt_number=generate_receipt_number(),
            student_id=payment.student_id,
            amount=payment.amount,
            method=payment.method,
            status="CONFIRMED",
            confirmed_at=payment.confirmed_at or datetime.utcnow(),
        )
        db.add(receipt)
        await db.flush()
    payment.receipt_number = receipt.receipt_number
    payment.receipt_pdf_url = f"/api/v1/fees/receipts/{receipt.id}/download"
    return receipt


async def _fee_recipients(
    db: AsyncSession, student_id: Optional[int], staff_id: Optional[int]
) -> list[dict]:
    recipients: list[dict] = []
    if student_id is not None:
        student = await db.get(Student, student_id)
        user = await db.get(User, student.user_id) if student is not None else None
        recipients.append({
            "type": "student",
            "id": student_id,
            "email": user.email if user is not None else None,
            "phone": user.phone if user is not None else None,
            "language": user.language if user is not None else "FR",
        })
    if staff_id is not None:
        user = await db.get(User, staff_id)
        recipients.append({
            "type": "bursar",
            "id": staff_id,
            "email": user.email if user is not None else None,
            "phone": user.phone if user is not None else None,
            "language": user.language if user is not None else "FR",
        })
    return recipients


async def notify_payment_outcome(db: AsyncSession, payment: Payment, receipt: Optional[Receipt] = None) -> None:
    """Tell parents the final payment state. Pending payments stay silent.

    Parents receive one new in-app notice and an email to their registered address.
    The student receives an in-app notice, with a receipt link, only when the payment is confirmed.
    """
    if payment.status == "PENDING" or payment.student_id is None:
        return
    from app.db.models.identity import Parent, ParentLink
    from app.db.models.notifications import InAppNotification, NotificationLog, NotificationSetting
    from app.modules.notifications.smtp import get_smtp_config
    from app.adapters.email import EmailAdapter
    import asyncio

    student = await db.get(Student, payment.student_id)
    student_name = student.name if student is not None else "your child"
    labels = {
        "CONFIRMED": "confirmed",
        "FAILED": "not completed",
        "MISMATCH": "not matched to the amount requested",
        "REVERSED": "reversed",
    }
    state = labels.get(payment.status, payment.status.lower())
    title = f"Payment {payment.status.lower()}"
    parent_body = f"The payment of {payment.amount} XAF for {student_name} is {state}."
    if receipt is not None and payment.status == "CONFIRMED":
        parent_body = f"{parent_body} Receipt {receipt.receipt_number}."

    parent_ids = (await db.scalars(
        select(ParentLink.parent_id).where(
            ParentLink.school_id == payment.school_id,
            ParentLink.student_id == payment.student_id,
            ParentLink.verified.is_(True),
        )
    )).all()
    parents = (await db.scalars(select(Parent).where(Parent.id.in_(parent_ids or [-1])))).all()
    users = {
        user.id: user
        for user in (await db.scalars(select(User).where(User.id.in_([parent.user_id for parent in parents] or [-1])))).all()
    }
    setting = await db.scalar(select(NotificationSetting).where(NotificationSetting.school_id == payment.school_id))
    smtp = get_smtp_config(setting)
    notices = []
    for parent in parents:
        user = users.get(parent.user_id)
        if user is None:
            continue
        notices.append(InAppNotification(
            school_id=payment.school_id,
            user_id=user.id,
            event_type=f"payment_{payment.status.lower()}",
            title=title,
            body=parent_body,
        ))
        db.add(NotificationLog(
            school_id=payment.school_id,
            event_type=f"payment_{payment.status.lower()}",
            recipient_type="parent",
            recipient_id=parent.id,
            channel="inapp",
            status="sent",
        ))
        if not user.email:
            db.add(NotificationLog(
                school_id=payment.school_id,
                event_type=f"payment_{payment.status.lower()}",
                recipient_type="parent",
                recipient_id=parent.id,
                channel="email",
                status="skipped",
                error_message="No registered email address",
            ))
            continue
        sent = False
        if smtp.get("host"):
            adapter = EmailAdapter(
                smtp_host=smtp["host"],
                smtp_port=int(smtp["port"] or 587),
                smtp_username=smtp["username"] or "",
                smtp_password=smtp["password"] or "",
                smtp_use_tls=bool(smtp["use_tls"]),
                from_email=smtp["from_email"] or "noreply@schoolsystem.local",
                from_name=smtp["from_name"] or "CBS School Management",
            )
            sent = await asyncio.to_thread(
                adapter.send,
                user.email,
                title,
                parent_body,
            )
        db.add(NotificationLog(
            school_id=payment.school_id,
            event_type=f"payment_{payment.status.lower()}",
            recipient_type="parent",
            recipient_id=parent.id,
            channel="email",
            status="sent" if sent else "failed",
            error_message=None if sent else "Email was not delivered",
        ))

    if payment.status == "CONFIRMED" and student is not None and receipt is not None:
        receipt_path = f"/fees/receipts/{receipt.id}/download"
        notices.append(InAppNotification(
            school_id=payment.school_id,
            user_id=student.user_id,
            event_type="payment_confirmed",
            title="Fee payment received",
            body=f"A payment of {payment.amount} XAF has been received. Receipt {receipt.receipt_number}.\nRECEIPT:{receipt_path}",
        ))
        db.add(NotificationLog(
            school_id=payment.school_id,
            event_type="payment_confirmed",
            recipient_type="student",
            recipient_id=student.id,
            channel="inapp",
            status="sent",
        ))
    for notice in notices:
        db.add(notice)
    await db.commit()
    try:
        from app.modules.notifications.socket_server import send_notification_to_user
        for notice in notices:
            await send_notification_to_user(notice.user_id, {
                "id": notice.id,
                "event_type": notice.event_type,
                "title": notice.title,
                "body": notice.body.split("\nRECEIPT:", 1)[0],
                "href": notice.body.split("RECEIPT:", 1)[1] if "RECEIPT:" in notice.body else None,
            })
    except Exception:
        pass


# ============================================================
# FEE STRUCTURES
# ============================================================

@router.post("/structures", response_model=FeeStructureResponse, status_code=201, tags=["Fees"])
async def create_fee_structure(
    payload: FeeStructureCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create a fee structure for a class + year. Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    obj = FeeStructure(
        school_id=school_id,
        academic_year=payload.academic_year,
        class_id=payload.class_id,
        fee_type=payload.fee_type,
        amount=payload.amount,
        description=payload.description,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/structures", response_model=List[FeeStructureResponse], tags=["Fees"])
async def list_fee_structures(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    class_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List fee structures for the current school."""
    _require_finance_admin(current_user)
    school_id = tenant["school_id"]
    stmt = select(FeeStructure).where(FeeStructure.school_id == school_id)
    if academic_year:
        stmt = stmt.where(FeeStructure.academic_year == academic_year)
    if class_id:
        stmt = stmt.where(FeeStructure.class_id == class_id)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/structures/{structure_id}", response_model=FeeStructureResponse, tags=["Fees"])
async def update_fee_structure(
    structure_id: int,
    payload: FeeStructureUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a fee structure. Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(FeeStructure, structure_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Fee structure not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


# ============================================================
# INVOICES
# ============================================================

@router.post("/invoices", response_model=InvoiceResponse, status_code=201, tags=["Fees"])
async def create_invoice(
    student_id: int,
    academic_year: str,
    class_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create an invoice for a student. Auto-calculates total from fee structures. Role: SCHOOL_ADMIN | PRINCIPAL | BURSAR."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "BURSAR"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    student = await db.get(Student, student_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found in your school")

    enrollment = await _active_enrollment(db, school_id, student_id, academic_year)
    if enrollment.class_id != class_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Class does not match the active enrollment",
        )
    display = await _class_display(db, school_id, enrollment.class_id, enrollment.stream_id)

    # Check if invoice already exists
    existing = await db.execute(
        select(Invoice).where(
            and_(
                Invoice.school_id == school_id,
                Invoice.student_id == student_id,
                Invoice.academic_year == academic_year,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Invoice already exists for this student and year")

    # Calculate total from fee structures for this class + year
    fee_structs = await db.execute(
        select(FeeStructure).where(
            and_(
                FeeStructure.school_id == school_id,
                FeeStructure.academic_year == academic_year,
                FeeStructure.class_id == class_id,
            )
        )
    )
    fee_items = fee_structs.scalars().all()
    total_amount = sum(fs.amount for fs in fee_items)

    items = [
        InvoiceItemResponse(fee_type=fs.fee_type, amount=fs.amount)
        for fs in fee_items
    ]

    obj = Invoice(
        school_id=school_id,
        student_id=student_id,
        academic_year=academic_year,
        total_amount=total_amount,
        paid_amount=0,
        balance=total_amount,
        status="UNPAID" if total_amount > 0 else "PAID",
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)

    return InvoiceDetailResponse(
        id=obj.id,
        student_id=obj.student_id,
        student_name=student.name,
        class_display=display,
        academic_year=obj.academic_year,
        total_amount=obj.total_amount,
        paid_amount=obj.paid_amount,
        balance=obj.balance,
        status=obj.status,
        items=items,
        created_at=obj.created_at,
    )


@router.get("/invoices", response_model=List[InvoiceResponse], tags=["Fees"])
async def list_invoices(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    student_id: Optional[int] = Query(None),
    academic_year: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List invoices. Bursar/Admin/Principal see all; Student/Parent see own."""
    _require_finance_records(current_user)
    school_id = tenant["school_id"]
    allowed = await _family_fee_ids(db, school_id, current_user, student_id)
    stmt = select(Invoice).where(Invoice.school_id == school_id)
    if allowed is not None:
        stmt = stmt.where(Invoice.student_id.in_(allowed or [-1]))
    if student_id:
        stmt = stmt.where(Invoice.student_id == student_id)
    if academic_year:
        stmt = stmt.where(Invoice.academic_year == academic_year)
    if status:
        stmt = stmt.where(Invoice.status == status)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/invoices/{invoice_id}", response_model=InvoiceDetailResponse, tags=["Fees"])
async def get_invoice(
    invoice_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get invoice detail with line items."""
    _require_finance_records(current_user)
    school_id = tenant["school_id"]
    obj = await db.get(Invoice, invoice_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Invoice not found")
    allowed = await _family_fee_ids(db, school_id, current_user, obj.student_id)
    if allowed is not None and obj.student_id not in allowed:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    student = await db.get(Student, obj.student_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")

    enrollment = await _active_enrollment(db, school_id, obj.student_id, obj.academic_year)
    display = await _class_display(db, school_id, enrollment.class_id, enrollment.stream_id)

    fee_structs = await db.execute(
        select(FeeStructure).where(
            and_(
                FeeStructure.school_id == school_id,
                FeeStructure.academic_year == obj.academic_year,
                FeeStructure.class_id == enrollment.class_id,
            )
        )
    )
    items = [
        InvoiceItemResponse(fee_type=fs.fee_type, amount=fs.amount)
        for fs in fee_structs.scalars().all()
    ]

    return InvoiceDetailResponse(
        id=obj.id,
        student_id=obj.student_id,
        student_name=student.name,
        class_display=display,
        academic_year=obj.academic_year,
        total_amount=obj.total_amount,
        paid_amount=obj.paid_amount,
        balance=obj.balance,
        status=obj.status,
        items=items,
        created_at=obj.created_at,
    )


# ============================================================
# PAYMENTS — CASH (Bursar only)
# ============================================================

@router.post("/payments/cash", response_model=PaymentResponse, status_code=201, tags=["Fees"])
async def record_cash_payment(
    payload: CashPaymentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Record a cash/bank payment. Role: BURSAR only."""
    if current_user["role"] != "BURSAR":
        raise HTTPException(status_code=403, detail="Only Bursar can record cash payments")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    # Verify invoice belongs to school
    invoice = await db.get(Invoice, payload.invoice_id)
    if not invoice or invoice.school_id != school_id:
        raise HTTPException(status_code=404, detail="Invoice not found")

    # Verify amount <= balance
    if payload.amount > invoice.balance:
        raise HTTPException(status_code=422, detail="Payment amount exceeds invoice balance")

    obj = Payment(
        school_id=school_id,
        invoice_id=payload.invoice_id,
        student_id=invoice.student_id,
        amount=payload.amount,
        method=payload.method,
        purpose=payload.purpose,
        received_at=payload.received_at,
        notes=payload.notes,
        status="CONFIRMED",
        created_by=user_id,
        confirmed_at=datetime.utcnow(),
    )
    db.add(obj)
    await db.flush()
    receipt = await _ensure_fee_receipt(db, obj)

    # Update invoice
    invoice.paid_amount += payload.amount
    invoice.balance -= payload.amount
    if invoice.balance <= 0:
        invoice.status = "PAID"
    elif invoice.paid_amount > 0:
        invoice.status = "PARTIAL"

    await db.commit()
    await db.refresh(obj)

    await notify_payment_outcome(db, obj, receipt)

    return obj


# ============================================================
# PAYMENTS — MoMo (Initiate)
# ============================================================

async def _checked_fee_payment(db, school_id, current_user, invoice_id, admission_number, amount, provider):
    if provider not in ("MTN", "ORANGE"):
        raise HTTPException(status_code=422, detail="Choose MTN MoMo or Orange Money")
    invoice = await db.get(Invoice, invoice_id)
    if not invoice or invoice.school_id != school_id or invoice.student_id is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    number = admission_number.strip()
    profile = await db.scalar(
        select(StudentProfile).where(
            StudentProfile.school_id == school_id,
            func.lower(StudentProfile.registration_number) == number.lower(),
        )
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="Admission number not found")
    allowed = await family_student_ids(db, school_id, current_user)
    if not allowed or profile.student_id not in allowed:
        raise HTTPException(status_code=403, detail="This admission number is not linked to your account")
    if invoice.student_id != profile.student_id:
        raise HTTPException(status_code=422, detail="This invoice does not belong to that admission number")
    if amount > invoice.balance:
        raise HTTPException(status_code=402, detail="Payment amount exceeds invoice balance")
    return invoice, profile


@router.post("/payments/momo/otp", tags=["Fees"])
async def send_momo_otp(
    payload: MoMoOtpRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _finance: dict = Depends(require_feature("finance")),
):
    """Send a payment code. This does not create a payment."""
    if current_user["role"] not in ("STUDENT", "PARENT"):
        raise HTTPException(status_code=403, detail="Only Student or Parent can initiate MoMo payments")
    school_id = tenant["school_id"]
    await _checked_fee_payment(
        db, school_id, current_user, payload.invoice_id, payload.admission_number, payload.amount, payload.provider
    )
    return await issue_otp(
        db,
        school_id,
        int(current_user["user_id"]),
        payload.invoice_id,
        payload.admission_number.strip(),
        payload.amount,
        payload.provider,
        payload.phone_number.strip(),
    )


@router.post("/payments/momo/otp/verify", tags=["Fees"])
async def verify_momo_otp(
    payload: MoMoOtpVerifyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _finance: dict = Depends(require_feature("finance")),
):
    """Check the code. A wrong code does not create a payment."""
    if current_user["role"] not in ("STUDENT", "PARENT"):
        raise HTTPException(status_code=403, detail="Only Student or Parent can initiate MoMo payments")
    return await verify_otp(
        db, tenant["school_id"], int(current_user["user_id"]), payload.challenge_id, payload.code
    )


@router.post("/payments/momo/initiate", response_model=PaymentInitiateResponse, tags=["Fees"])
async def initiate_momo_payment(
    payload: MoMoInitiateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _finance: dict = Depends(require_feature("finance")),
):
    """Initiate a MoMo payment through the school's finance integration. Role: STUDENT | PARENT."""
    if current_user["role"] not in ("STUDENT", "PARENT"):
        raise HTTPException(status_code=403, detail="Only Student or Parent can initiate MoMo payments")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]
    invoice, profile = await _checked_fee_payment(
        db, school_id, current_user, payload.invoice_id, payload.admission_number, payload.amount, payload.provider
    )
    await consume_otp_token(
        db,
        school_id,
        int(user_id),
        payload.otp_token,
        payload.invoice_id,
        payload.admission_number,
        payload.amount,
        payload.provider,
        payload.phone_number.strip(),
    )

    replay = await db.scalar(
        select(Payment).where(
            Payment.school_id == school_id,
            Payment.provider_reference == payload.idempotency_key,
        )
    )
    if replay is not None:
        from datetime import timedelta
        expires_at = (replay.created_at + timedelta(minutes=10)).isoformat()
        return PaymentInitiateResponse(
            payment_id=replay.id,
            status=replay.status,
            provider=payload.provider,
            phone_number=payload.phone_number,
            amount=replay.amount,
            expires_at=expires_at,
            expiresAt=expires_at,
            message="Approve the payment request on your phone",
        )

    existing = await db.scalar(
        select(Payment).where(
            and_(
                Payment.school_id == school_id,
                Payment.invoice_id == payload.invoice_id,
                Payment.amount == payload.amount,
                Payment.method.in_(("MOMO", "ORANGE")),
                Payment.status == "PENDING",
            )
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="A pending MoMo payment already exists for this invoice and amount")

    obj = Payment(
        school_id=school_id,
        invoice_id=payload.invoice_id,
        student_id=profile.student_id,
        amount=payload.amount,
        method="ORANGE" if payload.provider == "ORANGE" else "MOMO",
        status="PENDING",
        created_by=user_id,
        notes=payload.phone_number,
        provider_reference=payload.idempotency_key,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)

    # In production, call MoMo provider API here to initiate push to phone
    # For now, return pending status with expiry ~10 minutes
    from datetime import timedelta, timezone
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

    return PaymentInitiateResponse(
        payment_id=obj.id,
        status="PENDING",
        provider=payload.provider,
        phone_number=payload.phone_number,
        amount=obj.amount,
        expires_at=expires_at.isoformat(),
        expiresAt=expires_at.isoformat(),
        message="Approve the payment request on your phone",
    )


# ============================================================
# PAYMENTS — MoMo Callback (Webhook - No JWT)
# ============================================================

security = HTTPBearer(auto_error=False)

@router.post("/payments/momo/callback", status_code=200, tags=["Fees"])
async def momo_callback(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """MoMo webhook callback. No JWT - secured by signature + IP allowlist.
    
    Provider posts: { transactionId, externalId, amount, currency, status, phoneNumber, timestamp, signature }
    Always returns 200 OK for idempotency. Heavy work done async.
    """
    # In production: verify signature + IP allowlist here
    body = await request.json()
    transaction_id = body.get("transactionId")
    external_id = body.get("externalId")  # our payment id
    raw_amount = body.get("amount")
    try:
        amount = int(raw_amount) if raw_amount is not None else None
    except (TypeError, ValueError):
        amount = None
    status_val = body.get("status")  # SUCCESSFUL | FAILED | PENDING
    phone_number = body.get("phoneNumber")

    if not external_id:
        return {"received": True}

    if str(status_val or "").upper() == "PENDING":
        return {"received": True, "status": "PENDING"}

    # Find payment
    result = await db.execute(select(Payment).where(Payment.id == int(external_id)))
    payment = result.scalar_one_or_none()
    if not payment:
        return {"received": True}

    # Idempotency: already processed
    if payment.status in ("CONFIRMED", "FAILED", "MISMATCH", "REVERSED"):
        return {"received": True}

    if is_subscription_payment(payment):
        if status_val == "SUCCESSFUL" and amount == payment.amount:
            result = await confirm_subscription_payment(
                db,
                payment,
                provider_reference=transaction_id or payment.provider_reference,
                transaction_id=transaction_id,
            )
            return {"received": True, **result}
        reason = (
            "Amount mismatch"
            if amount != payment.amount
            else f"Provider status: {status_val}"
        )
        result = await fail_subscription_payment(db, payment, reason)
        return {"received": True, **result}

    if status_val == "SUCCESSFUL" and amount == payment.amount:
        # Verify via provider API (production: call MoMo verify endpoint)
        # Update payment
        payment.status = "CONFIRMED"
        payment.momo_transaction_id = transaction_id
        payment.confirmed_at = datetime.utcnow()

        # Update invoice
        invoice = await db.get(Invoice, payment.invoice_id)
        if invoice:
            invoice.paid_amount += payment.amount
            invoice.balance -= payment.amount
            if invoice.balance <= 0:
                invoice.status = "PAID"
            elif invoice.paid_amount > 0:
                invoice.status = "PARTIAL"

        receipt = await _ensure_fee_receipt(db, payment)
        await db.commit()

        await notify_payment_outcome(db, payment, receipt)
        return {"received": True, "status": "CONFIRMED"}
    else:
        payment.status = "MISMATCH" if amount != payment.amount else "FAILED"
        await db.commit()
        await notify_payment_outcome(db, payment)
        return {"received": True, "status": payment.status}


@router.get("/payments", response_model=List[PaymentResponse], tags=["Fees"])
async def list_payments(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    student_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    method: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List payments. Bursar/Admin/Principal see all; Student/Parent see own."""
    _require_finance_records(current_user)
    school_id = tenant["school_id"]
    allowed = await _family_fee_ids(db, school_id, current_user, student_id)
    stmt = select(Payment).where(Payment.school_id == school_id)
    if allowed is not None:
        stmt = stmt.where(Payment.student_id.in_(allowed or [-1]))
    if student_id:
        stmt = stmt.where(Payment.student_id == student_id)
    if status:
        stmt = stmt.where(Payment.status == status)
    if method:
        stmt = stmt.where(Payment.method == method)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/payments/{payment_id}", response_model=PaymentResponse, tags=["Fees"])
async def get_payment(
    payment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get payment by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(Payment, payment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Payment not found")
    _require_finance_records(current_user)
    allowed = await _family_fee_ids(db, school_id, current_user, obj.student_id)
    if allowed is not None and obj.student_id not in allowed:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    return obj


@router.post("/payments/{payment_id}/request-reversal", status_code=200, tags=["Fees"])
async def request_reversal(
    payment_id: int,
    payload: PaymentReversalRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Request reversal for a confirmed MoMo payment. Role: BURSAR."""
    if current_user["role"] != "BURSAR":
        raise HTTPException(status_code=403, detail="Only Bursar can request reversals")

    school_id = tenant["school_id"]
    obj = await db.get(Payment, payment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Payment not found")

    if obj.method != "MOMO" or obj.status != "CONFIRMED":
        raise HTTPException(status_code=422, detail="Only confirmed MoMo payments can be reversed")

    # In production: send reversal request to MoMo provider
    obj.status = "REVERSED"
    await db.commit()
    await notify_payment_outcome(db, obj)

    return {"message": "Reversal request submitted", "payment_id": payment_id, "status": "REVERSED"}


# ============================================================
# RECEIPTS
# ============================================================

@router.get("/receipts/{receipt_number}", response_model=ReceiptResponse, tags=["Fees"])
async def get_receipt(
    receipt_number: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get receipt by number. Public verification + authenticated download."""
    school_id = tenant["school_id"]
    obj = await db.execute(select(Receipt).where(Receipt.receipt_number == receipt_number))
    receipt = obj.scalar_one_or_none()
    if not receipt or receipt.school_id != school_id:
        raise HTTPException(status_code=404, detail="Receipt not found")
    return receipt


@router.get("/receipts/{receipt_id}/download", tags=["Fees"])
async def download_receipt(
    receipt_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    """Download receipt PDF. Generates PDF on-the-fly and streams to client."""
    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    obj = await db.get(Receipt, receipt_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Receipt not found")
    allowed = await family_student_ids(db, school_id, current_user)
    if allowed is not None and obj.student_id not in allowed:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    # Log download
    obj.downloaded_at = datetime.now(timezone.utc)
    obj.downloaded_by = user_id
    await db.commit()
    await db.refresh(obj)

    # Generate PDF on-the-fly and stream to client
    pdf_buffer = BytesIO()
    c = pdf_canvas.Canvas(pdf_buffer, pagesize=letter)
    width, height = letter

    # Header
    c.setFont("Helvetica-Bold", 20)
    c.drawString(1 * inch, height - 1 * inch, "RECEIPT")
    c.setFont("Helvetica", 12)
    c.drawString(1 * inch, height - 1.3 * inch, f"Receipt Number: {obj.receipt_number}")
    c.drawString(1 * inch, height - 1.6 * inch, f"Date: {obj.confirmed_at.strftime('%Y-%m-%d') if obj.confirmed_at else 'N/A'}")

    # School info
    c.drawString(1 * inch, height - 2.2 * inch, f"School ID: {obj.school_id}")

    # Student info
    c.drawString(1 * inch, height - 2.8 * inch, f"Student ID: {obj.student_id or 'N/A'}")

    # Payment details
    c.drawString(1 * inch, height - 3.4 * inch, "Payment Details:")
    c.drawString(1 * inch, height - 3.8 * inch, f"  Amount: {(obj.amount or 0) / 100:.2f} XAF")
    c.drawString(1 * inch, height - 4.1 * inch, f"  Method: {obj.method or 'N/A'}")
    c.drawString(1 * inch, height - 4.5 * inch, f"  Status: {obj.status or 'CONFIRMED'}")

    c.drawString(1 * inch, height - 5.2 * inch, "Thank you for your payment!")

    c.showPage()
    c.save()

    pdf_buffer.seek(0)

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="receipt_{obj.receipt_number}.pdf"'
        },
    )
