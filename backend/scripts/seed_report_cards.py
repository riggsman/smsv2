"""Finish Test School's 2026-2027 demonstration report cards.

Runs after ``seed_academic_year`` (which creates the marks) and makes the two
demonstration students ready for a report card demo:

- the 2026-2027 calendar with its three term dates, and 2026-2027 as the
  school's current year when it has none;
- believable ages: the Form 1 student is 12 and the Upper Sixth student is 17;
- subject coefficients in the Cameroon anglophone (GCE) style. The GCE Board
  grades each paper on its own; these are the school's weights for averages:
    O level (first cycle):  4 English Language, French, Mathematics
                            3 Biology, Chemistry, Physics, Literature, Additional Maths
                            2 every other O-level subject
    A level (second cycle): 5 every main subject of a series, 2 ICT (subsidiary)
- the Upper Sixth (series S1) student's subject registrations, because a
  second-cycle student is graded only on the subjects they registered for;
- the school's grading scale (/20) with mentions and remarks in English and French;
- one attendance register mark per school day of each term (Monday to Friday,
  without public holidays), keeping any mark already recorded that day;
- the report cards, recomputed by the same code as the "Generate report cards"
  action, so averages use coefficients and ranks follow the term average.

Idempotent. Run inside the api container from /app:

    python -m scripts.seed_report_cards

or as part of the whole demonstration data set:

    python seeder.py demo
"""

from __future__ import annotations

import asyncio
import random
from datetime import date, datetime, time, timezone

from fastapi import HTTPException
from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.db.models.academic_calendar import AcademicCalendar
from app.db.models.academic_structure import Subject
from app.db.models.academics import RemarkRule
from app.db.models.admission import StudentProfile
from app.db.models.attendance import StudentAttendance
from app.db.models.enrollment import Enrollment, StudentSubjectRegistration
from app.db.models.identity import School, Student
from app.db.models.teachers import TeacherAssignment
from app.modules.academic_calendar.school_days import school_dates
from app.modules.access.academic_year import read_school_academic_year, write_school_academic_year

SCHOOL_ID = 5
YEAR = "2026-2027"
PRINCIPAL_USER_ID = 3490
FIRST_STUDENT_ID = 626  # Form 1
SECOND_STUDENT_ID = 1016  # Upper Sixth, series S1
S1_SUBJECTS = ("GCE-A-0715", "GCE-A-0780", "GCE-A-0765")  # Chemistry, Physics, Pure Maths with Mechanics

TERMS = {
    1: (date(2026, 9, 7), date(2026, 12, 18)),
    2: (date(2027, 1, 4), date(2027, 2, 19)),
    3: (date(2027, 3, 8), date(2027, 6, 18)),
}

STUDENTS = {
    FIRST_STUDENT_ID: (datetime(2014, 3, 12, tzinfo=timezone.utc), "Kumba"),
    SECOND_STUDENT_ID: (datetime(2009, 6, 14, tzinfo=timezone.utc), "Bamenda"),
}

O_LEVEL_COEFFICIENTS = {
    4: ("0530", "0545", "0570"),
    3: ("0510", "0515", "0580", "0535", "0575"),
}
O_LEVEL_DEFAULT = 2
A_LEVEL_COEFFICIENTS = {2: ("0796",)}
A_LEVEL_DEFAULT = 5

SCALE = (
    (18, 20, "A+", "Excellent", "Excellent",
     "Excellent work. Keep it up.", "Excellent travail. Continuez ainsi."),
    (16, 17.99, "A", "Very good", "Très bien",
     "Very good results. Well done.", "Très bons résultats. Félicitations."),
    (14, 15.99, "B", "Good", "Bien",
     "Good work. Keep improving.", "Bon travail. Continuez vos efforts."),
    (12, 13.99, "C", "Fairly good", "Assez bien",
     "Fairly good work. More effort will bring better results.",
     "Assez bon travail. Plus d'efforts donneront de meilleurs résultats."),
    (10, 11.99, "D", "Average", "Passable",
     "Average. Work harder to consolidate your results.",
     "Passable. Travaillez davantage pour consolider vos résultats."),
    (8, 9.99, "E", "Weak", "Insuffisant",
     "Below average. Serious effort is needed.", "Insuffisant. Des efforts sérieux sont nécessaires."),
    (0, 7.99, "F", "Poor", "Médiocre",
     "Poor results. Urgent improvement is required.",
     "Résultats médiocres. Une amélioration urgente est nécessaire."),
)


