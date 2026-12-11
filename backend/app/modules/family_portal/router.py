"""Home payload for the student and parent portals.

One response carries the signed-in person's own class, subjects, timetable,
attendance, published report cards and fee account. A parent receives each
linked child. An unverified parent link is named, and its records stay hidden.
"""

from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.admission import StudentProfile
from app.db.models.academics import Assessment, RemarkRule, ReportCard
from app.db.models.attendance import StudentAttendance, Timetable
from app.db.models.enrollment import Enrollment
from app.db.models.fees import Invoice, Payment, Receipt
from app.db.models.identity import Parent, ParentLink, School, Student
from app.modules.academic_calendar.service import get_institution_type_code
from app.modules.access.academic_year import read_school_academic_year
from app.modules.family_portal.report_card_pdf import render_report_card_pdf
from app.modules.family_portal.scope import family_student_ids
from app.modules.performance.service import _period
from app.modules.subscriptions.guards import require_downloads_allowed
from app.modules.timetable.visibility import scope_for_student, visible_lessons_for_student

router = APIRouter()

PUBLISHED_CARDS = ("PUBLISHED", "DOWNLOADED")
OUTSTANDING_FEE = "You cannot access this right now due to your outstanding fee."


def _clock(value) -> str | None:
    if value is None:
        return None
    return value.strftime("%H:%M")


def _iso(value) -> str | None:
    if value is None:
        return None
    return value.isoformat()


