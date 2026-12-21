"""Test University: a higher-education demonstration school (decision 6, 17/12/2026), seeded with
the same pattern as Test School (plus-address logins on the shared test inbox, idempotent). Rows
are found by name, code and email (no fixed ids), so the script cannot clash with real data.

    School        Test University (HIGHER_EDUCATION), code TU-DEMO, Buea; year 2026-2027 in semesters
    Logins        eyamberigobert2017+uni_admin@gmail.com     / UniAdmin#2026   school admin
                  eyamberigobert2017+uni_lecturer@gmail.com  / Lecturer#2026   lecturer (all courses)
                  eyamberigobert2017+uni_hod@gmail.com       / Hod#2026        Head of Department
                  eyamberigobert2017+uni_dean@gmail.com      / Dean#2026       Faculty Dean
                  eyamberigobert2017+uni_exams@gmail.com     / Exams#2026      Examination Officer
                  eyamberigobert2017+uni_senate@gmail.com    / Senate#2026     Academic Board / Senate
                  eyamberigobert2017+uni_student1@gmail.com  / Student#2026    Brenda Achu
                  eyamberigobert2017+uni_student2@gmail.com  / Student#2026    Kevin Mbah
    Courses       CSC101 Introduction to Programming (4 cr), MAT101 Calculus I (3), ENG101 Academic
                  English (2): semester 1, ACTIVE; CSC102 Data Structures (4, needs CSC101): semester 2,
                  PUBLISHED. The lecturer is PRIMARY on each.
    Results       Semester 1 approval chain:
                  CSC101  PUBLISHED  (Brenda passed 14.6/20, Kevin failed 7.6/20)
                  MAT101  UNDER_REVIEW at the Head of Department
                  ENG101  RETURNED by the Head of Department ("Check the marks of question 3")
                  Brenda may register for CSC102; Kevin is refused (prerequisite CSC101).

The rest of the year (Year 2, more logins, timetable, attendance, fees, report cards, applications,
coursework, library, inventory, branding) is in ``seed_test_university_year``, which runs after this.

Run inside the api container from /app:

    python -m scripts.seed_test_university
    python -m scripts.seed_test_university_year
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.core.security import hash_password
from app.db.models.academic_calendar import AcademicCalendar
from app.db.models.academic_structure import Class, Classroom, Stream, StreamAssignment, Subject
from app.db.models.academics import Assessment, Grade, ResultBatch, ResultBatchAction
from app.db.models.access import Role, UserRole
from app.db.models.admission import StudentProfile
from app.db.models.attendance import UniversityCourseEnrollment
from app.db.models.courses import Course, CourseOffering, CoursePrerequisite, OfferingTeacher
from app.db.models.enrollment import Enrollment
from app.db.models.identity import InstitutionMembership, InstitutionType, School, Student, Teacher, User
from app.db.models.subscriptions import SubscriptionPlan, TenantSubscription
from app.db.models.teachers import TeacherAssignment
from app.modules.access.academic_year import read_school_academic_year, write_school_academic_year

NAME, CODE = "Test University", "TU-DEMO"
YEAR = "2026-2027"
USERS = (
    # key, role, name, email, password
    ("admin", "SCHOOL_ADMIN", "Test University Admin", "eyamberigobert2017+uni_admin@gmail.com", "UniAdmin#2026"),
    ("lecturer", "LECTURER", "Dr Paul Nfor", "eyamberigobert2017+uni_lecturer@gmail.com", "Lecturer#2026"),
    ("hod", "HEAD_OF_DEPARTMENT", "Prof. Grace Ayuk (HOD Computing)", "eyamberigobert2017+uni_hod@gmail.com", "Hod#2026"),
    ("dean", "FACULTY_DEAN", "Prof. John Tambe (Dean of Science)", "eyamberigobert2017+uni_dean@gmail.com", "Dean#2026"),
    ("exams", "EXAMINATION_OFFICER", "Mrs Esther Fon (Examinations)", "eyamberigobert2017+uni_exams@gmail.com", "Exams#2026"),
    ("senate", "ACADEMIC_BOARD_SENATE", "Academic Board Secretary", "eyamberigobert2017+uni_senate@gmail.com", "Senate#2026"),
    ("student1", "STUDENT", "Brenda Achu", "eyamberigobert2017+uni_student1@gmail.com", "Student#2026"),
    ("student2", "STUDENT", "Kevin Mbah", "eyamberigobert2017+uni_student2@gmail.com", "Student#2026"),
)
COURSES = (
    # code, title, credits, semester, offering status
    ("CSC101", "Introduction to Programming", 4, "1", "ACTIVE"),
    ("MAT101", "Calculus I", 3, "1", "ACTIVE"),
    ("ENG101", "Academic English", 2, "1", "ACTIVE"),
    ("CSC102", "Data Structures", 4, "2", "PUBLISHED"),
)
# Semester 1 marks out of 20: (CA, exam) per student
MARKS = {
    "CSC101": {"student1": (15, 14.5), "student2": (9, 7)},
    "MAT101": {"student1": (12, 11), "student2": (10, 9.5)},
    "ENG101": {"student1": (16, 15), "student2": (13, 12)},
}
CHAIN = ("HEAD_OF_DEPARTMENT", "FACULTY_DEAN", "EXAMINATION_OFFICER", "ACADEMIC_BOARD_SENATE")


def at(day: date, hour: int = 9) -> datetime:
    return datetime(day.year, day.month, day.day, hour, tzinfo=timezone.utc)


def recent(planned: date, days_ago: int) -> date:
    """The planned calendar date, or a recent past day when the seed runs before it: demo history
    is never dated in the future."""
    return min(planned, date.today() - timedelta(days=days_ago))


async def _school(session) -> School:
    school = await session.scalar(select(School).where(School.code == CODE))
    if school is None:
        school = await session.scalar(select(School).where(School.name == NAME))
    if school is None:
        school = School(name=NAME, code=CODE, section="EN", city="Buea", phone="682835504", status="ACTIVE",
                        language="EN", timezone="Africa/Douala")
        session.add(school)
    itype = await session.scalar(select(InstitutionType).where(InstitutionType.code == "HIGHER_EDUCATION"))
    if itype is not None:
        school.institution_type_id = itype.id
    await session.flush()
    return school


async def _user(session, school: School, role: str, name: str, email: str, password: str) -> User:
    user = await session.scalar(select(User).where(User.email == email))
    if user is not None and user.school_id not in (None, school.id):
        raise SystemExit(f"{email} belongs to another school.")
    if user is None:
        user = User(school_id=school.id, email=email)
        session.add(user)
    user.school_id, user.user_type, user.role, user.name = school.id, "TENANT", role, name
    user.password_hash, user.status, user.language = hash_password(password), "ACTIVE", "EN"
    await session.flush()
    membership = await session.scalar(select(InstitutionMembership).where(
        InstitutionMembership.school_id == school.id, InstitutionMembership.user_id == user.id))
    if membership is None:
        membership = InstitutionMembership(school_id=school.id, user_id=user.id, status="ACTIVE", is_primary=True)
        session.add(membership)
        await session.flush()
    code = "PARENT_GUARDIAN" if role == "PARENT" else role
    role_row = await session.scalar(select(Role).where(Role.code == code))
    if role_row and not await session.scalar(select(UserRole.id).where(
            UserRole.membership_id == membership.id, UserRole.role_id == role_row.id)):
        session.add(UserRole(membership_id=membership.id, role_id=role_row.id))
    return user


async def main() -> None:
    notes: list[str] = []
    async with AsyncSessionLocal() as session:
        school = await _school(session)
        sid = school.id

        plan = await session.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == "LEGACY_ACTIVE"))
        if plan and not await session.scalar(select(TenantSubscription.id).where(TenantSubscription.school_id == sid)):
            now = datetime.now(timezone.utc)
            session.add(TenantSubscription(school_id=sid, plan_id=plan.id, status="ACTIVE", starts_at=now - timedelta(days=1),
                                           expires_at=now + timedelta(days=plan.duration_days or 3650)))
        calendar = await session.scalar(select(AcademicCalendar).where(
            AcademicCalendar.school_id == sid, AcademicCalendar.academic_year == YEAR))
        if calendar is None:
            session.add(AcademicCalendar(
                school_id=sid, academic_year=YEAR, year_code="26",
                academic_year_start_date=date(2026, 10, 5), academic_year_end_date=date(2027, 7, 9),
                semester_1_start_date=date(2026, 10, 5), semester_1_end_date=date(2027, 2, 12),
                semester_2_start_date=date(2027, 3, 1), semester_2_end_date=date(2027, 7, 9)))
            notes.append("calendar")
        if await read_school_academic_year(session, sid) is None:
            await write_school_academic_year(session, sid, YEAR, None)

        users = {key: await _user(session, school, role, name, email, pw) for key, role, name, email, pw in USERS}
        lecturer = await session.scalar(select(Teacher).where(Teacher.user_id == users["lecturer"].id))
        if lecturer is None:
            lecturer = Teacher(school_id=sid, user_id=users["lecturer"].id, specialty="Computer Science", status="ACTIVE",
                               email=users["lecturer"].email)
            session.add(lecturer)
            await session.flush()

        klass = await session.scalar(select(Class).where(Class.school_id == sid, Class.name == "Year 1"))
        if klass is None:
            klass = Class(school_id=sid, section="EN", level="UNIVERSITY", name="Year 1", cycle="Undergraduate")
            session.add(klass)
        stream = await session.scalar(select(Stream).where(Stream.school_id == sid, Stream.name == "A"))
        if stream is None:
            stream = Stream(school_id=sid, name="A", capacity=60)
            session.add(stream)
        room = await session.scalar(select(Classroom).where(Classroom.school_id == sid, Classroom.name == "Lecture Hall 1"))
        if room is None:
            room = Classroom(school_id=sid, name="Lecture Hall 1", capacity=120, block="Science")
            session.add(room)
        await session.flush()
        if not await session.scalar(select(StreamAssignment.id).where(
                StreamAssignment.school_id == sid, StreamAssignment.academic_year == YEAR, StreamAssignment.class_id == klass.id)):
            session.add(StreamAssignment(school_id=sid, academic_year=YEAR, class_id=klass.id, stream_id=stream.id,
                                         classroom_id=room.id))

        students = {}
        for number, key in enumerate(("student1", "student2"), start=1):
            student = await session.scalar(select(Student).where(Student.user_id == users[key].id))
            if student is None:
                student = Student(school_id=sid, user_id=users[key].id, name=users[key].name, status="ACTIVE",
                                  gender="F" if key == "student1" else "M")
                session.add(student)
                await session.flush()
                session.add(StudentProfile(school_id=sid, student_id=student.id, registration_number=f"TU26{number:04d}",
                                           application_status="ADMITTED", institution_type="HIGHER_EDUCATION"))
                notes.append(f"student {users[key].name}")
            if not await session.scalar(select(Enrollment.id).where(
                    Enrollment.student_id == student.id, Enrollment.academic_year == YEAR)):
                session.add(Enrollment(school_id=sid, academic_year=YEAR, student_id=student.id, class_id=klass.id,
                                       stream_id=stream.id, cycle="Undergraduate", status="ACTIVE"))
            students[key] = student
        await session.flush()

        courses, subjects, offerings = {}, {}, {}
        for code, title, credits, semester, status in COURSES:
            subject = await session.scalar(select(Subject).where(Subject.school_id == sid, Subject.code == code))
            if subject is None:
                subject = Subject(school_id=sid, name=title, code=code, credits=credits, coefficient=1)
                session.add(subject)
                await session.flush()
            course = await session.scalar(select(Course).where(Course.school_id == sid, Course.code == code))
            if course is None:
                course = Course(school_id=sid, code=code, title=title, credit_value=credits, department="Computing",
                                legacy_subject_id=subject.id)
                session.add(course)
                await session.flush()
            offering = await session.scalar(select(CourseOffering).where(
                CourseOffering.school_id == sid, CourseOffering.course_id == course.id, CourseOffering.academic_year == YEAR))
            if offering is None:
                offering = CourseOffering(school_id=sid, course_id=course.id, subject_id=subject.id, class_id=klass.id,
                                          stream_id=stream.id, code=f"{code}-2026-S{semester}", academic_year=YEAR,
                                          semester=semester, capacity=60, status=status, lifecycle_stage=status)
                session.add(offering)
                await session.flush()
                session.add(OfferingTeacher(school_id=sid, offering_id=offering.id, teacher_id=lecturer.id, role="PRIMARY",
                                            status="ACTIVE"))
                notes.append(f"offering {code} ({status.lower()})")
            if not await session.scalar(select(TeacherAssignment.id).where(
                    TeacherAssignment.school_id == sid, TeacherAssignment.academic_year == YEAR,
                    TeacherAssignment.teacher_id == lecturer.id, TeacherAssignment.subject_id == subject.id)):
                session.add(TeacherAssignment(school_id=sid, academic_year=YEAR, teacher_id=lecturer.id, subject_id=subject.id,
                                              class_id=klass.id, stream_id=stream.id))
            courses[code], subjects[code], offerings[code] = course, subject, offering
        if not await session.scalar(select(CoursePrerequisite.id).where(
                CoursePrerequisite.course_id == courses["CSC102"].id, CoursePrerequisite.requires_course_id == courses["CSC101"].id)):
            session.add(CoursePrerequisite(school_id=sid, course_id=courses["CSC102"].id, requires_course_id=courses["CSC101"].id))

        # Semester 1 registrations, marks and the approval chain at three different points.
        for key, student in students.items():
            for code in MARKS:
                if not await session.scalar(select(UniversityCourseEnrollment.id).where(
                        UniversityCourseEnrollment.student_id == student.id, UniversityCourseEnrollment.course_id == code,
                        UniversityCourseEnrollment.academic_year == YEAR, UniversityCourseEnrollment.term == 1)):
                    session.add(UniversityCourseEnrollment(school_id=sid, student_id=student.id, course_id=code,
                                                           academic_year=YEAR, term=1, status="ACTIVE"))
        plan_status = {"CSC101": "PUBLISHED", "MAT101": "UNDER_REVIEW", "ENG101": "RETURNED"}
        for code, marks in MARKS.items():
            subject = subjects[code]
            existing = await session.scalar(select(ResultBatch).where(
                ResultBatch.school_id == sid, ResultBatch.academic_year == YEAR, ResultBatch.term == 1,
                ResultBatch.subject_id == subject.id))
            if existing is not None:
                continue
            status = plan_status[code]
            ca_day, exam_day = recent(date(2026, 11, 20), 45), recent(date(2027, 2, 3), 18)
            submit_day = exam_day + timedelta(days=3)
            published = at(submit_day + timedelta(days=5)) if status == "PUBLISHED" else None
            ca = Assessment(school_id=sid, academic_year=YEAR, class_id=klass.id, stream_id=stream.id, subject_id=subject.id,
                            term=1, sequence=1, type="CA", date=at(ca_day), max_mark=20, published_at=published)
            exam = Assessment(school_id=sid, academic_year=YEAR, class_id=klass.id, stream_id=stream.id, subject_id=subject.id,
                              term=1, sequence=None, type="EXAM", date=at(exam_day), max_mark=20, published_at=published)
            session.add_all([ca, exam])
            await session.flush()
            grade_status = {"PUBLISHED": "APPROVED", "UNDER_REVIEW": "SUBMITTED", "RETURNED": "REJECTED"}[status]
            for key, (ca_mark, exam_mark) in marks.items():
                for assessment, mark in ((ca, ca_mark), (exam, exam_mark)):
                    session.add(Grade(
                        school_id=sid, student_id=students[key].id, assessment_id=assessment.id, subject_id=subject.id,
                        mark=mark, max_mark=20, teacher_id=lecturer.id, approval_status=grade_status,
                        submitted_at=at(submit_day),
                        approved_by=users["senate"].id if grade_status == "APPROVED" else None,
                        approved_at=at(submit_day + timedelta(days=4)) if grade_status == "APPROVED" else None,
                        rejection_reason="Check the marks of question 3" if grade_status == "REJECTED" else None,
                    ))
            batch = ResultBatch(school_id=sid, academic_year=YEAR, term=1, class_id=klass.id, stream_id=stream.id,
                                subject_id=subject.id, offering_id=offerings[code].id, status=status,
                                current_stage={"PUBLISHED": 4, "UNDER_REVIEW": 1, "RETURNED": 0}[status],
                                submitted_by=users["lecturer"].id, submitted_at=at(submit_day), published_at=published)
            session.add(batch)
            await session.flush()
            history = [(1, "SUBMIT", "lecturer", None)]
            if status == "PUBLISHED":
                history += [(n, "APPROVE", CHAIN[n - 1], None) for n in range(1, 5)] + [(4, "PUBLISH", "ACADEMIC_BOARD_SENATE", None)]
            elif status == "RETURNED":
                history.append((1, "RETURN", "HEAD_OF_DEPARTMENT", "Check the marks of question 3"))
            role_user = {"lecturer": users["lecturer"], "HEAD_OF_DEPARTMENT": users["hod"], "FACULTY_DEAN": users["dean"],
                         "EXAMINATION_OFFICER": users["exams"], "ACADEMIC_BOARD_SENATE": users["senate"]}
            for n, (stage, action, who, comment) in enumerate(history):
                session.add(ResultBatchAction(batch_id=batch.id, stage=stage, action=action, actor_id=role_user[who].id,
                                              comment=comment, created_at=at(submit_day) + timedelta(days=n)))
            notes.append(f"{code} results {status.lower()}")
        await session.commit()
    print("Test University:", ", ".join(notes) if notes else "already up to date")


async def _run() -> None:
    try:
        await main()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
