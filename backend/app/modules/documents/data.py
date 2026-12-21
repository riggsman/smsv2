"""Read the facts a document needs. Read-only: loaders never write."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.academic_structure import Class, Stream
from app.db.models.academics import RemarkRule, ReportCard
from app.db.models.admission import StudentProfile
from app.db.models.attendance import StudentAttendance
from app.modules.academic_calendar.school_days import count_school_days
from app.db.models.enrollment import Enrollment
from app.db.models.fees import Invoice, Payment, Receipt
from app.db.models.identity import School, Student, User
from app.modules.academic_calendar.service import get_institution_type_code
from app.modules.branding.storage import logo_for_school
from app.modules.documents.common import Branding, lang_of
from app.modules.performance.service import _period, mode_for

PRINCIPAL_ROLES = ("PRINCIPAL", "SCHOOL_ADMIN", "INSTITUTION_ADMIN")


async def load_branding(db: AsyncSession, school_id: int, language: Optional[str] = None) -> Branding:
    school = await db.get(School, school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="School not found")
    principal = None
    for role in PRINCIPAL_ROLES:
        principal = await db.scalar(
            select(User)
            .where(User.school_id == school_id, User.role == role, User.status == "ACTIVE")
            .order_by(User.id)
            .limit(1)
        )
        if principal is not None:
            break
    lang = lang_of(language or school.language or school.section)
    return Branding(
        name=school.name,
        code=school.code,
        motto=school.motto,
        address=school.address,
        city=school.city,
        phone=school.phone,
        email=school.email,
        logo=await logo_for_school(db, school),
        language=lang,
        institution_type=await get_institution_type_code(db, school_id),
        principal_name=principal.name if principal else None,
        principal_title=("Principal" if lang == "EN" else "Le Principal")
        if principal is None or principal.role == "PRINCIPAL"
        else ("School Administrator" if lang == "EN" else "L'Administrateur"),
    )


async def load_student(db: AsyncSession, school_id: int, student_id: int) -> Student:
    student = await db.get(Student, student_id)
    if student is None or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")
    return student


async def _enrollment(
    db: AsyncSession, school_id: int, student_id: int, academic_year: Optional[str] = None
) -> Optional[Enrollment]:
    stmt = select(Enrollment).where(Enrollment.school_id == school_id, Enrollment.student_id == student_id)
    if academic_year:
        stmt = stmt.where(Enrollment.academic_year == academic_year)
    # Prefer an active placement, then the most recent year.
    stmt = stmt.order_by((Enrollment.status == "ACTIVE").desc(), Enrollment.academic_year.desc(), Enrollment.id.desc())
    return await db.scalar(stmt.limit(1))


async def student_facts(
    db: AsyncSession, school_id: int, student: Student, academic_year: Optional[str] = None
) -> dict:
    """Identity and placement used on every student document."""
    profile = await db.scalar(
        select(StudentProfile).where(StudentProfile.school_id == school_id, StudentProfile.student_id == student.id)
    )
    enrollment = await _enrollment(db, school_id, student.id, academic_year)
    klass = await db.get(Class, enrollment.class_id) if enrollment else None
    stream = await db.get(Stream, enrollment.stream_id) if enrollment else None
    return {
        "id": student.id,
        "name": student.name,
        "dob": student.dob.date() if isinstance(student.dob, datetime) else student.dob,
        "gender": student.gender,
        "status": student.status,
        "registration_number": profile.registration_number if profile else None,
        "birth_place": profile.birth_place if profile else None,
        "address": profile.address if profile else None,
        "guardian_name": profile.guardian_name if profile else None,
        "guardian_phone": profile.guardian_phone if profile else None,
        "previous_school": profile.previous_school if profile else None,
        "application_status": profile.application_status if profile else None,
        "admitted_on": (profile.submitted_at or profile.created_at).date() if profile else None,
        "academic_year": enrollment.academic_year if enrollment else academic_year,
        "class_id": klass.id if klass else None,
        "class_name": klass.name if klass else None,
        "level": klass.level if klass else None,
        "cycle": (enrollment.cycle if enrollment else None) or (klass.cycle if klass else None),
        "stream_name": stream.name if stream else None,
        "series": enrollment.series if enrollment else None,
        "track": enrollment.track if enrollment else None,
    }


def document_level(branding: Branding, facts: dict) -> str:
    """PRIMARY, SECONDARY or UNIVERSITY: picks the wording and layout."""
    if mode_for(branding.institution_type) == "UNIVERSITY":
        return "UNIVERSITY"
    level = (facts.get("level") or "").upper()
    if "UNIV" in level or "HIGHER" in level:
        return "UNIVERSITY"
    if "PRIM" in level or "NURSERY" in level or "MATERN" in level:
        return "PRIMARY"
    return "SECONDARY"


async def active_rules(db: AsyncSession, school_id: int) -> list[RemarkRule]:
    return list(
        (
            await db.scalars(select(RemarkRule).where(RemarkRule.school_id == school_id, RemarkRule.active.is_(True)))
        ).all()
    )


async def attendance_counts(
    db: AsyncSession,
    school_id: int,
    student_id: int,
    academic_year: str,
    start: Optional[date],
    end: Optional[date],
) -> dict:
    """Attendance in school days.

    A student is marked per lesson, so one day can hold several marks. A day counts as
    present when the student attended any lesson (late when they came late), excused
    when every absence that day was excused, otherwise absent.
    """
    stmt = select(StudentAttendance.date, StudentAttendance.status).where(
        StudentAttendance.school_id == school_id,
        StudentAttendance.student_id == student_id,
        StudentAttendance.academic_year == academic_year,
    )
    if start:
        stmt = stmt.where(StudentAttendance.date >= datetime.combine(start, time.min, tzinfo=timezone.utc))
    if end:
        stmt = stmt.where(StudentAttendance.date <= datetime.combine(end, time.max, tzinfo=timezone.utc))
    by_day: dict[date, set[str]] = {}
    for moment, status in (await db.execute(stmt)).all():
        day = moment.date() if isinstance(moment, datetime) else moment
        by_day.setdefault(day, set()).add((status or "").upper())

    present = late = absent = excused = 0
    for statuses in by_day.values():
        if "LATE" in statuses:
            present += 1
            late += 1
        elif "PRESENT" in statuses:
            present += 1
        elif statuses == {"EXCUSED"}:
            excused += 1
        else:
            absent += 1
    return {
        "school_days": count_school_days(start, end) if start and end else None,
        "present": present,
        "absent": absent,
        "late": late,
        "excused": excused,
        "total": len(by_day),
    }


async def class_average(
    db: AsyncSession, school_id: int, student_id: int, academic_year: str, term: int
) -> Optional[float]:
    """Mean term average of the student's class and stream (the group used for the rank)."""
    placement = await _enrollment(db, school_id, student_id, academic_year)
    if placement is None:
        return None
    value = await db.scalar(
        select(func.avg(ReportCard.average))
        .join(
            Enrollment,
            (Enrollment.student_id == ReportCard.student_id)
            & (Enrollment.school_id == ReportCard.school_id)
            & (Enrollment.academic_year == ReportCard.academic_year)
            & (Enrollment.status == "ACTIVE"),
        )
        .where(
            ReportCard.school_id == school_id,
            ReportCard.academic_year == academic_year,
            ReportCard.term == term,
            ReportCard.average.is_not(None),
            Enrollment.class_id == placement.class_id,
            Enrollment.stream_id == placement.stream_id,
        )
    )
    return round(float(value), 2) if value is not None else None


