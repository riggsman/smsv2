"""Reports module - CSV/PDF exports, dashboard KPIs."""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from typing import List, Optional
from datetime import date, datetime, timezone

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.core.tenant import get_tenant_context
from app.modules.subscriptions.guards import require_downloads_allowed
from app.db.models.identity import User, Student, Teacher
from app.db.models.fees import Invoice, Payment
from app.db.models.attendance import StudentAttendance, TeacherAttendance
from app.db.models.promotion import PromotionResult
from app.db.models.reports import ReportExport
from app.db.models.academics import Grade, ReportCard, Assessment
from app.db.models.academic_structure import Stream, Subject
from app.db.models.enrollment import Enrollment
from app.modules.reports.service import REPORT_ROOT, REPORT_ROLE_MAP, create_report_export

from app.schemas.reports import (
    ReportCardGenerateRequest,
    ReportCardPublishRequest,
    FeeReportRequest,
    AttendanceReportRequest,
    GradeReportRequest,
    PromotionReportRequest,
    ReportExportResponse,
    KPIResponse,
)

router = APIRouter()


def _parse_report_date(value: str) -> date:
    try:
        return date.fromisoformat(value[:10])
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Dates must use ISO format YYYY-MM-DD")


# ============================================================
# DASHBOARD KPIs
# ============================================================

