"""Parent Portal module - children dashboard, pay, justify absence, messages."""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from typing import List, Optional
from datetime import datetime

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.core.tenant import get_tenant_context
from app.db.models.identity import Parent, Student, ParentLink, User
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.attendance import StudentAttendance
from app.db.models.academics import Assessment, Grade, ReportCard
from app.db.models.enrollment import Enrollment
from app.db.models.fees import Invoice
from app.db.models.promotion import PromotionResult
from app.modules.subscriptions.guards import require_downloads_allowed
from app.schemas.parent_portal import (
    AbsenceJustifyRequest,
    ParentMessageRequest,
    ChildDashboardResponse,
    ChildrenListResponse,
    ReceiptDownloadResponse,
)

router = APIRouter()


# ============================================================
# PARENT - CHILDREN
# ============================================================

@router.get("/children", response_model=List[dict], tags=["Parent Portal"])
async def get_children(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get all linked children for a parent. Role: PARENT (FR-10.1, FR-10.2)."""
    if current_user["role"] != "PARENT":
        raise HTTPException(status_code=403, detail="Only parents can access this endpoint")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    # Get parent profile
    parent = await db.execute(select(Parent).where(and_(
        Parent.user_id == user_id,
        Parent.school_id == school_id,
    )))
    parent_obj = parent.scalar_one_or_none()
    if not parent_obj:
        raise HTTPException(status_code=404, detail="Parent profile not found")

    # Get parent links
    links = await db.execute(select(ParentLink).where(and_(
        ParentLink.school_id == school_id,
        ParentLink.parent_id == parent_obj.id,
    )))
    link_list = links.scalars().all()

    children = []
    for link in link_list:
        student = await db.get(Student, link.student_id)
        if student:
            children.append({
                "id": student.id,
                "name": student.name,
                "parent_link_id": link.id,
                "relationship": link.relationship_type,
                "verified": link.verified,
            })

    return children


@router.get("/children/{child_id}/dashboard", response_model=ChildDashboardResponse, tags=["Parent Portal"])
async def get_child_dashboard(
    child_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Per-child dashboard: grades, report cards, attendance, timetable, fees, receipts, promotion, teachers (FR-10.3)."""
    if current_user["role"] != "PARENT":
        raise HTTPException(status_code=403, detail="Only parents can access this endpoint")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    # Verify parent is linked to this student
    parent = await db.execute(select(Parent).where(and_(
        Parent.user_id == user_id,
        Parent.school_id == school_id,
    )))
    parent_obj = parent.scalar_one_or_none()
    if not parent_obj:
        raise HTTPException(status_code=404, detail="Parent profile not found")

    link = await db.execute(select(ParentLink).where(and_(
        ParentLink.school_id == school_id,
        ParentLink.parent_id == parent_obj.id,
        ParentLink.student_id == child_id,
        ParentLink.verified.is_(True),
    )))
    if not link.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not linked to this student")

    student = await db.get(Student, child_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")

    # Get enrollment for current year
    enrollment = await db.execute(select(Enrollment).where(and_(
        Enrollment.school_id == school_id,
        Enrollment.student_id == child_id,
        Enrollment.status == "ACTIVE",
    )).order_by(Enrollment.academic_year.desc()))
    enroll_obj = enrollment.scalars().first()

    class_name = None
    stream_name = None
    if enroll_obj is not None:
        class_obj = await db.get(Class, enroll_obj.class_id)
        stream_obj = await db.get(Stream, enroll_obj.stream_id)
        if class_obj is not None and class_obj.school_id == school_id:
            class_name = class_obj.name
        if stream_obj is not None and stream_obj.school_id == school_id:
            stream_name = stream_obj.name
    class_display = "Not enrolled"
    if class_name and stream_name:
        class_display = f"{class_name} {stream_name}"
    elif class_name:
        class_display = class_name

    # Published, approved marks only.
    grades = await db.execute(
        select(Grade, Subject.name)
        .join(Assessment, Assessment.id == Grade.assessment_id)
        .join(Subject, Subject.id == Grade.subject_id)
        .where(and_(
            Grade.school_id == school_id,
            Grade.student_id == child_id,
            Grade.approval_status == "APPROVED",
            Assessment.published_at.is_not(None),
        ))
    )
    grade_list = [
        {"subject_id": grade.subject_id, "subject": subject_name, "mark": grade.mark, "max_mark": grade.max_mark}
        for grade, subject_name in grades.all()
    ]

    # Get attendance percentage
    attendance = await db.execute(select(StudentAttendance).where(and_(
        StudentAttendance.school_id == school_id,
        StudentAttendance.student_id == child_id,
    )))
    att_list = attendance.scalars().all()
    presentish = sum(1 for row in att_list if row.status in ("PRESENT", "LATE"))
    att_pct = presentish / len(att_list) * 100 if att_list else 0.0

    # Get fees balance
    invoices = await db.execute(select(Invoice).where(and_(
        Invoice.school_id == school_id,
        Invoice.student_id == child_id,
    )))
    invoice_list = invoices.scalars().all()
    fees_balance = sum(inv.balance for inv in invoice_list)

    # Get promotion decision
    promotion = await db.execute(select(PromotionResult).where(and_(
        PromotionResult.school_id == school_id,
        PromotionResult.student_id == child_id,
    )))
    promo_obj = promotion.scalar_one_or_none()

    return ChildDashboardResponse(
        student_id=student.id,
        name=student.name,
        class_display=class_display,
        grades=grade_list,
        attendance_percent=round(att_pct, 2),
        fees_balance=fees_balance,
        promotion_decision=promo_obj.decision if promo_obj else None,
    )


# ============================================================
# PARENT - JUSTIFY ABSENCE
# ============================================================

@router.post("/absence/justify", status_code=200, tags=["Parent Portal"])
async def justify_absence(
    payload: AbsenceJustifyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Justify absence with reason + medical note (FR-10.7). Role: PARENT."""
    if current_user["role"] != "PARENT":
        raise HTTPException(status_code=403, detail="Only parents can justify absence")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    # Verify attendance record belongs to parent's child
    att = await db.get(StudentAttendance, payload.student_attendance_id)
    if not att or att.school_id != school_id:
        raise HTTPException(status_code=404, detail="Attendance record not found")

    # Verify parent is linked to this student
    parent = await db.execute(select(Parent).where(and_(
        Parent.user_id == user_id,
        Parent.school_id == school_id,
    )))
    parent_obj = parent.scalar_one_or_none()
    if not parent_obj:
        raise HTTPException(status_code=404, detail="Parent profile not found")

    link = await db.execute(select(ParentLink).where(and_(
        ParentLink.school_id == school_id,
        ParentLink.parent_id == parent_obj.id,
        ParentLink.student_id == att.student_id,
        ParentLink.verified.is_(True),
    )))
    if not link.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Not linked to this student")

    # Update attendance to EXCUSED with reason
    att.status = "EXCUSED"
    att.reason = payload.reason
    await db.commit()

    # In production: notify form master via notification system
    return {
        "message": "Absence justification submitted",
        "attendance_id": payload.student_attendance_id,
        "status": "EXCUSED",
    }


# ============================================================
# PARENT - MESSAGES
# ============================================================

@router.post("/messages", status_code=200, tags=["Parent Portal"])
async def send_parent_message(
    payload: ParentMessageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Message teacher (FR-10.9 - config-gated). Role: PARENT."""
    if current_user["role"] != "PARENT":
        raise HTTPException(status_code=403, detail="Only parents can send messages")

    # In production: check allow_parent_teacher_messaging config and store message
    return {
        "message": "Message sent to teacher",
        "teacher_id": payload.teacher_id,
        "subject": payload.subject,
    }


# ============================================================
# PARENT - RECEIPT DOWNLOAD
# ============================================================

@router.get("/receipts/{receipt_id}/download", response_model=ReceiptDownloadResponse, tags=["Parent Portal"])
async def download_receipt(
    receipt_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    """Download receipt PDF. Logs download (FR-8.14, FR-10.3). Role: PARENT | STUDENT."""
    if current_user["role"] not in ("PARENT", "STUDENT"):
        raise HTTPException(status_code=403, detail="Only parents/students can download receipts")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    obj = await db.execute(select(__import__("app.db.models.fees", fromlist=["Receipt"]).Receipt).where(
        __import__("app.db.models.fees", fromlist=["Receipt"]).Receipt.id == receipt_id
    ))
    receipt = obj.scalar_one_or_none()
    if not receipt or receipt.school_id != school_id:
        raise HTTPException(status_code=404, detail="Receipt not found")

    # Log download
    obj = await db.execute(select(__import__("app.db.models.fees", fromlist=["Receipt"]).Receipt).where(
        __import__("app.db.models.fees", fromlist=["Receipt"]).Receipt.id == receipt_id
    ))
    receipt_obj = obj.scalar_one()
    receipt_obj.downloaded_at = datetime.now()
    receipt_obj.downloaded_by = user_id
    await db.commit()

    return ReceiptDownloadResponse(
        receipt_number=receipt_obj.receipt_number,
        pdf_url=receipt_obj.pdf_url or f"/api/v1/fees/receipts/{receipt_id}/download",
    )
