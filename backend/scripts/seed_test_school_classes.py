"""Fill the class records Test School is missing, using rows that already exist.

Create rules this follows:
- Class: section, level, name, optional cycle. Existing classes are reused.
- Stream: name, capacity. Existing streams are reused.
- Classroom: name, capacity, optional block.
- Stream assignment: academic year, class, stream, classroom.
- Teacher assignment: academic year, teacher, subject, class, stream.
- Form master: academic year, class, stream, teacher.
- Fee structure: academic year, class, fee type, amount in the same unit as current fees.
- Timetable: year, day, period, start, end, class, stream, subject, teacher, classroom.
- Assessment: year, class, stream, subject, term, type, date, max mark.
- Grade: student, assessment, subject, mark, max mark, teacher.
- Attendance: year, student, class, stream, subject, teacher, date, status.

No users or students are created. Both enrolled students stay on Form 1 stream A.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.db.models.academic_structure import Class, Classroom, Stream, StreamAssignment, Subject
from app.db.models.academics import Assessment, Grade
from app.db.models.attendance import StudentAttendance, Timetable
from app.db.models.enrollment import Enrollment
from app.db.models.fees import FeeStructure
from app.db.models.identity import School, Teacher
from app.db.models.teachers import FormMaster, TeacherAssignment

SCHOOL_ID = 5
YEAR = "2026-2027"
TEACHER_ID = 726
FORM_ONE = "Form 1"
FORM_TWO = "FORM 2"
STREAM_NAME = "A"
TUITION = 50_000
PTA = 5_000
PRINCIPAL_USER_ID = 3490

# Ordinary-level subjects already stored for this school. Form 1 is 1st cycle.
FORM_ONE_SUBJECTS = ("GCE-O-0570", "GCE-O-0530", "GCE-O-0545", "GCE-O-0510")
FORM_TWO_SUBJECTS = ("GCE-O-0570",)

LESSONS = (
    # day, period, start, end, class name, subject code
    (1, 1, datetime(2026, 9, 7, 7, 0, tzinfo=timezone.utc), datetime(2026, 9, 7, 7, 55, tzinfo=timezone.utc), FORM_ONE, "GCE-O-0570"),
    (1, 2, datetime(2026, 9, 7, 8, 0, tzinfo=timezone.utc), datetime(2026, 9, 7, 8, 55, tzinfo=timezone.utc), FORM_ONE, "GCE-O-0530"),
    (2, 1, datetime(2026, 9, 8, 7, 0, tzinfo=timezone.utc), datetime(2026, 9, 8, 7, 55, tzinfo=timezone.utc), FORM_ONE, "GCE-O-0545"),
    (2, 2, datetime(2026, 9, 8, 8, 0, tzinfo=timezone.utc), datetime(2026, 9, 8, 8, 55, tzinfo=timezone.utc), FORM_ONE, "GCE-O-0510"),
    (3, 1, datetime(2026, 9, 9, 7, 0, tzinfo=timezone.utc), datetime(2026, 9, 9, 7, 55, tzinfo=timezone.utc), FORM_TWO, "GCE-O-0570"),
)

MARKS = {626: 14.0, 1016: 12.0}
ATTENDANCE_AT = datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc)


async def one(session, model, *where):
    return (await session.execute(select(model).where(*where))).scalar_one_or_none()


async def main() -> None:
    created: list[str] = []
    async with AsyncSessionLocal() as session:
        school = await one(session, School, School.id == SCHOOL_ID)
        if school is None or school.name != "Test School":
            raise SystemExit("Refusing to seed: school 5 is not Test School.")

        teacher = await one(session, Teacher, Teacher.id == TEACHER_ID, Teacher.school_id == SCHOOL_ID)
        if teacher is None:
            raise SystemExit("Refusing to seed: teacher 726 is not in Test School.")
        if not teacher.specialty:
            teacher.specialty = "Mathematics"
            created.append("teacher 726 specialty Mathematics")

        classes = {}
        for name in (FORM_ONE, FORM_TWO):
            row = await one(session, Class, Class.school_id == SCHOOL_ID, Class.name == name, Class.level == "SECONDARY", Class.branch_id.is_(None))
            if row is None:
                raise SystemExit(f"Missing class {name}. This seed does not create classes or users.")
            classes[name] = row

        stream = await one(session, Stream, Stream.school_id == SCHOOL_ID, Stream.name == STREAM_NAME)
        if stream is None:
            raise SystemExit("Missing stream A.")

        subjects = {}
        for code in set(FORM_ONE_SUBJECTS + FORM_TWO_SUBJECTS):
            row = await one(session, Subject, Subject.school_id == SCHOOL_ID, Subject.code == code)
            if row is None:
                raise SystemExit(f"Missing subject {code}.")
            subjects[code] = row

        rooms = {}
        for class_name in (FORM_ONE, FORM_TWO):
            room_name = f"{class_name} A"
            room = await one(session, Classroom, Classroom.school_id == SCHOOL_ID, Classroom.name == room_name)
            if room is None:
                room = Classroom(school_id=SCHOOL_ID, name=room_name, capacity=stream.capacity or 45, block="Main")
                session.add(room)
                await session.flush()
                created.append(f"classroom {room_name}")
            rooms[class_name] = room

            link = await one(
                session,
                StreamAssignment,
                StreamAssignment.school_id == SCHOOL_ID,
                StreamAssignment.academic_year == YEAR,
                StreamAssignment.class_id == classes[class_name].id,
                StreamAssignment.stream_id == stream.id,
            )
            if link is None:
                session.add(
                    StreamAssignment(
                        school_id=SCHOOL_ID,
                        academic_year=YEAR,
                        class_id=classes[class_name].id,
                        stream_id=stream.id,
                        classroom_id=room.id,
                    )
                )
                created.append(f"stream assignment {class_name} / {STREAM_NAME} / {YEAR}")

        for class_name, codes in ((FORM_ONE, FORM_ONE_SUBJECTS), (FORM_TWO, FORM_TWO_SUBJECTS)):
            for code in codes:
                exists = await one(
                    session,
                    TeacherAssignment,
                    TeacherAssignment.school_id == SCHOOL_ID,
                    TeacherAssignment.academic_year == YEAR,
                    TeacherAssignment.teacher_id == teacher.id,
                    TeacherAssignment.subject_id == subjects[code].id,
                    TeacherAssignment.class_id == classes[class_name].id,
                    TeacherAssignment.stream_id == stream.id,
                )
                if exists is None:
                    session.add(
                        TeacherAssignment(
                            school_id=SCHOOL_ID,
                            academic_year=YEAR,
                            teacher_id=teacher.id,
                            subject_id=subjects[code].id,
                            class_id=classes[class_name].id,
                            stream_id=stream.id,
                        )
                    )
                    created.append(f"teacher assignment {class_name} {subjects[code].name}")

            master = await one(
                session,
                FormMaster,
                FormMaster.school_id == SCHOOL_ID,
                FormMaster.academic_year == YEAR,
                FormMaster.class_id == classes[class_name].id,
                FormMaster.stream_id == stream.id,
            )
            if master is None:
                session.add(
                    FormMaster(
                        school_id=SCHOOL_ID,
                        academic_year=YEAR,
                        class_id=classes[class_name].id,
                        stream_id=stream.id,
                        teacher_id=teacher.id,
                    )
                )
                created.append(f"form master {class_name} / {STREAM_NAME}")

        # The older tuition row uses 2026/2027, which does not match enrollment year 2026-2027.
        slash = (
            await session.execute(
                select(FeeStructure).where(
                    FeeStructure.school_id == SCHOOL_ID,
                    FeeStructure.class_id == classes[FORM_ONE].id,
                    FeeStructure.fee_type == "TUITION",
                    FeeStructure.academic_year == "2026/2027",
                )
            )
        ).scalar_one_or_none()
        if slash is not None:
            slash.academic_year = YEAR
            created.append("fee year aligned 2026/2027 -> 2026-2027 for Form 1 tuition")

        for class_name, fee_type, amount in (
            (FORM_ONE, "TUITION", TUITION),
            (FORM_ONE, "PTA", PTA),
            (FORM_TWO, "TUITION", TUITION),
            (FORM_TWO, "PTA", PTA),
        ):
            exists = await one(
                session,
                FeeStructure,
                FeeStructure.school_id == SCHOOL_ID,
                FeeStructure.academic_year == YEAR,
                FeeStructure.class_id == classes[class_name].id,
                FeeStructure.fee_type == fee_type,
            )
            if exists is None:
                session.add(
                    FeeStructure(
                        school_id=SCHOOL_ID,
                        academic_year=YEAR,
                        class_id=classes[class_name].id,
                        fee_type=fee_type,
                        amount=amount,
                        description=f"{fee_type.title()} for {class_name} {YEAR}",
                    )
                )
                created.append(f"fee {class_name} {fee_type} {amount}")

        for day, period, start, end, class_name, code in LESSONS:
            exists = await one(
                session,
                Timetable,
                Timetable.school_id == SCHOOL_ID,
                Timetable.academic_year == YEAR,
                Timetable.day == day,
                Timetable.period == period,
                Timetable.class_id == classes[class_name].id,
                Timetable.stream_id == stream.id,
            )
            if exists is None:
                session.add(
                    Timetable(
                        school_id=SCHOOL_ID,
                        academic_year=YEAR,
                        day=day,
                        period=period,
                        start=start,
                        end=end,
                        class_id=classes[class_name].id,
                        stream_id=stream.id,
                        subject_id=subjects[code].id,
                        teacher_id=teacher.id,
                        classroom_id=rooms[class_name].id,
                    )
                )
                created.append(f"timetable {class_name} day {day} period {period} {subjects[code].name}")

        maths = subjects["GCE-O-0570"]
        assessment = await one(
            session,
            Assessment,
            Assessment.school_id == SCHOOL_ID,
            Assessment.academic_year == YEAR,
            Assessment.class_id == classes[FORM_ONE].id,
            Assessment.stream_id == stream.id,
            Assessment.subject_id == maths.id,
            Assessment.term == 1,
            Assessment.type == "SEQUENCE",
            Assessment.sequence == 1,
        )
        if assessment is None:
            assessment = Assessment(
                school_id=SCHOOL_ID,
                academic_year=YEAR,
                class_id=classes[FORM_ONE].id,
                stream_id=stream.id,
                subject_id=maths.id,
                term=1,
                sequence=1,
                type="SEQUENCE",
                date=datetime(2026, 10, 15, 8, 0, tzinfo=timezone.utc),
                max_mark=20,
            )
            session.add(assessment)
            await session.flush()
            created.append("assessment Form 1 Mathematics sequence 1")

        enrollments = (
            await session.execute(
                select(Enrollment).where(
                    Enrollment.school_id == SCHOOL_ID,
                    Enrollment.academic_year == YEAR,
                    Enrollment.class_id == classes[FORM_ONE].id,
                    Enrollment.stream_id == stream.id,
                    Enrollment.status == "ACTIVE",
                )
            )
        ).scalars().all()
        for enrollment in enrollments:
            mark = MARKS.get(enrollment.student_id)
            if mark is None:
                continue
            grade = await one(
                session,
                Grade,
                Grade.student_id == enrollment.student_id,
                Grade.assessment_id == assessment.id,
            )
            if grade is None:
                session.add(
                    Grade(
                        school_id=SCHOOL_ID,
                        student_id=enrollment.student_id,
                        assessment_id=assessment.id,
                        subject_id=maths.id,
                        mark=mark,
                        max_mark=20,
                        teacher_id=teacher.id,
                        approval_status="APPROVED",
                        approved_by=PRINCIPAL_USER_ID,
                        approved_at=datetime(2026, 10, 20, 9, 0, tzinfo=timezone.utc),
                    )
                )
                created.append(f"grade student {enrollment.student_id} {mark}/20")

            attendance = await one(
                session,
                StudentAttendance,
                StudentAttendance.school_id == SCHOOL_ID,
                StudentAttendance.student_id == enrollment.student_id,
                StudentAttendance.subject_id == maths.id,
                StudentAttendance.date == ATTENDANCE_AT,
            )
            if attendance is None:
                session.add(
                    StudentAttendance(
                        school_id=SCHOOL_ID,
                        academic_year=YEAR,
                        student_id=enrollment.student_id,
                        class_id=classes[FORM_ONE].id,
                        stream_id=stream.id,
                        subject_id=maths.id,
                        teacher_id=teacher.id,
                        date=ATTENDANCE_AT,
                        status="PRESENT",
                    )
                )
                created.append(f"attendance student {enrollment.student_id} PRESENT")

        await session.commit()

    if created:
        print("\n".join(created))
    else:
        print("already seeded")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