@router.get("/dashboard/kpis", response_model=List[KPIResponse], tags=["Reports"])
async def get_dashboard_kpis(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Dashboard KPIs per role (FR-11.3)."""
    school_id = tenant["school_id"]
    role = current_user["role"]

    kpis = []

    if role == "SUPER_ADMIN":
        # Platform-level KPIs
        total_schools = await db.execute(select(func.count(User.id)).select_from(__import__("app.db.models.identity", fromlist=["School"]).School))
        kpis.append(KPIResponse(label="Total Schools", value=total_schools.scalar() or 0))
    elif role in ("SCHOOL_ADMIN", "PRINCIPAL"):
        # Academic KPIs
        total_students = await db.execute(
            select(func.count(Enrollment.id)).where(
                and_(
                    Enrollment.school_id == school_id,
                    Enrollment.status == "ACTIVE",
                )
            )
        )
        kpis.append(KPIResponse(label="Total Students", value=total_students.scalar() or 0))

        total_teachers = await db.execute(
            select(func.count(__import__("app.db.models.identity", fromlist=["Teacher"]).Teacher.id)).where(
                __import__("app.db.models.identity", fromlist=["Teacher"]).Teacher.school_id == school_id,
            )
        )
        kpis.append(KPIResponse(label="Total Teachers", value=total_teachers.scalar() or 0))
    elif role == "BURSAR":
        # Fee KPIs
        total_invoiced = await db.execute(
            select(func.coalesce(func.sum(Invoice.total_amount), 0)).where(
                Invoice.school_id == school_id,
            )
        )
        kpis.append(KPIResponse(label="Total Invoiced (XAF)", value=total_invoiced.scalar() or 0))

        total_paid = await db.execute(
            select(func.coalesce(func.sum(Invoice.paid_amount), 0)).where(
                Invoice.school_id == school_id,
            )
        )
        kpis.append(KPIResponse(label="Total Paid (XAF)", value=total_paid.scalar() or 0))

        total_balance = await db.execute(
            select(func.coalesce(func.sum(Invoice.balance), 0)).where(
                Invoice.school_id == school_id,
            )
        )
        kpis.append(KPIResponse(label="Outstanding Balance (XAF)", value=total_balance.scalar() or 0))
    elif role == "TEACHER":
        # Teacher KPIs - classes taught
        user_id = current_user["user_id"]
        teacher = await db.execute(
            select(__import__("app.db.models.identity", fromlist=["Teacher"]).Teacher).where(
                __import__("app.db.models.identity", fromlist=["Teacher"]).Teacher.user_id == user_id,
                __import__("app.db.models.identity", fromlist=["Teacher"]).Teacher.school_id == school_id,
            )
        )
        teacher_obj = teacher.scalar_one_or_none()
        if teacher_obj:
            total_classes = await db.execute(
                select(func.count(__import__("app.db.models.teachers", fromlist=["TeacherAssignment"]).TeacherAssignment.id)).where(
                    __import__("app.db.models.teachers", fromlist=["TeacherAssignment"]).TeacherAssignment.teacher_id == teacher_obj.id,
                )
            )
            kpis.append(KPIResponse(label="Classes Taught", value=total_classes.scalar() or 0))
    elif role == "STUDENT":
        # Student KPIs
        user_id = current_user["user_id"]
        student = await db.execute(
            select(__import__("app.db.models.identity", fromlist=["Student"]).Student).where(
                __import__("app.db.models.identity", fromlist=["Student"]).Student.user_id == user_id,
                __import__("app.db.models.identity", fromlist=["Student"]).Student.school_id == school_id,
            )
        )
        student_obj = student.scalar_one_or_none()
        if student_obj:
            total_grades = await db.execute(
                select(func.count(Grade.id)).where(
                    and_(
                        Grade.school_id == school_id,
                        Grade.student_id == student_obj.id,
                    )
                )
            )
            kpis.append(KPIResponse(label="Grades Recorded", value=total_grades.scalar() or 0))
    elif role == "PARENT":
        # Parent KPIs - children count
        user_id = current_user["user_id"]
        parent = await db.execute(
            select(__import__("app.db.models.identity", fromlist=["Parent"]).Parent).where(
                __import__("app.db.models.identity", fromlist=["Parent"]).Parent.user_id == user_id,
                __import__("app.db.models.identity", fromlist=["Parent"]).Parent.school_id == school_id,
            )
        )
        parent_obj = parent.scalar_one_or_none()
        if parent_obj:
            total_children = await db.execute(
                select(func.count(__import__("app.db.models.identity", fromlist=["ParentLink"]).ParentLink.id)).where(
                    __import__("app.db.models.identity", fromlist=["ParentLink"]).ParentLink.parent_id == parent_obj.id,
                )
            )
            kpis.append(KPIResponse(label="Linked Children", value=total_children.scalar() or 0))

    return kpis


# ============================================================
# REPORTS - FEE REPORT
# ============================================================

@router.post("/fees", response_model=ReportExportResponse, tags=["Reports"])
async def generate_fee_report(
    payload: FeeReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    """Generate fee report CSV/PDF (FR-11.4). Role: BURSAR | SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in REPORT_ROLE_MAP["fee"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    from_date = _parse_report_date(payload.from_date)
    to_date = _parse_report_date(payload.to_date)
    if from_date > to_date:
        raise HTTPException(status_code=422, detail="from_date must be before to_date")

    stmt = select(Invoice).where(
        Invoice.school_id == school_id,
        func.date(Invoice.created_at) >= from_date,
        func.date(Invoice.created_at) <= to_date,
    )
    if payload.class_id:
        stmt = stmt.join(
            Enrollment, Enrollment.student_id == Invoice.student_id
        ).where(Enrollment.class_id == payload.class_id)
    invoices = (await db.execute(stmt.distinct())).scalars().all()

    rows = []
    for invoice in invoices:
        student = await db.get(Student, invoice.student_id) if invoice.student_id else None
        rows.append([
            invoice.id,
            student.name if student else "",
            invoice.academic_year,
            invoice.total_amount,
            invoice.paid_amount,
            invoice.balance,
            invoice.status,
            invoice.created_at.date().isoformat() if invoice.created_at else "",
        ])

    export = await create_report_export(
        db,
        school_id=school_id,
        created_by=current_user["user_id"],
        report_type="fee",
        file_format=payload.format,
        columns=["Invoice ID", "Student", "Academic Year", "Total", "Paid", "Balance", "Status", "Date"],
        rows=rows,
    )
    await db.commit()
    return ReportExportResponse(
        report_id=export.report_id,
        download_url=f"/api/v1/reports/download/{export.report_id}",
        format=export.format,
        expires_at=export.expires_at.isoformat(),
    )


# ============================================================
# REPORTS - ATTENDANCE REPORT
# ============================================================

@router.post("/attendance", response_model=ReportExportResponse, tags=["Reports"])
async def generate_attendance_report(
    payload: AttendanceReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    """Generate attendance report CSV/PDF. Role: SCHOOL_ADMIN | PRINCIPAL | TEACHER."""
    if current_user["role"] not in REPORT_ROLE_MAP["attendance"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    stmt = select(StudentAttendance).where(StudentAttendance.school_id == school_id)
    if payload.class_id:
        stmt = stmt.where(StudentAttendance.class_id == payload.class_id)
    if payload.stream_id:
        stmt = stmt.where(StudentAttendance.stream_id == payload.stream_id)
    records = (await db.execute(stmt.order_by(StudentAttendance.date))).scalars().all()

    rows = []
    for record in records:
        student = await db.get(Student, record.student_id)
        rows.append([
            student.name if student else record.student_id,
            record.academic_year,
            record.class_id,
            record.stream_id,
            record.date.isoformat() if record.date else "",
            record.status,
            record.reason or "",
        ])

    export = await create_report_export(
        db,
        school_id=school_id,
        created_by=current_user["user_id"],
        report_type="attendance",
        file_format=payload.format,
        columns=["Student", "Academic Year", "Class", "Stream", "Date", "Status", "Reason"],
        rows=rows,
    )
    await db.commit()
    return ReportExportResponse(
        report_id=export.report_id,
        download_url=f"/api/v1/reports/download/{export.report_id}",
        format=export.format,
        expires_at=export.expires_at.isoformat(),
    )


# ============================================================
# REPORTS - GRADE REPORT
# ============================================================

@router.post("/grades", response_model=ReportExportResponse, tags=["Reports"])
async def generate_grade_report(
    payload: GradeReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    """Generate grade report CSV/PDF. Role: SCHOOL_ADMIN | PRINCIPAL | TEACHER."""
    if current_user["role"] not in REPORT_ROLE_MAP["grade"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    stmt = (
        select(Grade, Assessment, Subject)
        .join(Assessment, Grade.assessment_id == Assessment.id)
        .join(Subject, Assessment.subject_id == Subject.id)
        .where(
            Grade.school_id == school_id,
            Grade.approval_status == "APPROVED",
        )
    )
    if payload.class_id:
        stmt = stmt.where(Assessment.class_id == payload.class_id)
    if payload.stream_id:
        stmt = stmt.where(Assessment.stream_id == payload.stream_id)
    if payload.subject_id:
        stmt = stmt.where(Assessment.subject_id == payload.subject_id)
    if payload.term:
        stmt = stmt.where(Assessment.term == payload.term)
    grade_rows = (await db.execute(stmt)).all()

    rows = []
    for grade, assessment, subject in grade_rows:
        student = await db.get(Student, grade.student_id)
        max_mark = grade.max_mark or assessment.max_mark
        score = round(grade.mark / max_mark * 20, 2) if max_mark and max_mark > 0 else None
        rows.append([
            student.name if student else grade.student_id,
            subject.name,
            assessment.academic_year,
            assessment.term,
            grade.mark,
            max_mark,
            score,
            grade.approval_status,
        ])

    export = await create_report_export(
        db,
        school_id=school_id,
        created_by=current_user["user_id"],
        report_type="grade",
        file_format=payload.format,
        columns=["Student", "Subject", "Academic Year", "Term", "Mark", "Max Mark", "Score /20", "Status"],
        rows=rows,
    )
    await db.commit()
    return ReportExportResponse(
        report_id=export.report_id,
        download_url=f"/api/v1/reports/download/{export.report_id}",
        format=export.format,
        expires_at=export.expires_at.isoformat(),
    )


# ============================================================
# REPORTS - PROMOTION REPORT
# ============================================================

@router.post("/promotion", response_model=ReportExportResponse, tags=["Reports"])
async def generate_promotion_report(
    payload: PromotionReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    """Generate promotion list CSV/PDF (FR-9.14). Role: PRINCIPAL | SCHOOL_ADMIN."""
    if current_user["role"] not in REPORT_ROLE_MAP["promotion"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    results = (await db.execute(
        select(PromotionResult).where(
            PromotionResult.school_id == school_id,
            PromotionResult.year_from == payload.year_from,
            PromotionResult.year_to == payload.year_to,
        )
    )).scalars().all()

    rows = []
    for result in results:
        student = await db.get(Student, result.student_id)
        rows.append([
            student.name if student else result.student_id,
            result.year_from,
            result.year_to,
            result.class_from,
            result.class_to or "",
            result.average,
            result.decision,
            result.reason or "",
        ])

    export = await create_report_export(
        db,
        school_id=school_id,
        created_by=current_user["user_id"],
        report_type="promotion",
        file_format=payload.format,
        columns=["Student", "Year From", "Year To", "Class From", "Class To", "Average", "Decision", "Reason"],
        rows=rows,
    )
    await db.commit()
    return ReportExportResponse(
        report_id=export.report_id,
        download_url=f"/api/v1/reports/download/{export.report_id}",
        format=export.format,
        expires_at=export.expires_at.isoformat(),
    )


@router.get("/download/{report_id}", tags=["Reports"])
async def download_report(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    export = await db.scalar(
        select(ReportExport).where(
            ReportExport.report_id == report_id,
            ReportExport.school_id == tenant["school_id"],
        )
    )
    if export is None or current_user["role"] not in REPORT_ROLE_MAP.get(export.report_type, ()):
        raise HTTPException(status_code=404, detail="Report not found")

    expires_at = export.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="Report download has expired")

    root = REPORT_ROOT.resolve()
    path = (root / export.storage_path).resolve()
    try:
        path.relative_to(root)
    except ValueError:
        raise HTTPException(status_code=404, detail="Report file not found")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Report file not found")

    export.downloaded_at = datetime.now(timezone.utc)
    export.downloaded_by = current_user["user_id"]
    await db.commit()
    return FileResponse(path, filename=export.file_name, media_type=export.content_type)


# ============================================================
# REPORTS - ATTENDANCE ANALYSIS (SRS v1.1 FR-6.10, FR-6.11)
# ============================================================

@router.get("/attendance/analysis", tags=["Reports"])
async def attendance_analysis(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    class_id: Optional[int] = Query(None),
    stream_id: Optional[int] = Query(None),
    academic_year: Optional[str] = Query(None),
):
    """Attendance analysis: Present/Absent/Late/Excused counts & percentages (FR-6.10).
    Role: SCHOOL_ADMIN | PRINCIPAL | TEACHER."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "TEACHER"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    stmt = select(StudentAttendance).where(StudentAttendance.school_id == school_id)
    if class_id:
        stmt = stmt.where(StudentAttendance.class_id == class_id)
    if stream_id:
        stmt = stmt.where(StudentAttendance.stream_id == stream_id)
    if academic_year:
        stmt = stmt.where(StudentAttendance.academic_year == academic_year)

    result = await db.execute(stmt)
    records = result.scalars().all()

    total = len(records)
    present = sum(1 for r in records if r.status == "PRESENT")
    absent = sum(1 for r in records if r.status == "ABSENT")
    late = sum(1 for r in records if r.status == "LATE")
    excused = sum(1 for r in records if r.status == "EXCUSED")

    return {
        "total_records": total,
        "present": present,
        "absent": absent,
        "late": late,
        "excused": excused,
        "attendance_rate": round(present / total * 100, 2) if total > 0 else 0.0,
        "absence_rate": round(absent / total * 100, 2) if total > 0 else 0.0,
    }


@router.get("/attendance/class-council", tags=["Reports"])
async def attendance_class_council(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    class_id: int = Query(...),
    stream_id: Optional[int] = Query(None),
    academic_year: Optional[str] = Query(None),
):
    """Class Council attendance report with summary and remarks (FR-6.11).
    Role: PRINCIPAL | SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    stmt = select(StudentAttendance).where(
        and_(
            StudentAttendance.school_id == school_id,
            StudentAttendance.class_id == class_id,
        )
    )
    if stream_id:
        stmt = stmt.where(StudentAttendance.stream_id == stream_id)
    if academic_year:
        stmt = stmt.where(StudentAttendance.academic_year == academic_year)

    result = await db.execute(stmt)
    records = result.scalars().all()

    # Group by student
    student_stats = {}
    for r in records:
        sid = r.student_id
        if sid not in student_stats:
            student_stats[sid] = {"present": 0, "absent": 0, "late": 0, "excused": 0, "total": 0}
        student_stats[sid]["total"] += 1
        if r.status == "PRESENT":
            student_stats[sid]["present"] += 1
        elif r.status == "ABSENT":
            student_stats[sid]["absent"] += 1
        elif r.status == "LATE":
            student_stats[sid]["late"] += 1
        elif r.status == "EXCUSED":
            student_stats[sid]["excused"] += 1

    council_list = []
    for sid, stats in student_stats.items():
        student = await db.get(Student, sid)
        rate = round(stats["present"] / stats["total"] * 100, 2) if stats["total"] > 0 else 0.0
        council_list.append({
            "student_id": sid,
            "student_name": student.name if student else f"Student #{sid}",
            "present": stats["present"],
            "absent": stats["absent"],
            "late": stats["late"],
            "excused": stats["excused"],
            "total": stats["total"],
            "attendance_rate": rate,
            "needs_attention": rate < 75.0,  # Flag students below 75% attendance
        })

    council_list.sort(key=lambda x: x["attendance_rate"])

    return {
        "class_id": class_id,
        "stream_id": stream_id,
        "academic_year": academic_year,
        "total_students": len(council_list),
        "students": council_list,
    }


@router.get("/attendance/individual", tags=["Reports"])
async def attendance_individual(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    student_id: int = Query(...),
    academic_year: Optional[str] = Query(None),
):
    """Individual student attendance report with trend (FR-6.11).
    Role: PARENT | STUDENT | TEACHER | SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "TEACHER", "STUDENT", "PARENT"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    # Verify access: parents can only see their children, students only themselves
    if current_user["role"] == "STUDENT":
        student = await db.execute(
            select(Student).where(and_(
                Student.user_id == user_id,
                Student.school_id == school_id,
            ))
        )
        student_obj = student.scalar_one_or_none()
        if not student_obj or student_obj.id != student_id:
            raise HTTPException(status_code=403, detail="Can only view your own attendance")
    elif current_user["role"] == "PARENT":
        parent = await db.execute(
            select(Student).where(and_(
                Student.user_id == user_id,
                Student.school_id == school_id,
            ))
        )
        parent_obj = parent.scalar_one_or_none()
        if not parent_obj:
            raise HTTPException(status_code=404, detail="Parent profile not found")
        from app.db.models.identity import ParentLink
        link = await db.execute(
            select(ParentLink).where(and_(
                ParentLink.school_id == school_id,
                ParentLink.parent_id == parent_obj.id,
                ParentLink.student_id == student_id,
            ))
        )
        if not link.scalar_one_or_none():
            raise HTTPException(status_code=403, detail="Not linked to this student")

    student = await db.get(Student, student_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")

    stmt = select(StudentAttendance).where(
        and_(
            StudentAttendance.school_id == school_id,
            StudentAttendance.student_id == student_id,
        )
    )
    if academic_year:
        stmt = stmt.where(StudentAttendance.academic_year == academic_year)
    stmt = stmt.order_by(StudentAttendance.date)

    result = await db.execute(stmt)
    records = result.scalars().all()

    total = len(records)
    present = sum(1 for r in records if r.status == "PRESENT")
    absent = sum(1 for r in records if r.status == "ABSENT")
    late = sum(1 for r in records if r.status == "LATE")
    excused = sum(1 for r in records if r.status == "EXCUSED")

    # Monthly trend
    monthly = {}
    for r in records:
        month = r.created_at.strftime("%Y-%m") if r.created_at else "unknown"
        if month not in monthly:
            monthly[month] = {"present": 0, "absent": 0, "late": 0, "excused": 0, "total": 0}
        monthly[month]["total"] += 1
        if r.status == "PRESENT":
            monthly[month]["present"] += 1
        elif r.status == "ABSENT":
            monthly[month]["absent"] += 1
        elif r.status == "LATE":
            monthly[month]["late"] += 1
        elif r.status == "EXCUSED":
            monthly[month]["excused"] += 1

    return {
        "student_id": student_id,
        "student_name": student.name,
        "academic_year": academic_year,
        "total": total,
        "present": present,
        "absent": absent,
        "late": late,
        "excused": excused,
        "attendance_rate": round(present / total * 100, 2) if total > 0 else 0.0,
        "monthly_trend": [
            {"month": m, **v} for m, v in sorted(monthly.items())
        ],
    }


@router.get("/attendance/comparative", tags=["Reports"])
async def attendance_comparative(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
):
    """Comparative attendance report: Stream vs Stream, Term vs Term (FR-6.11).
    Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    stmt = select(StudentAttendance).where(StudentAttendance.school_id == school_id)
    if academic_year:
        stmt = stmt.where(StudentAttendance.academic_year == academic_year)

    result = await db.execute(stmt)
    records = result.scalars().all()

    # Group by stream
    stream_stats = {}
    for r in records:
        key = r.stream_id
        if key not in stream_stats:
            stream_stats[key] = {"present": 0, "absent": 0, "late": 0, "excused": 0, "total": 0}
        stream_stats[key]["total"] += 1
        if r.status == "PRESENT":
            stream_stats[key]["present"] += 1
        elif r.status == "ABSENT":
            stream_stats[key]["absent"] += 1
        elif r.status == "LATE":
            stream_stats[key]["late"] += 1
        elif r.status == "EXCUSED":
            stream_stats[key]["excused"] += 1

    comparative = []
    for stream_id, stats in stream_stats.items():
        stream_obj = await db.get(Stream, stream_id)
        rate = round(stats["present"] / stats["total"] * 100, 2) if stats["total"] > 0 else 0.0
        comparative.append({
            "stream_id": stream_id,
            "stream_name": stream_obj.name if stream_obj else f"Stream #{stream_id}",
            "present": stats["present"],
            "absent": stats["absent"],
            "late": stats["late"],
            "excused": stats["excused"],
            "total": stats["total"],
            "attendance_rate": rate,
        })

    comparative.sort(key=lambda x: x["attendance_rate"], reverse=True)

    return {
        "academic_year": academic_year,
        "total_streams": len(comparative),
        "streams": comparative,
    }


@router.get("/attendance/teacher", tags=["Reports"])
async def attendance_teacher(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    teacher_id: Optional[int] = Query(None),
    academic_year: Optional[str] = Query(None),
):
    """Teacher attendance report: present days, absences, substitutes (FR-6.11).
    Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    stmt = select(TeacherAttendance).where(TeacherAttendance.school_id == school_id)
    if teacher_id:
        stmt = stmt.where(TeacherAttendance.teacher_id == teacher_id)
    if academic_year:
        # TeacherAttendance doesn't have academic_year, filter by date range or skip
        pass

    result = await db.execute(stmt)
    records = result.scalars().all()

    # Group by teacher
    teacher_stats = {}
    for r in records:
        tid = r.teacher_id
        if tid not in teacher_stats:
            teacher_stats[tid] = {"present": 0, "absent": 0, "late": 0, "on_leave": 0, "total": 0, "taught_periods": 0, "missed_periods": 0}
        teacher_stats[tid]["total"] += 1
        if r.status == "PRESENT":
            teacher_stats[tid]["present"] += 1
        elif r.status == "ABSENT":
            teacher_stats[tid]["absent"] += 1
        elif r.status == "LATE":
            teacher_stats[tid]["late"] += 1
        elif r.status == "ON_LEAVE":
            teacher_stats[tid]["on_leave"] += 1
        teacher_stats[tid]["taught_periods"] += r.taught_periods
        teacher_stats[tid]["missed_periods"] += r.missed_periods

    teacher_list = []
    for tid, stats in teacher_stats.items():
        teacher = await db.get(Teacher, tid)
        rate = round(stats["present"] / stats["total"] * 100, 2) if stats["total"] > 0 else 0.0
        teacher_list.append({
            "teacher_id": tid,
            "teacher_name": teacher.name if teacher else f"Teacher #{tid}",
            "present": stats["present"],
            "absent": stats["absent"],
            "late": stats["late"],
            "on_leave": stats["on_leave"],
            "total_days": stats["total"],
            "attendance_rate": rate,
            "taught_periods": stats["taught_periods"],
            "missed_periods": stats["missed_periods"],
        })

    teacher_list.sort(key=lambda x: x["attendance_rate"], reverse=True)

    return {
        "total_teachers": len(teacher_list),
        "teachers": teacher_list,
    }