async def report_card_data(
    db: AsyncSession,
    school_id: int,
    student: Student,
    academic_year: str,
    term: int,
    branding: Branding,
    card: Optional[ReportCard] = None,
) -> dict:
    if card is None:
        card = await db.scalar(
            select(ReportCard).where(
                ReportCard.school_id == school_id,
                ReportCard.student_id == student.id,
                ReportCard.academic_year == academic_year,
                ReportCard.term == term,
            )
        )
    facts = await student_facts(db, school_id, student, academic_year)
    rules = await active_rules(db, school_id)
    period = await _period(db, school_id, student, branding.institution_type, academic_year, term, rules)

    level = facts.get("level")
    scale = [r for r in rules if r.system == "/20" and (level is None or r.level == level)]
    remark_lang = "en" if branding.language == "EN" else "fr"

    def remark(value: Optional[float]) -> Optional[str]:
        if value is None:
            return None
        for rule in scale:
            if rule.min_mark <= value <= rule.max_mark:
                return getattr(rule, f"mention_{remark_lang}", None) or getattr(rule, f"remark_{remark_lang}", None)
        return None

    def general_remark(value: Optional[float]) -> Optional[str]:
        if value is None:
            return None
        for rule in scale:
            if rule.min_mark <= value <= rule.max_mark:
                return getattr(rule, f"remark_{remark_lang}", None) or getattr(rule, f"mention_{remark_lang}", None)
        return None

    # The term's two sequence numbers (term 2 holds sequences 3 and 4), in order.
    sequence_numbers = sorted({
        c["sequence"] for course in period["courses"] for c in course["components"]
        if c["type"] == "SEQUENCE" and c.get("sequence")
    })[:2]

    def term_parts(components: list[dict]) -> dict:
        """Sequence 1 and 2 of the term (/15 each), the exam (/70) and their total (/100).

        Sequences are matched by number, so a missing first sequence leaves its column
        empty instead of shifting the second one into it."""
        exams = [c for c in components if c["type"] == "EXAM"]
        # Continuous assessment from returned assignments (decision 5) has its own column.
        assessed = [c for c in components if c["type"] == "CA" and not c.get("sequence")]
        continuous = [c for c in components if c["type"] != "EXAM" and c not in assessed]
        numbered = [c for c in continuous if c["type"] == "SEQUENCE" and c.get("sequence")]
        if numbered and len(numbered) == len(continuous):
            first = [c for c in continuous if sequence_numbers and c["sequence"] == sequence_numbers[0]]
            second = [c for c in continuous if c not in first]
        else:
            first, second = continuous[:1], continuous[1:]

        def part(items: list[dict]) -> Optional[dict]:
            if not items:
                return None
            return {"points": round(sum(c["points"] for c in items), 2), "out_of": round(sum(c["out_of"] for c in items), 2)}

        parts = {"seq1": part(first), "seq2": part(second), "ca": part(assessed), "exam": part(exams)}
        present = [p for p in parts.values() if p]
        # The total is the sum of the three columns as printed, so the row always adds up.
        parts["total"] = (
            {"points": round(sum(p["points"] for p in present), 2), "out_of": round(sum(p["out_of"] for p in present), 2)}
            if present else None
        )
        return parts

    subjects = []
    for course in period["courses"]:
        average = course["average_20"]
        coefficient = course.get("coefficient", 1.0)
        subjects.append(
            {
                **term_parts(course["components"]),
                "name": course["name"],
                "code": course["code"],
                "coefficient": coefficient,
                "credits": course["credits"],
                "components": course["components"],
                "average": average,
                "weighted": round(average * coefficient, 2) if average is not None else None,
                "grade": course["grade"],
                "grade_point": course["grade_point"],
                "remark": remark(average),
            }
        )

    start = card.period_start_date if card else None
    end = card.period_end_date if card else None
    average = card.average if card and card.average is not None else period["average_20"]
    return {
        "student": facts,
        "academic_year": academic_year,
        "term": term,
        "period_type": card.period_type if card else period["period_type"],
        "period_start": start,
        "period_end": end,
        "subjects": subjects,
        # Sequence numbers of this term (term 2 holds sequences 3 and 4) for the column titles.
        "sequence_numbers": sequence_numbers,
        "coefficient_total": round(sum(s["coefficient"] for s in subjects if s["average"] is not None), 2),
        "weighted_total": round(sum(s["weighted"] for s in subjects if s["weighted"] is not None), 2),
        "average": average,
        "class_average": await class_average(db, school_id, student.id, academic_year, term),
        # Column sums weighted by coefficient (marks × coef), so the TOTAL row agrees
        # with the stored average: average /20 = total × coef / (5 × coefficient total).
        "sums": {
            part: round(sum(s[part]["points"] * s["coefficient"] for s in subjects if s.get(part)), 2)
            if any(s.get(part) for s in subjects) else None
            for part in ("seq1", "seq2", "ca", "exam", "total")
        },
        "average_remark": (card.mention if card and card.mention else None) or remark(average),
        "rank": card.rank if card else None,
        "total_students": card.total_students if card else None,
        # Written by the class council when present; otherwise the grading scale's remark.
        "overall_remark": (card.overall_remark if card else None) or general_remark(average),
        "status": card.status if card else None,
        "report_card_id": card.id if card else None,
        "gpa": period["gpa"],
        "credits_registered": period["credits_registered"],
        "credits_earned": period["credits_earned"],
        "attendance": await attendance_counts(db, school_id, student.id, academic_year, start, end),
        "grading_keys": [
            {
                "range": f"{r.min_mark:g} – {r.max_mark:g}",
                "grade": r.grade,
                "remark": getattr(r, f"mention_{remark_lang}", None) or getattr(r, f"remark_{remark_lang}", None),
            }
            for r in sorted(scale, key=lambda r: -r.max_mark)
        ],
    }


