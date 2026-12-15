"""CSV exports generated from the signed-in school's records."""

import csv
import io
from collections import defaultdict
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.academics import Assessment, Grade
from app.db.models.admission import StudentProfile
from app.db.models.attendance import StudentAttendance
from app.db.models.enrollment import Enrollment
from app.db.models.fees import Invoice
from app.db.models.identity import InstitutionMembership, Student, Teacher, User
from app.db.models.inventory import InventoryItem, InventoryPurchase, OperationalExpense
from app.db.models.teachers import FormMaster, TeacherAssignment
from app.modules.branding.watermark import school_logo
from app.modules.exports.downloads import (
    RESOURCE_PROPRIETOR_REPORT,
    attachment,
    gate_download,
    record_download,
    refuse_download,
    render_table,
)
from app.modules.exports.proprietor_reports import FINANCE_REPORTS, REPORTS, build_report, report_filename
from app.modules.subscriptions.guards import require_downloads_allowed

router = APIRouter()

_PENDING = {"SUBMITTED", "PENDING", "AWAITING", "AWAITING_APPROVAL", "REVIEW"}
_REJECTED = {"REJECTED", "DECLINED"}
_DIRECTORY_ROLES = {"PROPRIETOR", "SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "INSTITUTION_ADMIN"}
_FINANCE_ROLES = _DIRECTORY_ROLES | {"BURSAR"}
_TEACHING_ROLES = _DIRECTORY_ROLES | {"TEACHER"}
_EXCLUDED_STAFF = {"STUDENT", "PARENT", "PROPRIETOR"}
_ADMIN_ROLES = {"SCHOOL_ADMIN", "PRINCIPAL", "BURSAR", "INSTITUTION_ADMIN", "VICE_PRINCIPAL"}


def _year(value: Optional[str]) -> Optional[str]:
    text = (value or "").strip()
    if not text or text.lower() == "all":
        return None
    return text


def _csv(filename: str, columns: list[str], rows: list[list]) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(columns)
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])
    return Response(
        content="\ufeff" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _require(current_user: dict, roles: set[str]) -> None:
    if current_user.get("role") not in roles:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


def _gender(value: Optional[str]) -> str:
    gender = (value or "").strip().upper()
    if gender in {"M", "MALE"}:
        return "male"
    if gender in {"F", "FEMALE"}:
        return "female"
    return "other"


def _enrolled(status: Optional[str], application: Optional[str]) -> bool:
    app = (application or "").upper()
    return status == "ACTIVE" and app not in _PENDING and app not in _REJECTED


async def _teacher_for_user(db: AsyncSession, school_id: int, user_id: int) -> Optional[Teacher]:
    return await db.scalar(
        select(Teacher).where(Teacher.school_id == school_id, Teacher.user_id == user_id)
    )


@router.get("/staff", tags=["Exports"])
async def export_staff(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
    academic_year: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
):
    _require(current_user, _DIRECTORY_ROLES)
    school_id = tenant["school_id"]
    year = _year(academic_year)
    memberships = (
        await db.execute(
            select(InstitutionMembership, User)
            .join(User, User.id == InstitutionMembership.user_id)
            .where(InstitutionMembership.school_id == school_id)
        )
    ).all()
    teachers = {
        teacher.user_id: teacher
        for teacher in (
            await db.scalars(select(Teacher).where(Teacher.school_id == school_id))
        ).all()
    }
    classes = {item.id: item.name for item in (await db.scalars(select(Class).where(Class.school_id == school_id))).all()}
    subjects = {item.id: item.name for item in (await db.scalars(select(Subject).where(Subject.school_id == school_id))).all()}
    streams = {item.id: item.name for item in (await db.scalars(select(Stream).where(Stream.school_id == school_id))).all()}
    assignment_stmt = select(TeacherAssignment).where(TeacherAssignment.school_id == school_id)
    master_stmt = select(FormMaster).where(FormMaster.school_id == school_id)
    if year:
        assignment_stmt = assignment_stmt.where(TeacherAssignment.academic_year == year)
        master_stmt = master_stmt.where(FormMaster.academic_year == year)
    assignments = (await db.scalars(assignment_stmt)).all()
    masters = (await db.scalars(master_stmt)).all()

    people: dict[int, dict] = {}
    for membership, user in memberships:
        if user.role in _EXCLUDED_STAFF:
            continue
        people[user.id] = {
            "name": user.name,
            "staff_id": f"USR-{user.id}",
            "category": "Administrative" if user.role in _ADMIN_ROLES else "Support",
            "role": user.role,
            "status": membership.status,
            "specialty": "",
            "phone": user.phone or "",
            "email": user.email or "",
            "classes": "",
            "subjects": "",
            "teacher_id": None,
        }
    for teacher in teachers.values():
        user = await db.get(User, teacher.user_id)
        row = people.get(teacher.user_id) or {
            "name": user.name if user else f"Teacher {teacher.id}",
            "role": "TEACHER",
            "phone": "",
            "email": "",
        }
        row.update({
            "name": (user.name if user else None) or row.get("name") or f"Teacher {teacher.id}",
            "staff_id": f"TCH-{teacher.id}",
            "category": "Teaching",
            "role": row.get("role") or "TEACHER",
            "status": teacher.status,
            "specialty": teacher.specialty or "",
            "phone": teacher.phone or (user.phone if user else "") or row.get("phone") or "",
            "email": teacher.email or (user.email if user else "") or row.get("email") or "",
            "teacher_id": teacher.id,
            "classes": "",
            "subjects": "",
        })
        people[teacher.user_id] = row

    by_teacher: dict[int, dict] = {row["teacher_id"]: row for row in people.values() if row.get("teacher_id")}
    class_names: dict[int, set[str]] = defaultdict(set)
    subject_names: dict[int, set[str]] = defaultdict(set)
    for item in assignments:
        class_names[item.teacher_id].add(classes.get(item.class_id) or f"Class {item.class_id}")
        subject_names[item.teacher_id].add(subjects.get(item.subject_id) or f"Subject {item.subject_id}")
    for teacher_id, row in by_teacher.items():
        row["classes"] = ", ".join(sorted(class_names.get(teacher_id) or []))
        row["subjects"] = ", ".join(sorted(subject_names.get(teacher_id) or []))
    for master in masters:
        row = by_teacher.get(master.teacher_id)
        if row is not None and not row.get("form_master"):
            row["form_master"] = f"{classes.get(master.class_id) or 'Class'} {streams.get(master.stream_id) or ''}".strip()

    requested_category = (category or "all").strip().lower()
    requested_status = (status or "all").strip().lower()
    needle = (search or "").strip().lower()
    rows = []
    for row in sorted(people.values(), key=lambda item: item["name"].lower()):
        if requested_category != "all" and row["category"].lower() != requested_category:
            continue
        if requested_status != "all" and (row["status"] or "").lower() != requested_status:
            continue
        if needle and needle not in " ".join([row["name"], row["email"], row["phone"], row["role"]]).lower():
            continue
        rows.append([
            row["name"],
            row["staff_id"],
            row["category"],
            row["role"],
            row["status"],
            row["specialty"],
            row["phone"],
            row["email"],
            row["classes"],
            row["subjects"],
        ])
    filename = f"staff-{year}.csv" if year else "staff.csv"
    return _csv(filename, ["Name", "Staff ID", "Category", "Role", "Status", "Specialty", "Phone", "Email", "Classes", "Subjects"], rows)


@router.get("/classes", tags=["Exports"])
async def export_classes(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
    academic_year: Optional[str] = Query(None),
):
    _require(current_user, _DIRECTORY_ROLES)
    school_id = tenant["school_id"]
    year = _year(academic_year)
    stmt = (
        select(Student, StudentProfile, Class, Enrollment)
        .outerjoin(StudentProfile, StudentProfile.student_id == Student.id)
        .outerjoin(Enrollment, and_(Enrollment.student_id == Student.id, Enrollment.status == "ACTIVE"))
        .outerjoin(Class, Class.id == Enrollment.class_id)
        .where(Student.school_id == school_id)
    )
    if year:
        stmt = stmt.where(Enrollment.academic_year == year)
    buckets: dict[str, dict[str, int]] = {}
    for student, profile, class_obj, _enrollment in (await db.execute(stmt)).all():
        application = profile.application_status if profile else None
        if not _enrolled(student.status, application):
            continue
        name = class_obj.name if class_obj else "Unassigned"
        bucket = buckets.setdefault(name, {"male": 0, "female": 0, "other": 0, "total": 0})
        bucket[_gender(student.gender)] += 1
        bucket["total"] += 1
    rows = [
        [name, counts["male"], counts["female"], counts["other"], counts["total"]]
        for name, counts in sorted(buckets.items())
    ]
    filename = f"classes-{year}.csv" if year else "classes.csv"
    return _csv(filename, ["Class", "Male", "Female", "Other", "Total"], rows)


@router.get("/admissions", tags=["Exports"])
async def export_admissions(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
    academic_year: Optional[str] = Query(None),
):
    _require(current_user, _DIRECTORY_ROLES)
    school_id = tenant["school_id"]
    year = _year(academic_year)
    stmt = (
        select(Student, StudentProfile, Class, Enrollment)
        .outerjoin(StudentProfile, StudentProfile.student_id == Student.id)
        .outerjoin(Enrollment, and_(Enrollment.student_id == Student.id, Enrollment.status == "ACTIVE"))
        .outerjoin(Class, Class.id == Enrollment.class_id)
        .where(Student.school_id == school_id)
        .order_by(Student.name)
    )
    if year:
        stmt = stmt.where(Enrollment.academic_year == year)
    rows = []
    for student, profile, class_obj, enrollment in (await db.execute(stmt)).all():
        application = profile.application_status if profile else ""
        rows.append([
            student.name,
            profile.registration_number if profile else "",
            class_obj.name if class_obj else "Unassigned",
            enrollment.academic_year if enrollment else "",
            student.status,
            application or "",
            student.created_at.date().isoformat() if student.created_at else "",
        ])
    filename = f"admissions-{year}.csv" if year else "admissions.csv"
    return _csv(filename, ["Name", "Registration number", "Class", "Academic year", "Status", "Application", "Created"], rows)


@router.get("/finance", tags=["Exports"])
async def export_finance(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
    academic_year: Optional[str] = Query(None),
):
    _require(current_user, _FINANCE_ROLES)
    school_id = tenant["school_id"]
    year = _year(academic_year)
    stmt = (
        select(Invoice, Student, Class)
        .outerjoin(Student, Student.id == Invoice.student_id)
        .outerjoin(Enrollment, and_(Enrollment.student_id == Invoice.student_id, Enrollment.status == "ACTIVE", Enrollment.academic_year == Invoice.academic_year))
        .outerjoin(Class, Class.id == Enrollment.class_id)
        .where(Invoice.school_id == school_id, Invoice.owner_type == "STUDENT")
        .order_by(Invoice.academic_year, Student.name)
    )
    if year:
        stmt = stmt.where(Invoice.academic_year == year)
    rows = []
    for invoice, student, class_obj in (await db.execute(stmt)).all():
        rows.append([
            student.name if student else "",
            class_obj.name if class_obj else "",
            invoice.academic_year,
            invoice.total_amount,
            invoice.paid_amount,
            invoice.balance,
            invoice.status,
        ])
    filename = f"finance-{year}.csv" if year else "finance.csv"
    return _csv(filename, ["Student", "Class", "Academic year", "Expected", "Collected", "Outstanding", "Status"], rows)


@router.get("/overview", tags=["Exports"])
async def export_overview(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
    academic_year: Optional[str] = Query(None),
):
    _require(current_user, _DIRECTORY_ROLES)
    school_id = tenant["school_id"]
    year = _year(academic_year)
    student_stmt = (
        select(Student, StudentProfile)
        .outerjoin(StudentProfile, StudentProfile.student_id == Student.id)
        .outerjoin(Enrollment, and_(Enrollment.student_id == Student.id, Enrollment.status == "ACTIVE"))
        .where(Student.school_id == school_id)
    )
    if year:
        student_stmt = student_stmt.where(Enrollment.academic_year == year)
    enrolled = 0
    male = 0
    female = 0
    for student, profile in (await db.execute(student_stmt)).all():
        if not _enrolled(student.status, profile.application_status if profile else None):
            continue
        enrolled += 1
        if _gender(student.gender) == "male":
            male += 1
        elif _gender(student.gender) == "female":
            female += 1
    staff_count = await db.scalar(
        select(Teacher.id).where(Teacher.school_id == school_id)
    )
    teachers = (await db.scalars(select(Teacher.id).where(Teacher.school_id == school_id))).all()
    invoice_stmt = select(Invoice).where(Invoice.school_id == school_id, Invoice.owner_type == "STUDENT")
    if year:
        invoice_stmt = invoice_stmt.where(Invoice.academic_year == year)
    invoices = (await db.scalars(invoice_stmt)).all()
    expected = sum(item.total_amount or 0 for item in invoices)
    collected = sum(item.paid_amount or 0 for item in invoices)
    outstanding = sum(item.balance or 0 for item in invoices)
    label = year or "All years"
    rows = [
        ["Academic year", label],
        ["Enrolled students", enrolled],
        ["Male students", male],
        ["Female students", female],
        ["Teaching staff", len(teachers)],
        ["Expected fees", expected],
        ["Fees collected", collected],
        ["Outstanding fees", outstanding],
    ]
    del staff_count
    filename = f"overview-{year}.csv" if year else "overview.csv"
    return _csv(filename, ["Metric", "Value"], rows)


@router.get("/inventory", tags=["Exports"])
async def export_inventory(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
    academic_year: Optional[str] = Query(None),
):
    _require(current_user, _FINANCE_ROLES)
    school_id = tenant["school_id"]
    year = _year(academic_year)
    purchase_stmt = (
        select(InventoryPurchase, InventoryItem)
        .join(InventoryItem, InventoryItem.id == InventoryPurchase.item_id)
        .where(InventoryPurchase.school_id == school_id, InventoryPurchase.status == "APPROVED")
    )
    expense_stmt = select(OperationalExpense).where(
        OperationalExpense.school_id == school_id,
        OperationalExpense.status == "APPROVED",
    )
    if year:
        purchase_stmt = purchase_stmt.where(InventoryPurchase.academic_year == year)
        expense_stmt = expense_stmt.where(OperationalExpense.academic_year == year)
    rows = []
    for purchase, item in (await db.execute(purchase_stmt)).all():
        rows.append(["Purchase", item.category, item.name, purchase.quantity, purchase.unit_cost, purchase.total_cost, purchase.academic_year, purchase.status])
    for expense in (await db.scalars(expense_stmt)).all():
        rows.append(["Operational expense", expense.category, expense.description or "", "", "", expense.amount, expense.academic_year, expense.status])
    filename = f"expenditure-{year}.csv" if year else "expenditure.csv"
    return _csv(filename, ["Type", "Category", "Description", "Quantity", "Unit cost", "Amount", "Academic year", "Status"], rows)


@router.get("/attendance", tags=["Exports"])
async def export_attendance(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
    academic_year: Optional[str] = Query(None),
):
    _require(current_user, _TEACHING_ROLES)
    school_id = tenant["school_id"]
    year = _year(academic_year)
    stmt = (
        select(StudentAttendance, Student, Class)
        .join(Student, Student.id == StudentAttendance.student_id)
        .join(Class, Class.id == StudentAttendance.class_id)
        .where(StudentAttendance.school_id == school_id)
        .order_by(StudentAttendance.date.desc(), Student.name)
    )
    if year:
        stmt = stmt.where(StudentAttendance.academic_year == year)
    if current_user.get("role") == "TEACHER":
        teacher = await _teacher_for_user(db, school_id, int(current_user["user_id"]))
        if teacher is None:
            raise HTTPException(status_code=403, detail="Teacher profile required")
        stmt = stmt.where(StudentAttendance.teacher_id == teacher.id)
    rows = [
        [
            student.name,
            class_obj.name,
            mark.academic_year,
            mark.date.date().isoformat() if mark.date else "",
            mark.status,
            mark.reason or "",
        ]
        for mark, student, class_obj in (await db.execute(stmt)).all()
    ]
    filename = f"attendance-{year}.csv" if year else "attendance.csv"
    return _csv(filename, ["Student", "Class", "Academic year", "Date", "Status", "Reason"], rows)


@router.get("/academics", tags=["Exports"])
async def export_academics(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
    academic_year: Optional[str] = Query(None),
    term: Optional[int] = Query(None),
):
    _require(current_user, _TEACHING_ROLES)
    return _csv(
        f"academics-{_year(academic_year) or 'all'}.csv",
        ["Class", "Average", "Pass rate", "Students"],
        await _class_performance(db, tenant["school_id"], _year(academic_year), term, current_user),
    )


async def _class_performance(db, school_id, year, term, current_user) -> list[list]:
    stmt = (
        select(Grade, Assessment, Class, Student)
        .join(Assessment, Assessment.id == Grade.assessment_id)
        .join(Class, Class.id == Assessment.class_id)
        .join(Student, Student.id == Grade.student_id)
        .where(Grade.school_id == school_id, Grade.approval_status == "APPROVED")
    )
    if year:
        stmt = stmt.where(Assessment.academic_year == year)
    if term:
        stmt = stmt.where(Assessment.term == term)
    if current_user.get("role") == "TEACHER":
        teacher = await _teacher_for_user(db, school_id, int(current_user["user_id"]))
        if teacher is None:
            raise HTTPException(status_code=403, detail="Teacher profile required")
        stmt = stmt.where(Grade.teacher_id == teacher.id)
    by_class: dict[str, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    for grade, _assessment, class_obj, student in (await db.execute(stmt)).all():
        if not grade.max_mark:
            continue
        by_class[class_obj.name][student.id].append((grade.mark / grade.max_mark) * 100)
    rows = []
    for class_name, students in sorted(by_class.items()):
        averages = [sum(marks) / len(marks) for marks in students.values() if marks]
        if not averages:
            continue
        passed = sum(1 for value in averages if value >= 50)
        rows.append([
            class_name,
            round(sum(averages) / len(averages), 1),
            round((passed / len(averages)) * 100, 1),
            len(averages),
        ])
    return rows


@router.get("/marks", tags=["Exports"])
async def export_marks(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
    academic_year: str = Query(...),
    term: int = Query(...),
    class_id: int = Query(...),
    stream_id: int = Query(...),
    subject_id: int = Query(...),
    search: Optional[str] = Query(None),
):
    _require(current_user, _TEACHING_ROLES | {"BURSAR"})
    school_id = tenant["school_id"]
    if current_user.get("role") == "TEACHER":
        teacher = await _teacher_for_user(db, school_id, int(current_user["user_id"]))
        if teacher is None:
            raise HTTPException(status_code=403, detail="Teacher profile required")
        assigned = await db.scalar(
            select(TeacherAssignment.id).where(
                TeacherAssignment.school_id == school_id,
                TeacherAssignment.teacher_id == teacher.id,
                TeacherAssignment.academic_year == academic_year,
                TeacherAssignment.class_id == class_id,
                TeacherAssignment.stream_id == stream_id,
                TeacherAssignment.subject_id == subject_id,
            )
        )
        if assigned is None:
            raise HTTPException(status_code=403, detail="Marks can only be exported for a class you teach")
    students = (
        await db.execute(
            select(Student)
            .join(Enrollment, Enrollment.student_id == Student.id)
            .where(
                Student.school_id == school_id,
                Enrollment.school_id == school_id,
                Enrollment.status == "ACTIVE",
                Enrollment.academic_year == academic_year,
                Enrollment.class_id == class_id,
                Enrollment.stream_id == stream_id,
            )
            .order_by(Student.name)
        )
    ).scalars().all()
    needle = (search or "").strip().lower()
    assessments = (
        await db.scalars(
            select(Assessment).where(
                Assessment.school_id == school_id,
                Assessment.academic_year == academic_year,
                Assessment.term == term,
                Assessment.class_id == class_id,
                Assessment.stream_id == stream_id,
                Assessment.subject_id == subject_id,
            )
        )
    ).all()
    grades = []
    if assessments:
        grades = (
            await db.scalars(select(Grade).where(Grade.assessment_id.in_([item.id for item in assessments])))
        ).all()
    grade_map = {(item.student_id, item.assessment_id): item.mark for item in grades}

    def component(student_id: int, kind: str, sequence: Optional[int]):
        match = next((item for item in assessments if item.type == kind and item.sequence == sequence), None)
        if match is None:
            return ""
        mark = grade_map.get((student_id, match.id))
        return "" if mark is None else mark

    rows = []
    for student in students:
        if needle and needle not in student.name.lower() and needle not in str(student.id):
            continue
        rows.append([
            student.id,
            student.name,
            component(student.id, "CA", 1),
            component(student.id, "CA", 2),
            component(student.id, "CA", 3),
            component(student.id, "EXAM", None),
        ])
    return _csv(
        "mark-sheet.csv",
        ["Student ID", "Student name", "CA1", "CA2", "CA3", "EXAM"],
        rows,
    )


@router.get("/reports/{report_id}", tags=["Exports"])
async def export_report(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    term: Optional[int] = Query(None),
    file_format: str = Query("csv", alias="format", pattern="^(csv|pdf)$"),
):
    """Stream the selected proprietor report. The file is not stored."""
    if report_id not in REPORTS:
        raise HTTPException(status_code=404, detail="Report not found")
    _require(current_user, _FINANCE_ROLES if report_id in FINANCE_REPORTS else _DIRECTORY_ROLES)
    school_id = tenant["school_id"]
    year = _year(academic_year)
    filename = report_filename(report_id, year, file_format)
    access, block_code = await gate_download(db, school_id)
    if block_code:
        await record_download(
            db,
            school_id=school_id,
            user_id=int(current_user["user_id"]),
            resource=RESOURCE_PROPRIETOR_REPORT,
            resource_key=report_id,
            file_format=file_format,
            file_name=filename,
            academic_year=year,
            term=term,
            outcome="BLOCKED",
            access=access,
            block_code=block_code,
        )
        await refuse_download(db, access)
    title, columns, rows = await build_report(db, school_id, report_id, year, term)
    logo = await school_logo(db, school_id) if file_format == "pdf" else None
    body, media_type = render_table(title, columns, rows, file_format, logo)
    await record_download(
        db,
        school_id=school_id,
        user_id=int(current_user["user_id"]),
        resource=RESOURCE_PROPRIETOR_REPORT,
        resource_key=report_id,
        file_format=file_format,
        file_name=filename,
        academic_year=year,
        term=term,
        outcome="DELIVERED",
        access=access,
    )
    return attachment(filename, body, media_type)