def coefficient_for(code: str | None) -> int | None:
    text = (code or "").upper()
    board = text[-4:]
    if text.startswith("GCE-O-"):
        return next((c for c, codes in O_LEVEL_COEFFICIENTS.items() if board in codes), O_LEVEL_DEFAULT)
    if text.startswith("GCE-A-"):
        return next((c for c, codes in A_LEVEL_COEFFICIENTS.items() if board in codes), A_LEVEL_DEFAULT)
    return None


def register_status(student_id: int, day: date) -> tuple[str, str | None]:
    """The same status for a student and day on every run."""
    roll = random.Random(f"{student_id}:{day.isoformat()}").random()
    if roll < 0.025:
        return "ABSENT", None
    if roll < 0.04:
        return "EXCUSED", "Medical appointment"
    if roll < 0.06:
        return "LATE", None
    return "PRESENT", None


async def _calendar(session, notes: list[str]) -> None:
    calendar = await session.scalar(
        select(AcademicCalendar).where(AcademicCalendar.school_id == SCHOOL_ID, AcademicCalendar.academic_year == YEAR)
    )
    if calendar is None:
        calendar = AcademicCalendar(
            school_id=SCHOOL_ID,
            academic_year=YEAR,
            year_code="26",
            academic_year_start_date=TERMS[1][0],
            academic_year_end_date=TERMS[3][1],
        )
        session.add(calendar)
        notes.append("calendar 2026-2027")
    for term, (start, end) in TERMS.items():
        if getattr(calendar, f"term_{term}_start_date") is None:
            setattr(calendar, f"term_{term}_start_date", start)
            setattr(calendar, f"term_{term}_end_date", end)
            notes.append(f"term {term} dates")
    # Pages filter by the institution's current year. Set it only when the school has
    # none, so a year chosen later in the settings is kept.
    if await read_school_academic_year(session, SCHOOL_ID) is None:
        await write_school_academic_year(session, SCHOOL_ID, YEAR, PRINCIPAL_USER_ID)
        notes.append(f"current academic year {YEAR}")


async def _students(session, notes: list[str]) -> None:
    for student_id, (dob, birth_place) in STUDENTS.items():
        student = await session.get(Student, student_id)
        if student is None or student.school_id != SCHOOL_ID:
            raise SystemExit(f"Demonstration student {student_id} is not in Test School.")
        if student.dob != dob:
            student.dob = dob
            notes.append(f"date of birth student {student_id}")
        profile = await session.scalar(select(StudentProfile).where(StudentProfile.student_id == student_id))
        if profile is not None and profile.birth_place != birth_place:
            profile.birth_place = birth_place
            notes.append(f"place of birth student {student_id}")


async def _coefficients(session, notes: list[str]) -> None:
    changed = 0
    for subject in (await session.scalars(select(Subject).where(Subject.school_id == SCHOOL_ID))).all():
        coefficient = coefficient_for(subject.code)
        if coefficient is not None and float(subject.coefficient or 0) != coefficient:
            subject.coefficient = coefficient
            changed += 1
    if changed:
        notes.append(f"{changed} subject coefficients")


async def _registrations(session, notes: list[str]) -> None:
    for code in S1_SUBJECTS:
        subject = await session.scalar(select(Subject).where(Subject.school_id == SCHOOL_ID, Subject.code == code))
        if subject is None:
            raise SystemExit(f"Missing A-level subject {code}.")
        row = await session.scalar(
            select(StudentSubjectRegistration).where(
                StudentSubjectRegistration.school_id == SCHOOL_ID,
                StudentSubjectRegistration.student_id == SECOND_STUDENT_ID,
                StudentSubjectRegistration.subject_id == subject.id,
                StudentSubjectRegistration.academic_year == YEAR,
            )
        )
        if row is None:
            session.add(StudentSubjectRegistration(
                school_id=SCHOOL_ID, student_id=SECOND_STUDENT_ID, subject_id=subject.id,
                academic_year=YEAR, status="ACTIVE",
            ))
            notes.append(f"registration {code}")
        elif row.status != "ACTIVE":
            row.status = "ACTIVE"
            notes.append(f"registration {code} reactivated")