async def transcript_data(db: AsyncSession, school_id: int, student: Student, branding: Branding) -> dict:
    """Every year and period on record, with per-subject averages, credits and coefficients."""
    from app.modules.transcripts.service import build_transcript

    built = await build_transcript(db, school_id, student.id)
    facts = await student_facts(db, school_id, student)
    university = document_level(branding, facts) == "UNIVERSITY"
    rules = await active_rules(db, school_id) if university else []

    from app.db.models.academic_structure import Subject

    subject_rows = (await db.scalars(select(Subject).where(Subject.school_id == school_id))).all()
    catalogue = {s.id: s for s in subject_rows}
    for year in built["years"]:
        for period in year["periods"]:
            for subject in period["subjects"]:
                row = catalogue.get(subject["subject_id"])
                subject["subject_code"] = row.code if row else None
                subject["credits"] = row.credits if row else 0
                subject["coefficient"] = float(row.coefficient or 1) if row else 1.0

    years = []
    for year in sorted(built["years"], key=lambda y: y["academic_year"]):
        periods = []
        for period in year["periods"]:
            entry = {
                "term": period["term"],
                "period_type": period["period_type"],
                "average": period["average"],
                "subjects": period["subjects"],
                "gpa": None,
            }
            if university:
                computed = await _period(
                    db, school_id, student, branding.institution_type, year["academic_year"], period["term"], rules
                )
                points = {c["subject_id"]: c for c in computed["courses"]}
                for subject in entry["subjects"]:
                    course = points.get(subject["subject_id"]) or {}
                    subject["grade"] = course.get("grade")
                    subject["grade_point"] = course.get("grade_point")
                entry["gpa"] = computed["gpa"]
                entry["credits_registered"] = computed["credits_registered"]
                entry["credits_earned"] = computed["credits_earned"]
            periods.append(entry)
        years.append({"academic_year": year["academic_year"], "average": year["average"], "periods": periods})
    return {"student": facts, "years": years, "university": university}


