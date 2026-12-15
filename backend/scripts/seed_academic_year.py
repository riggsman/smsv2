"""Complete 2026-2027 demonstration year for Test School.

One first-cycle student stays in Form 1 and receives a mark in every ordinary-level
subject the school teaches from Form 1 to Form 4. One second-cycle student is
enrolled in Upper Sixth series S1 and receives marks only for the courses that
series offers: Chemistry, Physics, and Pure Mathematics with Mechanics.
The statistics alternative is not offered, so it has no result.

Fees, invoices, receipts, attendance, report cards, term locks and audit rows
all point at the same enrollment, class, stream and year.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.core.database import AsyncSessionLocal, engine
from app.db.models.academic_calendar import AcademicCalendar
from app.db.models.academic_structure import Class, Classroom, Stream, StreamAssignment, Subject
from app.db.models.academics import Assessment, Grade, GradeHistory, ReportCard, TermLock
from app.db.models.admission import StudentProfile
from app.modules.numbering.service import generate_registration_number
from app.db.models.attendance import StudentAttendance, Timetable
from app.db.models.enrollment import Enrollment
from app.db.models.fees import FeeStructure, Invoice, Payment, Receipt
from app.db.models.identity import School, Student, Teacher, User
from app.db.models.promotion import AuditLog
from app.db.models.teachers import FormMaster, TeacherAssignment

SCHOOL_ID = 5
YEAR = "2026-2027"
FIRST_STUDENT_ID = 626
SECOND_STUDENT_ID = 1016
TEACHER_ID = 726
PRINCIPAL_USER_ID = 3490
BURSAR_USER_ID = 3492
FORM_ONE = "Form 1"
UPPER_SIXTH = "Upper Sixth"
STREAM_NAME = "A"
SERIES = "S1"
# S1 core papers plus one mathematics alternative. 0770 is the other alternative.
OFFERED_A_LEVEL = ("0715", "0780", "0765")

ASSESSMENTS = (
    (1, 1, "SEQUENCE", date(2026, 10, 8)),
    (1, 2, "SEQUENCE", date(2026, 11, 12)),
    (1, None, "EXAM", date(2026, 12, 3)),
    (2, 3, "SEQUENCE", date(2027, 1, 14)),
    (2, 4, "SEQUENCE", date(2027, 2, 4)),
    (2, None, "EXAM", date(2027, 2, 12)),
    (3, 5, "SEQUENCE", date(2027, 3, 18)),
    (3, 6, "SEQUENCE", date(2027, 4, 22)),
    (3, None, "EXAM", date(2027, 5, 20)),
)
ATTENDANCE_DATES = {1: date(2026, 10, 5), 2: date(2027, 1, 11), 3: date(2027, 3, 15)}


def mark_for(subject_id: int, term: int, sequence: int | None, student_id: int) -> float:
    seed = subject_id + term * 17 + (sequence or 9) * 3 + student_id
    return float(8 + (seed % 11))


def mention_for(average: float) -> str:
    if average >= 16:
        return "Excellent"
    if average >= 14:
        return "Very good"
    if average >= 12:
        return "Good"
    if average >= 10:
        return "Average"
    return "Below average"


def at(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, 8, 0, tzinfo=timezone.utc)


async def main() -> None:
    created: list[str] = []
    async with AsyncSessionLocal() as session:
        school = await session.get(School, SCHOOL_ID)
        if school is None or school.name != "Test School":
            raise SystemExit("Refusing to seed: school 5 is not Test School.")
        teacher = await session.get(Teacher, TEACHER_ID)
        if teacher is None or teacher.school_id != SCHOOL_ID:
            raise SystemExit("Teacher 726 is not in Test School.")
        bursar = await session.get(User, BURSAR_USER_ID)
        principal = await session.get(User, PRINCIPAL_USER_ID)
        if bursar is None or principal is None:
            raise SystemExit("Principal or bursar user is missing.")

        form_one = await session.scalar(
            select(Class).where(Class.school_id == SCHOOL_ID, Class.name == FORM_ONE, Class.level == "SECONDARY")
        )
        if form_one is None:
            raise SystemExit("Form 1 is missing.")
        stream = await session.scalar(select(Stream).where(Stream.school_id == SCHOOL_ID, Stream.name == STREAM_NAME))
        if stream is None:
            raise SystemExit("Stream A is missing.")

        upper = await session.scalar(
            select(Class).where(Class.school_id == SCHOOL_ID, Class.name == UPPER_SIXTH, Class.level == "SECONDARY")
        )
        if upper is None:
            upper = Class(school_id=SCHOOL_ID, section="EN", level="SECONDARY", name=UPPER_SIXTH, cycle="2nd Cycle")
            session.add(upper)
            await session.flush()
            created.append("class Upper Sixth")

        o_level = list(
            (
                await session.scalars(
                    select(Subject).where(Subject.school_id == SCHOOL_ID, Subject.code.like("GCE-O-%")).order_by(Subject.code)
                )
            ).all()
        )
        if len(o_level) < 8:
            raise SystemExit("Ordinary-level subject list is incomplete.")
        a_level = []
        for board in OFFERED_A_LEVEL:
            subject = await session.scalar(
                select(Subject).where(Subject.school_id == SCHOOL_ID, Subject.code == f"GCE-A-{board}")
            )
            if subject is None:
                raise SystemExit(f"Missing A-level subject GCE-A-{board}.")
            a_level.append(subject)

        first = await session.get(Student, FIRST_STUDENT_ID)
        second = await session.get(Student, SECOND_STUDENT_ID)
        if first is None or second is None or first.school_id != SCHOOL_ID or second.school_id != SCHOOL_ID:
            raise SystemExit("Demonstration students 626 and 1016 must already belong to Test School.")

        first_enrollment = await session.scalar(
            select(Enrollment).where(
                Enrollment.school_id == SCHOOL_ID,
                Enrollment.student_id == first.id,
                Enrollment.academic_year == YEAR,
            )
        )
        second_enrollment = await session.scalar(
            select(Enrollment).where(
                Enrollment.school_id == SCHOOL_ID,
                Enrollment.student_id == second.id,
                Enrollment.academic_year == YEAR,
            )
        )
        if first_enrollment is None or second_enrollment is None:
            raise SystemExit("Both demonstration students need a 2026-2027 enrollment.")
        if first_enrollment.class_id != form_one.id:
            raise SystemExit("Student 626 is not enrolled in Form 1.")
        first_enrollment.stream_id = stream.id
        first_enrollment.cycle = form_one.cycle or "1st Cycle"
        first_enrollment.track = "GENERAL"
        first_enrollment.series = None
        first_enrollment.status = "ACTIVE"

        if second_enrollment.class_id != upper.id:
            removed_grades = (
                await session.scalars(
                    select(Grade)
                    .join(Assessment, Assessment.id == Grade.assessment_id)
                    .where(Grade.student_id == second.id, Assessment.class_id == form_one.id)
                )
            ).all()
            for grade in removed_grades:
                await session.delete(grade)
            await session.execute(
                delete(StudentAttendance).where(
                    StudentAttendance.student_id == second.id,
                    StudentAttendance.class_id == form_one.id,
                )
            )
            second_enrollment.class_id = upper.id
            created.append("moved student 1016 from Form 1 to Upper Sixth")
        second_enrollment.stream_id = stream.id
        second_enrollment.cycle = "2nd Cycle"
        second_enrollment.track = "SCIENCES"
        second_enrollment.series = SERIES
        second_enrollment.status = "ACTIVE"

        rooms = {}
        for class_row, room_name in ((form_one, "Form 1 A"), (upper, "Upper Sixth A")):
            room = await session.scalar(
                select(Classroom).where(Classroom.school_id == SCHOOL_ID, Classroom.name == room_name)
            )
            if room is None:
                room = Classroom(school_id=SCHOOL_ID, name=room_name, capacity=stream.capacity or 45, block="Main")
                session.add(room)
                await session.flush()
                created.append(f"classroom {room_name}")
            rooms[class_row.id] = room
            link = await session.scalar(
                select(StreamAssignment).where(
                    StreamAssignment.school_id == SCHOOL_ID,
                    StreamAssignment.academic_year == YEAR,
                    StreamAssignment.class_id == class_row.id,
                    StreamAssignment.stream_id == stream.id,
                )
            )
            if link is None:
                session.add(
                    StreamAssignment(
                        school_id=SCHOOL_ID,
                        academic_year=YEAR,
                        class_id=class_row.id,
                        stream_id=stream.id,
                        classroom_id=room.id,
                    )
                )
                created.append(f"stream assignment {class_row.name}")
            master = await session.scalar(
                select(FormMaster).where(
                    FormMaster.school_id == SCHOOL_ID,
                    FormMaster.academic_year == YEAR,
                    FormMaster.class_id == class_row.id,
                    FormMaster.stream_id == stream.id,
                )
            )
            if master is None:
                session.add(
                    FormMaster(
                        school_id=SCHOOL_ID,
                        academic_year=YEAR,
                        class_id=class_row.id,
                        stream_id=stream.id,
                        teacher_id=teacher.id,
                    )
                )
                created.append(f"form master {class_row.name}")

        async def assign(class_row, subjects):
            for subject in subjects:
                exists = await session.scalar(
                    select(TeacherAssignment).where(
                        TeacherAssignment.school_id == SCHOOL_ID,
                        TeacherAssignment.academic_year == YEAR,
                        TeacherAssignment.teacher_id == teacher.id,
                        TeacherAssignment.subject_id == subject.id,
                        TeacherAssignment.class_id == class_row.id,
                        TeacherAssignment.stream_id == stream.id,
                    )
                )
                if exists is None:
                    session.add(
                        TeacherAssignment(
                            school_id=SCHOOL_ID,
                            academic_year=YEAR,
                            teacher_id=teacher.id,
                            subject_id=subject.id,
                            class_id=class_row.id,
                            stream_id=stream.id,
                        )
                    )
                    created.append(f"assignment {class_row.name} {subject.name}")

        await assign(form_one, o_level)
        await assign(upper, a_level)

        fee_plan = {
            form_one.id: (("TUITION", 50_000), ("REGISTRATION", 10_000), ("PTA", 5_000), ("UNIFORM", 8_000)),
            upper.id: (("TUITION", 80_000), ("REGISTRATION", 15_000), ("PTA", 5_000), ("UNIFORM", 10_000)),
        }
        for class_id, items in fee_plan.items():
            for fee_type, amount in items:
                row = await session.scalar(
                    select(FeeStructure).where(
                        FeeStructure.school_id == SCHOOL_ID,
                        FeeStructure.academic_year == YEAR,
                        FeeStructure.class_id == class_id,
                        FeeStructure.fee_type == fee_type,
                    )
                )
                if row is None:
                    session.add(
                        FeeStructure(
                            school_id=SCHOOL_ID,
                            academic_year=YEAR,
                            class_id=class_id,
                            fee_type=fee_type,
                            amount=amount,
                            description=f"{fee_type.title()} {YEAR}",
                        )
                    )
                    created.append(f"fee class {class_id} {fee_type}")
                elif row.amount != amount:
                    row.amount = amount

        async def invoice_for(student, class_id, receipt_no, pay_amount):
            total = sum(amount for _, amount in fee_plan[class_id])
            invoice = await session.scalar(
                select(Invoice).where(
                    Invoice.school_id == SCHOOL_ID,
                    Invoice.student_id == student.id,
                    Invoice.academic_year == YEAR,
                )
            )
            if invoice is None:
                invoice = Invoice(
                    school_id=SCHOOL_ID,
                    student_id=student.id,
                    academic_year=YEAR,
                    total_amount=total,
                    paid_amount=0,
                    balance=total,
                    status="UNPAID",
                )
                session.add(invoice)
                await session.flush()
                created.append(f"invoice student {student.id}")
            payment = await session.scalar(select(Payment).where(Payment.receipt_number == receipt_no))
            if payment is None:
                payment = Payment(
                    school_id=SCHOOL_ID,
                    invoice_id=invoice.id,
                    student_id=student.id,
                    amount=pay_amount,
                    method="CASH",
                    purpose="TUITION",
                    status="CONFIRMED",
                    receipt_number=receipt_no,
                    created_by=bursar.id,
                    received_at=date(2026, 9, 15),
                    confirmed_at=at(date(2026, 9, 15)),
                    notes=f"Seed receipt for {YEAR}",
                )
                session.add(payment)
                await session.flush()
                session.add(
                    Receipt(
                        school_id=SCHOOL_ID,
                        payment_id=payment.id,
                        receipt_number=receipt_no,
                        student_id=student.id,
                        amount=pay_amount,
                        method="CASH",
                        status="CONFIRMED",
                        confirmed_at=payment.confirmed_at,
                    )
                )
                created.append(f"receipt {receipt_no}")
            confirmed = (
                await session.scalars(
                    select(Payment).where(
                        Payment.invoice_id == invoice.id,
                        Payment.status == "CONFIRMED",
                    )
                )
            ).all()
            paid = sum(item.amount for item in confirmed)
            invoice.total_amount = total
            invoice.paid_amount = paid
            invoice.balance = total - paid
            if paid <= 0:
                invoice.status = "UNPAID"
            elif paid < total:
                invoice.status = "PARTIAL"
            elif paid == total:
                invoice.status = "PAID"
            else:
                invoice.status = "OVERPAID"

        await invoice_for(first, form_one.id, "REC-2026-00001", 30_000)
        upper_total = sum(amount for _, amount in fee_plan[upper.id])
        await invoice_for(second, upper.id, "REC-2026-00002", upper_total)

        async def results_for(student, class_row, subjects):
            exam_totals = {1: [], 2: [], 3: []}
            for subject in subjects:
                for term, sequence, kind, day in ASSESSMENTS:
                    assessment = await session.scalar(
                        select(Assessment).where(
                            Assessment.school_id == SCHOOL_ID,
                            Assessment.academic_year == YEAR,
                            Assessment.class_id == class_row.id,
                            Assessment.stream_id == stream.id,
                            Assessment.subject_id == subject.id,
                            Assessment.term == term,
                            Assessment.type == kind,
                            Assessment.sequence.is_(None) if sequence is None else Assessment.sequence == sequence,
                        )
                    )
                    if assessment is None:
                        assessment = Assessment(
                            school_id=SCHOOL_ID,
                            academic_year=YEAR,
                            class_id=class_row.id,
                            stream_id=stream.id,
                            subject_id=subject.id,
                            term=term,
                            sequence=sequence,
                            type=kind,
                            date=at(day),
                            max_mark=20,
                            published_at=at(day + timedelta(days=7)),
                        )
                        session.add(assessment)
                        await session.flush()
                        created.append(f"assessment {class_row.name} {subject.code} term {term} {kind}")
                    elif assessment.published_at is None:
                        assessment.published_at = at(day + timedelta(days=7))
                    score = mark_for(subject.id, term, sequence, student.id)
                    grade = await session.scalar(
                        select(Grade).where(Grade.student_id == student.id, Grade.assessment_id == assessment.id)
                    )
                    if grade is None:
                        grade = Grade(
                            school_id=SCHOOL_ID,
                            student_id=student.id,
                            assessment_id=assessment.id,
                            subject_id=subject.id,
                            mark=score,
                            max_mark=20,
                            teacher_id=teacher.id,
                            approval_status="APPROVED",
                            approved_by=principal.id,
                            approved_at=at(day + timedelta(days=5)),
                        )
                        session.add(grade)
                        await session.flush()
                        session.add(
                            GradeHistory(
                                grade_id=grade.id,
                                old_mark=None,
                                new_mark=score,
                                changed_by=teacher.user_id,
                                reason="Entered for the 2026-2027 demonstration year",
                            )
                        )
                        created.append(f"grade {student.id} {subject.code} term {term} {kind}")
                    if kind == "EXAM":
                        exam_totals[term].append(grade.mark)
            return exam_totals

        first_exams = await results_for(first, form_one, o_level)
        second_exams = await results_for(second, upper, a_level)

        calendar = await session.scalar(
            select(AcademicCalendar).where(
                AcademicCalendar.school_id == SCHOOL_ID,
                AcademicCalendar.academic_year == YEAR,
            )
        )
        periods = {
            1: (calendar.term_1_start_date if calendar else None, calendar.term_1_end_date if calendar else None),
            2: (calendar.term_2_start_date if calendar else None, calendar.term_2_end_date if calendar else None),
            3: (calendar.term_3_start_date if calendar else None, calendar.term_3_end_date if calendar else None),
        }
        for student, exams in ((first, first_exams), (second, second_exams)):
            for term, scores in exams.items():
                average = round(sum(scores) / len(scores), 2) if scores else None
                card = await session.scalar(
                    select(ReportCard).where(
                        ReportCard.school_id == SCHOOL_ID,
                        ReportCard.student_id == student.id,
                        ReportCard.academic_year == YEAR,
                        ReportCard.term == term,
                        ReportCard.period_type == "TERM",
                    )
                )
                start, end = periods[term]
                if card is None:
                    session.add(
                        ReportCard(
                            school_id=SCHOOL_ID,
                            student_id=student.id,
                            academic_year=YEAR,
                            term=term,
                            period_type="TERM",
                            period_start_date=start,
                            period_end_date=end,
                            average=average,
                            rank=1,
                            total_students=1,
                            mention=mention_for(average or 0),
                            overall_remark="Generated from approved term exam marks.",
                            status="PUBLISHED",
                        )
                    )
                    created.append(f"report card student {student.id} term {term}")
                else:
                    card.average = average
                    card.mention = mention_for(average or 0)
                    card.status = "PUBLISHED"

        for student, class_row, subjects in ((first, form_one, o_level), (second, upper, a_level)):
            for term, day in ATTENDANCE_DATES.items():
                for subject in subjects:
                    stamp = at(day)
                    exists = await session.scalar(
                        select(StudentAttendance).where(
                            StudentAttendance.school_id == SCHOOL_ID,
                            StudentAttendance.student_id == student.id,
                            StudentAttendance.subject_id == subject.id,
                            StudentAttendance.date == stamp,
                        )
                    )
                    if exists is None:
                        session.add(
                            StudentAttendance(
                                school_id=SCHOOL_ID,
                                academic_year=YEAR,
                                student_id=student.id,
                                class_id=class_row.id,
                                stream_id=stream.id,
                                subject_id=subject.id,
                                teacher_id=teacher.id,
                                date=stamp,
                                status="PRESENT",
                            )
                        )
            for subject in subjects:
                lock = await session.scalar(
                    select(TermLock).where(
                        TermLock.school_id == SCHOOL_ID,
                        TermLock.academic_year == YEAR,
                        TermLock.term == 1,
                        TermLock.class_id == class_row.id,
                        TermLock.stream_id == stream.id,
                        TermLock.subject_id == subject.id,
                    )
                )
                if lock is None:
                    session.add(
                        TermLock(
                            school_id=SCHOOL_ID,
                            academic_year=YEAR,
                            term=1,
                            class_id=class_row.id,
                            stream_id=stream.id,
                            subject_id=subject.id,
                            locked_by=principal.id,
                        )
                    )

        taken = set(
            (
                await session.execute(
                    select(Timetable.day, Timetable.period).where(
                        Timetable.school_id == SCHOOL_ID,
                        Timetable.academic_year == YEAR,
                        Timetable.teacher_id == teacher.id,
                    )
                )
            ).all()
        )
        free = [(day, period) for day in range(1, 6) for period in range(1, 9) if (day, period) not in taken]
        monday = date(2026, 9, 7)

        async def schedule(class_row, subjects):
            for subject in subjects:
                exists = await session.scalar(
                    select(Timetable).where(
                        Timetable.school_id == SCHOOL_ID,
                        Timetable.academic_year == YEAR,
                        Timetable.class_id == class_row.id,
                        Timetable.stream_id == stream.id,
                        Timetable.subject_id == subject.id,
                    )
                )
                if exists is not None or not free:
                    continue
                day, period = free.pop(0)
                start_day = monday + timedelta(days=day - 1)
                start = datetime(start_day.year, start_day.month, start_day.day, 6 + period, 0, tzinfo=timezone.utc)
                session.add(
                    Timetable(
                        school_id=SCHOOL_ID,
                        academic_year=YEAR,
                        day=day,
                        period=period,
                        start=start,
                        end=start + timedelta(minutes=55),
                        class_id=class_row.id,
                        stream_id=stream.id,
                        subject_id=subject.id,
                        teacher_id=teacher.id,
                        classroom_id=rooms[class_row.id].id,
                    )
                )
                created.append(f"timetable {class_row.name} {subject.name}")

        await schedule(form_one, o_level)
        await schedule(upper, a_level)

        for student, status_name, guardian, address in (
            (first, "ADMITTED", "ASHU RICHARD", "bonaberi"),
            (second, "ADMITTED", "Ndi Paul", "Bonaberi, Douala"),
        ):
            profile = await session.scalar(select(StudentProfile).where(StudentProfile.student_id == student.id))
            if profile is None:
                registration, _ = await generate_registration_number(session, SCHOOL_ID, academic_year=YEAR)
                session.add(
                    StudentProfile(
                        school_id=SCHOOL_ID,
                        student_id=student.id,
                        registration_number=registration,
                        address=address,
                        institution_type="SECONDARY",
                        student_category="REGULAR",
                        guardian_name=guardian,
                        guardian_relationship="GUARDIAN",
                        guardian_address=address,
                        emergency_name=guardian,
                        emergency_relationship="GUARDIAN",
                        emergency_address=address,
                        application_status=status_name,
                        submitted_at=at(date(2026, 8, 20)),
                    )
                )
                created.append(f"profile student {student.id}")
            else:
                profile.application_status = status_name
                profile.institution_type = profile.institution_type or "SECONDARY"
                profile.student_category = profile.student_category or "REGULAR"

        for action, entity, entity_id, new_value in (
            ("UPDATE", "enrollment", str(second.id), {"class": UPPER_SIXTH, "series": SERIES, "year": YEAR}),
            ("CREATE", "invoice", str(first.id), {"year": YEAR, "class": FORM_ONE}),
            ("PAYMENT", "payment", "REC-2026-00001", {"student_id": first.id, "status": "CONFIRMED"}),
            ("PAYMENT", "payment", "REC-2026-00002", {"student_id": second.id, "status": "CONFIRMED"}),
            ("UPDATE", "term_lock", f"{YEAR}:1", {"locked_by": principal.id}),
        ):
            exists = await session.scalar(
                select(AuditLog).where(
                    AuditLog.school_id == SCHOOL_ID,
                    AuditLog.action == action,
                    AuditLog.entity == entity,
                    AuditLog.entity_id == entity_id,
                    AuditLog.academic_year == YEAR,
                )
            )
            if exists is None:
                session.add(
                    AuditLog(
                        school_id=SCHOOL_ID,
                        user_id=principal.id if action != "PAYMENT" else bursar.id,
                        action=action,
                        entity=entity,
                        entity_id=entity_id,
                        new_value=new_value,
                        academic_year=YEAR,
                    )
                )

        await session.commit()

    print(f"first-cycle subjects: {len(o_level)}")
    print("second-cycle offered: " + ", ".join(subject.code for subject in a_level))
    print("\n".join(created) if created else "already seeded")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