async def _student_card(
    db: AsyncSession,
    school_id: int,
    student: Student,
    relationship: str,
    verified: bool,
) -> dict:
    profile = await db.scalar(select(StudentProfile).where(StudentProfile.student_id == student.id))
    registered_at = None
    if profile is not None:
        registered_at = profile.submitted_at or profile.created_at
    elif student.created_at is not None:
        registered_at = student.created_at
    base = {
        "id": student.id,
        "name": student.name,
        "registration_number": profile.registration_number if profile else None,
        "registered_at": _iso(registered_at),
        "registration_year": None,
        "gender": student.gender,
        "status": student.status,
        "dob": _iso(student.dob),
        "relationship": relationship,
        "verified": verified,
        "limited": not verified,
        "academic_year": None,
        "class_id": None,
        "stream_id": None,
        "class_name": None,
        "stream_name": None,
        "attendance": {"present": 0, "absent": 0, "late": 0, "excused": 0, "marked": 0, "rate": None},
        "fees": {"invoiced": 0, "paid": 0, "balance": 0},
        "subjects": [],
        "timetable": [],
        "examinations": [],
        "attendance_rows": [],
        "report_cards": [],
        "invoices": [],
        "payments": [],
    }
    if not verified:
        return base

    current_year = await read_school_academic_year(db, school_id)
    enrollments = (
        await db.scalars(
            select(Enrollment)
            .where(
                Enrollment.school_id == school_id,
                Enrollment.student_id == student.id,
                Enrollment.status == "ACTIVE",
            )
            .order_by(Enrollment.academic_year.asc(), Enrollment.id.asc())
        )
    ).all()
    registered = await db.scalar(
        select(Enrollment)
        .where(
            Enrollment.school_id == school_id,
            Enrollment.student_id == student.id,
        )
        .order_by(Enrollment.academic_year.asc(), Enrollment.id.asc())
    )
    if registered is not None:
        base["registration_year"] = registered.academic_year
    enrollment = next((item for item in enrollments if current_year and item.academic_year == current_year), None)
    if enrollment is None and enrollments:
        enrollment = enrollments[-1]
    if current_year:
        base["academic_year"] = current_year
    elif enrollment is not None:
        base["academic_year"] = enrollment.academic_year
    if enrollment is not None:
        class_obj = await db.get(Class, enrollment.class_id)
        stream_obj = await db.get(Stream, enrollment.stream_id)
        base["class_id"] = enrollment.class_id
        base["stream_id"] = enrollment.stream_id
        base["class_name"] = class_obj.name if class_obj and class_obj.school_id == school_id else None
        base["stream_name"] = stream_obj.name if stream_obj and stream_obj.school_id == school_id else None

        scope = await scope_for_student(db, school_id, student.id)
        subject_ids = set(scope.subject_ids)
        lessons = await visible_lessons_for_student(db, school_id, student.id)
        subject_rows = []
        if subject_ids:
            subject_rows = (
                await db.scalars(
                    select(Subject)
                    .where(Subject.school_id == school_id, Subject.id.in_(subject_ids))
                    .order_by(Subject.name)
                )
            ).all()
        names = {row.id: row.name for row in subject_rows}
        base["subjects"] = [{"id": row.id, "name": row.name, "code": row.code} for row in subject_rows]
        base["timetable"] = [
            {
                "id": lesson.id,
                "day": lesson.day,
                "period": lesson.period,
                "start": _clock(lesson.start),
                "end": _clock(lesson.end),
                "subject": names.get(lesson.subject_id) or "",
            }
            for lesson in lessons
        ]

        exams = (
            await db.execute(
                select(Assessment, Subject.name)
                .join(Subject, Subject.id == Assessment.subject_id)
                .where(
                    Assessment.school_id == school_id,
                    Assessment.class_id == enrollment.class_id,
                    Assessment.stream_id == enrollment.stream_id,
                    Assessment.academic_year == enrollment.academic_year,
                    Assessment.subject_id.in_(subject_ids or [-1]),
                )
                .order_by(Assessment.date)
            )
        ).all()
        base["examinations"] = [
            {
                "id": exam.id,
                "subject": subject_name,
                "type": exam.type,
                "sequence": exam.sequence,
                "term": exam.term,
                "date": _iso(exam.date),
                "max_mark": exam.max_mark,
                "published": exam.published_at is not None,
            }
            for exam, subject_name in exams
        ]
    elif (await scope_for_student(db, school_id, student.id)).mode == "university":
        lessons = await visible_lessons_for_student(db, school_id, student.id)
        subject_ids = {lesson.subject_id for lesson in lessons}
        subject_rows = []
        if subject_ids:
            subject_rows = (
                await db.scalars(
                    select(Subject).where(Subject.school_id == school_id, Subject.id.in_(subject_ids)).order_by(Subject.name)
                )
            ).all()
        names = {row.id: row.name for row in subject_rows}
        base["subjects"] = [{"id": row.id, "name": row.name, "code": row.code} for row in subject_rows]
        base["timetable"] = [
            {
                "id": lesson.id,
                "day": lesson.day,
                "period": lesson.period,
                "start": _clock(lesson.start),
                "end": _clock(lesson.end),
                "subject": names.get(lesson.subject_id) or "",
            }
            for lesson in lessons
        ]

    counts = dict(
        (
            await db.execute(
                select(StudentAttendance.status, func.count())
                .where(
                    StudentAttendance.school_id == school_id,
                    StudentAttendance.student_id == student.id,
                )
                .group_by(StudentAttendance.status)
            )
        ).all()
    )
    present = int(counts.get("PRESENT", 0))
    absent = int(counts.get("ABSENT", 0))
    late = int(counts.get("LATE", 0))
    excused = int(counts.get("EXCUSED", 0))
    marked = present + absent + late + excused
    base["attendance"] = {
        "present": present,
        "absent": absent,
        "late": late,
        "excused": excused,
        "marked": marked,
        "rate": round((present + late) / marked * 100, 1) if marked else None,
    }

    recent = (
        await db.execute(
            select(StudentAttendance, Subject.name)
            .join(Subject, Subject.id == StudentAttendance.subject_id)
            .where(
                StudentAttendance.school_id == school_id,
                StudentAttendance.student_id == student.id,
            )
            .order_by(StudentAttendance.date.desc())
            .limit(40)
        )
    ).all()
    base["attendance_rows"] = [
        {
            "id": row.id,
            "date": _iso(row.date),
            "status": row.status,
            "subject": subject_name,
            "reason": row.reason,
        }
        for row, subject_name in recent
    ]

    cards = (
        await db.execute(
            select(ReportCard)
            .where(
                ReportCard.school_id == school_id,
                ReportCard.student_id == student.id,
                ReportCard.status.in_(PUBLISHED_CARDS),
            )
            .order_by(ReportCard.academic_year.desc(), ReportCard.term.desc())
        )
    ).scalars().all()
    base["report_cards"] = [
        {
            "id": card.id,
            "academic_year": card.academic_year,
            "term": card.term,
            "period_type": card.period_type,
            "status": card.status,
        }
        for card in cards
    ]

    invoices = (
        await db.execute(
            select(Invoice)
            .where(Invoice.school_id == school_id, Invoice.student_id == student.id)
            .order_by(Invoice.academic_year.desc(), Invoice.id.desc())
        )
    ).scalars().all()
    base["invoices"] = [
        {
            "id": invoice.id,
            "academic_year": invoice.academic_year,
            "total_amount": invoice.total_amount,
            "paid_amount": invoice.paid_amount,
            "balance": invoice.balance,
            "status": invoice.status,
        }
        for invoice in invoices
    ]
    base["fees"] = {
        "invoiced": sum(invoice.total_amount for invoice in invoices),
        "paid": sum(invoice.paid_amount for invoice in invoices),
        "balance": sum(invoice.balance for invoice in invoices),
    }

    payments = (
        await db.execute(
            select(Payment)
            .where(Payment.school_id == school_id, Payment.student_id == student.id)
            .order_by(Payment.created_at.desc())
        )
    ).scalars().all()
    receipt_ids = {}
    if payments:
        receipt_rows = (
            await db.scalars(select(Receipt).where(Receipt.payment_id.in_([payment.id for payment in payments])))
        ).all()
        receipt_ids = {row.payment_id: row.id for row in receipt_rows}
    base["payments"] = [
        {
            "id": payment.id,
            "amount": payment.amount,
            "method": payment.method,
            "purpose": payment.purpose,
            "status": payment.status,
            "receipt_number": payment.receipt_number,
            "receipt_id": receipt_ids.get(payment.id),
            "created_at": _iso(payment.created_at),
        }
        for payment in payments
    ]
    return base