async def invoice_data(db: AsyncSession, school_id: int, invoice_id: int) -> tuple[Invoice, dict]:
    invoice = await db.get(Invoice, invoice_id)
    if invoice is None or invoice.school_id != school_id:
        raise HTTPException(status_code=404, detail="Invoice not found")
    student = await db.get(Student, invoice.student_id) if invoice.student_id else None
    payments = (
        await db.scalars(
            select(Payment)
            .where(Payment.school_id == school_id, Payment.invoice_id == invoice.id)
            .order_by(Payment.created_at)
        )
    ).all()
    facts = await student_facts(db, school_id, student, invoice.academic_year) if student else None
    from app.db.models.fees import FeeAdjustment
    from app.modules.fees.adjustments import CHARGES, gross_of

    adjustments = (
        await db.scalars(
            select(FeeAdjustment)
            .where(FeeAdjustment.invoice_id == invoice.id, FeeAdjustment.status == "APPROVED")
            .order_by(FeeAdjustment.created_at)
        )
    ).all()
    return invoice, {
        "gross": gross_of(invoice),
        "adjustments": [
            {
                "kind": a.kind,
                "fee_type": a.fee_type,
                "label": a.reason,
                "percent": float(a.value) if a.mode == "PERCENT" else None,
                # Reductions are shown negative, charges (fines) positive.
                "amount": int(a.amount) if a.kind in CHARGES else -int(a.amount),
            }
            for a in adjustments
        ],
        "number": f"INV-{invoice.academic_year[:4]}-{invoice.id:06d}",
        "student": facts,
        "academic_year": invoice.academic_year,
        "issued_on": invoice.created_at.date() if invoice.created_at else date.today(),
        "period_start": invoice.period_start,
        "period_end": invoice.period_end,
        "total": invoice.total_amount,
        "paid": invoice.paid_amount or 0,
        "balance": invoice.balance if invoice.balance is not None else invoice.total_amount - (invoice.paid_amount or 0),
        "status": invoice.status,
        "payments": [
            {
                "date": p.received_at or (p.confirmed_at or p.created_at).date(),
                "method": p.method,
                "purpose": p.purpose,
                "reference": p.receipt_number or p.provider_reference,
                "amount": p.amount,
                "status": p.status,
            }
            for p in payments
        ],
    }


async def receipt_data(db: AsyncSession, school_id: int, receipt_id: int) -> tuple[Receipt, dict]:
    receipt = await db.get(Receipt, receipt_id)
    if receipt is None or receipt.school_id != school_id:
        raise HTTPException(status_code=404, detail="Receipt not found")
    payment = await db.get(Payment, receipt.payment_id)
    if payment is None or payment.school_id != school_id:
        raise HTTPException(status_code=404, detail="Receipt not found")
    invoice = await db.get(Invoice, payment.invoice_id)
    student = await db.get(Student, payment.student_id) if payment.student_id else None
    facts = await student_facts(db, school_id, student, invoice.academic_year if invoice else None) if student else None
    return receipt, {
        "number": receipt.receipt_number or payment.receipt_number or f"REC-{payment.id:06d}",
        "status": receipt.status or payment.status,
        "student": facts,
        "academic_year": invoice.academic_year if invoice else None,
        "paid_on": payment.received_at or (payment.confirmed_at or payment.created_at).date(),
        "amount": receipt.amount if receipt.amount is not None else payment.amount,
        "method": receipt.method or payment.method,
        "purpose": payment.purpose,
        "reference": payment.provider_reference or payment.momo_transaction_id,
        "notes": payment.notes,
        "invoice_total": invoice.total_amount if invoice else None,
        "invoice_paid": invoice.paid_amount if invoice else None,
        "invoice_balance": invoice.balance if invoice else None,
        "invoice_id": invoice.id if invoice else None,
    }