async def _grading_scale(session, notes: list[str]) -> None:
    rules = (await session.scalars(
        select(RemarkRule).where(
            RemarkRule.school_id == SCHOOL_ID, RemarkRule.level == "SECONDARY", RemarkRule.system == "/20"
        )
    )).all()
    by_grade = {rule.grade: rule for rule in rules}
    for low, high, grade, mention_en, mention_fr, remark_en, remark_fr in SCALE:
        values = dict(min_mark=low, max_mark=high, mention_en=mention_en, mention_fr=mention_fr,
                      remark_en=remark_en, remark_fr=remark_fr, active=True)
        rule = by_grade.get(grade)
        if rule is None:
            session.add(RemarkRule(school_id=SCHOOL_ID, level="SECONDARY", system="/20", grade=grade, **values))
            notes.append(f"grade {grade}")
        else:
            for key, value in values.items():
                setattr(rule, key, value)


async def _attendance(session, notes: list[str]) -> None:
    added = 0
    for student_id in (FIRST_STUDENT_ID, SECOND_STUDENT_ID):
        enrollment = await session.scalar(
            select(Enrollment).where(
                Enrollment.school_id == SCHOOL_ID, Enrollment.student_id == student_id,
                Enrollment.academic_year == YEAR, Enrollment.status == "ACTIVE",
            )
        )
        if enrollment is None:
            raise SystemExit(f"Student {student_id} has no active {YEAR} enrollment.")
        lessons = (await session.execute(
            select(TeacherAssignment.subject_id, TeacherAssignment.teacher_id)
            .where(
                TeacherAssignment.school_id == SCHOOL_ID, TeacherAssignment.academic_year == YEAR,
                TeacherAssignment.class_id == enrollment.class_id, TeacherAssignment.stream_id == enrollment.stream_id,
            )
            .order_by(TeacherAssignment.subject_id)
        )).all()
        if student_id == SECOND_STUDENT_ID:
            registered = set((await session.scalars(
                select(StudentSubjectRegistration.subject_id).where(
                    StudentSubjectRegistration.school_id == SCHOOL_ID,
                    StudentSubjectRegistration.student_id == student_id,
                    StudentSubjectRegistration.academic_year == YEAR,
                    StudentSubjectRegistration.status == "ACTIVE",
                )
            )).all())
            lessons = [lesson for lesson in lessons if lesson.subject_id in registered]
        if not lessons:
            raise SystemExit(f"Student {student_id} has no subjects assigned to a teacher.")
        marked = {
            moment.date()
            for moment in (await session.scalars(
                select(StudentAttendance.date).where(
                    StudentAttendance.school_id == SCHOOL_ID, StudentAttendance.student_id == student_id,
                    StudentAttendance.academic_year == YEAR,
                )
            )).all()
        }
        for start, end in TERMS.values():
            for index, day in enumerate(school_dates(start, end)):
                if day in marked:
                    continue
                status, reason = register_status(student_id, day)
                subject_id, teacher_id = lessons[index % len(lessons)]
                session.add(StudentAttendance(
                    school_id=SCHOOL_ID, academic_year=YEAR, student_id=student_id,
                    class_id=enrollment.class_id, stream_id=enrollment.stream_id,
                    subject_id=subject_id, teacher_id=teacher_id,
                    date=datetime.combine(day, time(7, 30), tzinfo=timezone.utc),
                    status=status, reason=reason,
                ))
                added += 1
    if added:
        notes.append(f"{added} attendance register marks")


async def _report_cards() -> list[str]:
    from app.modules.academics.router import generate_report_cards
    from app.schemas.academics.request import ReportCardGenerateRequest

    results = []
    for term in TERMS:
        async with AsyncSessionLocal() as session:
            try:
                outcome = await generate_report_cards(
                    ReportCardGenerateRequest(academic_year=YEAR, term=term, regenerate=True),
                    db=session,
                    current_user={"role": "PRINCIPAL", "user_id": PRINCIPAL_USER_ID},
                    tenant={"school_id": SCHOOL_ID},
                )
                results.append(f"term {term}: {outcome['message']}")
            except HTTPException as exc:
                results.append(f"term {term}: not generated ({exc.detail})")
    return results


async def main() -> None:
    notes: list[str] = []
    async with AsyncSessionLocal() as session:
        school = await session.get(School, SCHOOL_ID)
        if school is None or school.name != "Test School":
            raise SystemExit("Refusing to seed: school 5 is not Test School.")
        await _calendar(session, notes)
        await _students(session, notes)
        await _coefficients(session, notes)
        await _registrations(session, notes)
        await _grading_scale(session, notes)
        await session.flush()
        await _attendance(session, notes)
        await session.commit()
    print("Test School report card data:", ", ".join(notes) if notes else "already up to date")
    for line in await _report_cards():
        print("  report cards", line)


async def _run() -> None:
    try:
        await main()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