async def _outstanding_fee(db: AsyncSession, school_id: int, student_id: int) -> bool:
    balance = await db.scalar(
        select(func.coalesce(func.sum(Invoice.balance), 0)).where(
            Invoice.school_id == school_id,
            Invoice.student_id == student_id,
        )
    )
    return int(balance or 0) > 0


@router.get("/report-cards/{report_card_id}/file", tags=["Family Portal"])
async def report_card_file(
    report_card_id: int,
    disposition: str = Query("inline"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    """Open or download a published report card. Blocked while the student owes fees."""
    if current_user["role"] not in ("STUDENT", "PARENT"):
        raise HTTPException(status_code=403, detail="This portal is for students and parents")
    if disposition not in ("inline", "attachment"):
        raise HTTPException(status_code=422, detail="disposition must be inline or attachment")

    school_id = tenant["school_id"]
    card = await db.get(ReportCard, report_card_id)
    if card is None or card.school_id != school_id or card.status not in PUBLISHED_CARDS:
        raise HTTPException(status_code=404, detail="Report card not found")
    allowed = await family_student_ids(db, school_id, current_user)
    if allowed is None or card.student_id not in allowed:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if await _outstanding_fee(db, school_id, card.student_id):
        raise HTTPException(status_code=403, detail=OUTSTANDING_FEE)

    student = await db.get(Student, card.student_id)
    if student is None or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Report card not found")
    school = await db.get(School, school_id)
    enrollment = await db.scalar(
        select(Enrollment).where(
            Enrollment.school_id == school_id,
            Enrollment.student_id == card.student_id,
            Enrollment.academic_year == card.academic_year,
            Enrollment.status == "ACTIVE",
        )
    )
    class_obj = await db.get(Class, enrollment.class_id) if enrollment else None
    stream_obj = await db.get(Stream, enrollment.stream_id) if enrollment else None
    type_code = await get_institution_type_code(db, school_id)
    rules = list((await db.scalars(
        select(RemarkRule).where(RemarkRule.school_id == school_id, RemarkRule.active.is_(True))
    )).all())
    period = await _period(db, school_id, student, type_code, card.academic_year, card.term, rules)
    subjects = [
        {
            "name": course["name"],
            "components": course["components"],
            "average_20": course["average_20"],
            "grade": course["grade"],
        }
        for course in period["courses"]
    ]
    pdf = render_report_card_pdf({
        "school_name": school.name if school else None,
        "student_name": student.name if student else None,
        "class_name": class_obj.name if class_obj else None,
        "stream_name": stream_obj.name if stream_obj else None,
        "academic_year": card.academic_year,
        "term": card.term,
        "period_type": card.period_type,
        "subjects": subjects,
        "average": card.average if card.average is not None else period["average_20"],
        "rank": card.rank,
        "total_students": card.total_students,
        "mention": card.mention,
        "overall_remark": card.overall_remark,
    })
    period_name = "semester" if card.period_type == "SEMESTER" else "term"
    filename = f"report-card-{card.academic_year}-{period_name}-{card.term}.pdf"
    if card.status == "PUBLISHED":
        card.status = "DOWNLOADED"
        await db.commit()
    return StreamingResponse(
        BytesIO(pdf),
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disposition}; filename="{filename}"'},
    )


@router.get("/home", tags=["Family Portal"])
async def family_home(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Records for the signed-in student, or for a parent's linked children."""
    role = current_user["role"]
    if role not in ("STUDENT", "PARENT"):
        raise HTTPException(status_code=403, detail="This portal is for students and parents")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]
    students: list[dict] = []

    if role == "STUDENT":
        student = await db.scalar(
            select(Student).where(Student.school_id == school_id, Student.user_id == user_id)
        )
        if student is None:
            raise HTTPException(status_code=404, detail="Student profile not found")
        students.append(await _student_card(db, school_id, student, "SELF", True))
    else:
        parent = await db.scalar(
            select(Parent).where(Parent.school_id == school_id, Parent.user_id == user_id)
        )
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent profile not found")
        links = (
            await db.execute(
                select(ParentLink).where(
                    ParentLink.school_id == school_id,
                    ParentLink.parent_id == parent.id,
                )
            )
        ).scalars().all()
        for link in links:
            student = await db.get(Student, link.student_id)
            if student is None or student.school_id != school_id:
                continue
            students.append(
                await _student_card(db, school_id, student, link.relationship_type, bool(link.verified))
            )

    return {"role": role, "name": current_user["name"], "students": students}
