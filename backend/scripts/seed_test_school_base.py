"""Create the Test School rows the other demo seeds depend on.

The scripts in this folder (``seed_test_school_classes``, ``seed_academic_year``
and ``seed_inventory``) expect school 5, its principal, bursar, teacher and
students, the class list, stream A, the GCE subject catalogue and two active
2026-2027 enrollments to already exist. None of them create that base layer.

This script creates it, idempotently, with the fixed IDs those scripts use:

    school 5 "Test School"        users 3490 principal, 3491 teacher,
                                   3492 bursar, 3493/3494 students,
                                   3495 owner, 3496 vice principal,
                                   3497 parent, 3498 school admin
    teacher 726                   students 626 / 1016
    parent links                  parent 3497 -> students 626 / 1016
    classes Form 1, FORM 2, Upper Sixth, stream A
    subjects: every GCE O- and A-level course in the reference
              catalogue (gce_courses), named as the GCE Board names them

The demo credentials match README.md. Every role has its own plus-address
on the shared test inbox, so real emails reach one mailbox:

    eyamberigobert2017+proprietor@gmail.com / Owner#2026
    eyamberigobert2017+principal@gmail.com / Principal#2026
    eyamberigobert2017+vice_principal@gmail.com / Vice#2026
    eyamberigobert2017+bursar@gmail.com / Bursar#2026
    eyamberigobert2017+teacher@gmail.com / Teacher#2026
    eyamberigobert2017+student@gmail.com / Student#2026
    eyamberigobert2017+parent@gmail.com / Parent#2026
    eyamberigobert2017+school_admin@gmail.com / password1234

Run inside the api container from /app:

    python -m scripts.seed_test_school_base

Or run the whole demonstration data set in order:

    python seeder.py demo

Credentials can be overridden with the matching SEED_TEST_SCHOOL_*_EMAIL and
SEED_TEST_SCHOOL_*_PASSWORD variables. Re-running restores the demo accounts,
including their emails, roles and passwords.
"""

from __future__ import annotations

import asyncio
import os

from sqlalchemy import select, text

from app.core.database import AsyncSessionLocal, engine
from app.core.security import hash_password
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.access import Role, UserRole
from app.db.models.enrollment import Enrollment
from app.db.models.identity import (
    InstitutionMembership,
    InstitutionType,
    Parent,
    ParentLink,
    School,
    Student,
    Teacher,
    User,
)

SCHOOL_ID = 5
SCHOOL_NAME = "Test School"
SCHOOL_CODE = "TS-0005"
LEGACY_SCHOOL_CODE = "TEST-SCHOOL"  # code used by earlier versions of this seed
SCHOOL_CITY = "Douala"
SCHOOL_PHONE = "682835503"
YEAR = "2026-2027"

PRINCIPAL_USER_ID = 3490
TEACHER_USER_ID = 3491
BURSAR_USER_ID = 3492
FIRST_STUDENT_USER_ID = 3493
SECOND_STUDENT_USER_ID = 3494
OWNER_USER_ID = 3495
VICE_PRINCIPAL_USER_ID = 3496
PARENT_USER_ID = 3497
SCHOOL_ADMIN_USER_ID = 3498

TEACHER_ID = 726
FIRST_STUDENT_ID = 626
SECOND_STUDENT_ID = 1016

DEFAULT_PASSWORD = "password1234"

USERS = (
    (
        PRINCIPAL_USER_ID,
        "PRINCIPAL",
        "Principal Test School",
        "SEED_TEST_SCHOOL_PRINCIPAL_EMAIL",
        "eyamberigobert2017+principal@gmail.com",
        "Principal#2026",
    ),
    (
        TEACHER_USER_ID,
        "TEACHER",
        "Teacher Test School",
        "SEED_TEST_SCHOOL_TEACHER_EMAIL",
        "eyamberigobert2017+teacher@gmail.com",
        "Teacher#2026",
    ),
    (
        BURSAR_USER_ID,
        "BURSAR",
        "Bursar Test School",
        "SEED_TEST_SCHOOL_BURSAR_EMAIL",
        "eyamberigobert2017+bursar@gmail.com",
        "Bursar#2026",
    ),
    (
        FIRST_STUDENT_USER_ID,
        "STUDENT",
        "ASHU RICHARD",
        "SEED_TEST_SCHOOL_STUDENT1_EMAIL",
        "eyamberigobert2017+student@gmail.com",
        "Student#2026",
    ),
    (
        SECOND_STUDENT_USER_ID,
        "STUDENT",
        "Ndi Paul",
        "SEED_TEST_SCHOOL_STUDENT2_EMAIL",
        "eyamberigobert2017+student2@gmail.com",
        DEFAULT_PASSWORD,
    ),
    (
        OWNER_USER_ID,
        "PROPRIETOR",
        "Owner EduSphere",
        "SEED_TEST_SCHOOL_OWNER_EMAIL",
        "eyamberigobert2017+proprietor@gmail.com",
        "Owner#2026",
    ),
    (
        VICE_PRINCIPAL_USER_ID,
        "VICE_PRINCIPAL",
        "Vice Principal Test School",
        "SEED_TEST_SCHOOL_VICE_EMAIL",
        "eyamberigobert2017+vice_principal@gmail.com",
        "Vice#2026",
    ),
    (
        PARENT_USER_ID,
        "PARENT",
        "Parent Test School",
        "SEED_TEST_SCHOOL_PARENT_EMAIL",
        "eyamberigobert2017+parent@gmail.com",
        "Parent#2026",
    ),
    (
        SCHOOL_ADMIN_USER_ID,
        "SCHOOL_ADMIN",
        "Test Admin",
        "SEED_TEST_SCHOOL_SCHOOL_ADMIN_EMAIL",
        "eyamberigobert2017+school_admin@gmail.com",
        DEFAULT_PASSWORD,
    ),
)

CLASSES = (
    ("Form 1", "1st Cycle"),
    ("FORM 2", "1st Cycle"),
    ("Upper Sixth", "2nd Cycle"),
)

# Fallback when the GCE catalogue (reference data, table gce_courses) is empty.
# Names follow the GCE Board codes.
SUBJECTS = (
    ("GCE-O-0510", "Biology", "1st Cycle"),
    ("GCE-O-0530", "English Language", "1st Cycle"),
    ("GCE-O-0545", "French", "1st Cycle"),
    ("GCE-O-0555", "Geology", "1st Cycle"),
    ("GCE-O-0560", "History", "1st Cycle"),
    ("GCE-O-0565", "Human Biology", "1st Cycle"),
    ("GCE-O-0570", "Mathematics", "1st Cycle"),
    ("GCE-O-0585", "Religious Studies", "1st Cycle"),
    ("GCE-A-0715", "Chemistry", "2nd Cycle"),
    ("GCE-A-0765", "Pure Mathematics With Mechanics", "2nd Cycle"),
    ("GCE-A-0780", "Physics", "2nd Cycle"),
)


def _env(name: str, default: str) -> str:
    return os.environ.get(name) or default


async def _school(session) -> School:
    school = await session.get(School, SCHOOL_ID)
    if school is not None:
        if school.name != SCHOOL_NAME:
            raise SystemExit(
                f"Refusing to seed: school {SCHOOL_ID} is '{school.name}', not '{SCHOOL_NAME}'."
            )
        # Details printed in the document header (address, telephone, code). Only
        # missing values and the old seed code are filled; edits made in the app stay.
        if school.code in (None, "", LEGACY_SCHOOL_CODE):
            school.code = SCHOOL_CODE
        if not school.city:
            school.city = SCHOOL_CITY
        if not school.phone:
            school.phone = SCHOOL_PHONE
        await session.flush()
        return school

    occupied = await session.scalar(
        select(School).where((School.name == SCHOOL_NAME) | (School.code == SCHOOL_CODE))
    )
    if occupied is not None:
        raise SystemExit(
            f"'{SCHOOL_NAME}' already exists as school {occupied.id}; expected id {SCHOOL_ID}."
        )

    school = School(
        id=SCHOOL_ID,
        name=SCHOOL_NAME,
        section="EN",
        city=SCHOOL_CITY,
        phone=SCHOOL_PHONE,
        status="ACTIVE",
        code=SCHOOL_CODE,
        language="EN",
        timezone="Africa/Douala",
    )
    institution_type = await session.scalar(
        select(InstitutionType).where(InstitutionType.code == "SECONDARY")
    )
    if institution_type is not None:
        school.institution_type_id = institution_type.id
    session.add(school)
    await session.flush()
    print(f"  create school {SCHOOL_ID} {SCHOOL_NAME}")
    return school


async def _user(session, user_id: int, role: str, name: str, email: str, password: str) -> User:
    user = await session.get(User, user_id)
    if user is not None and user.school_id != SCHOOL_ID:
        raise SystemExit(
            f"User {user_id} exists outside school {SCHOOL_ID}; refusing to reuse it."
        )

    other = await session.scalar(
        select(User).where(User.email == email, User.id != user_id)
    )
    if other is not None:
        raise SystemExit(
            f"Email {email} already belongs to user {other.id}; set the matching "
            "SEED_TEST_SCHOOL_*_EMAIL variable to a free address."
        )

    if user is None:
        user = User(id=user_id, school_id=SCHOOL_ID)
        session.add(user)
        print(f"  create user {user_id} {role} {email}")
    else:
        print(f"  update user {user_id} {role} {email}")

    user.user_type = "TENANT"
    user.role = role
    user.name = name
    user.email = email
    user.password_hash = hash_password(password)
    user.status = "ACTIVE"
    user.language = "EN"
    await session.flush()
    return user


async def _membership(session, user: User) -> None:
    membership = await session.scalar(
        select(InstitutionMembership).where(
            InstitutionMembership.school_id == SCHOOL_ID,
            InstitutionMembership.user_id == user.id,
        )
    )
    if membership is None:
        membership = InstitutionMembership(
            school_id=SCHOOL_ID,
            user_id=user.id,
            status="ACTIVE",
            is_primary=True,
        )
        session.add(membership)
        await session.flush()

    role_code = "PARENT_GUARDIAN" if user.role == "PARENT" else user.role
    role = await session.scalar(select(Role).where(Role.code == role_code))
    if role is None:
        return
    existing = await session.scalar(
        select(UserRole).where(
            UserRole.membership_id == membership.id,
            UserRole.role_id == role.id,
        )
    )
    if existing is None:
        session.add(UserRole(membership_id=membership.id, role_id=role.id))


async def _teacher(session, user: User) -> Teacher:
    teacher = await session.get(Teacher, TEACHER_ID)
    if teacher is not None:
        if teacher.school_id != SCHOOL_ID:
            raise SystemExit(f"Teacher {TEACHER_ID} exists outside school {SCHOOL_ID}.")
        if teacher.user_id != user.id:
            # The teacher login needs this profile, or the teacher portal finds no
            # classes ("Teacher profile not found"). Relink it to the demo teacher.
            owner = await session.scalar(select(Teacher).where(Teacher.user_id == user.id))
            if owner is not None:
                raise SystemExit(
                    f"User {user.id} is already teacher {owner.id}; expected teacher {TEACHER_ID}."
                )
            print(f"  relink teacher {TEACHER_ID} from user {teacher.user_id} to {user.email}")
            teacher.user_id = user.id
            teacher.email = user.email
            await session.flush()
        return teacher

    owner = await session.scalar(select(Teacher).where(Teacher.user_id == user.id))
    if owner is not None:
        raise SystemExit(
            f"User {user.id} is already teacher {owner.id}; expected teacher {TEACHER_ID}."
        )

    teacher = Teacher(
        id=TEACHER_ID,
        school_id=SCHOOL_ID,
        user_id=user.id,
        specialty="Mathematics",
        status="ACTIVE",
        email=user.email,
    )
    session.add(teacher)
    await session.flush()
    print(f"  create teacher {TEACHER_ID} for {user.email}")
    return teacher


async def _student(session, student_id: int, user: User) -> Student:
    student = await session.get(Student, student_id)
    if student is not None:
        if student.school_id != SCHOOL_ID:
            raise SystemExit(f"Student {student_id} exists outside school {SCHOOL_ID}.")
        return student

    owner = await session.scalar(select(Student).where(Student.user_id == user.id))
    if owner is not None:
        raise SystemExit(
            f"User {user.id} is already student {owner.id}; expected student {student_id}."
        )

    student = Student(
        id=student_id,
        school_id=SCHOOL_ID,
        user_id=user.id,
        name=user.name,
        status="ACTIVE",
    )
    session.add(student)
    await session.flush()
    print(f"  create student {student_id} for {user.email}")
    return student


async def _parent(session, user: User, students: tuple[Student, Student]) -> None:
    parent = await session.scalar(select(Parent).where(Parent.user_id == user.id))
    if parent is None:
        parent = Parent(
            school_id=SCHOOL_ID,
            user_id=user.id,
            name=user.name,
            phone=_env("SEED_TEST_SCHOOL_PARENT_PHONE", "+237600000000"),
        )
        session.add(parent)
        await session.flush()
        print(f"  create parent {parent.id} for {user.email}")

    for student in students:
        link = await session.scalar(
            select(ParentLink).where(
                ParentLink.parent_id == parent.id,
                ParentLink.student_id == student.id,
            )
        )
        if link is None:
            session.add(
                ParentLink(
                    school_id=SCHOOL_ID,
                    parent_id=parent.id,
                    student_id=student.id,
                    relationship_type="GUARDIAN",
                    verified=True,
                )
            )
            print(f"  link parent {parent.id} to student {student.id}")
    await session.flush()


async def _classes(session) -> dict[str, Class]:
    rows: dict[str, Class] = {}
    for name, cycle in CLASSES:
        row = await session.scalar(
            select(Class).where(
                Class.school_id == SCHOOL_ID,
                Class.name == name,
                Class.level == "SECONDARY",
                Class.branch_id.is_(None),
            )
        )
        if row is None:
            row = Class(
                school_id=SCHOOL_ID,
                section="EN",
                level="SECONDARY",
                name=name,
                cycle=cycle,
            )
            session.add(row)
            await session.flush()
            print(f"  create class {name}")
        rows[name] = row
    return rows


async def _stream(session) -> Stream:
    stream = await session.scalar(
        select(Stream).where(Stream.school_id == SCHOOL_ID, Stream.name == "A")
    )
    if stream is None:
        stream = Stream(school_id=SCHOOL_ID, name="A", capacity=45)
        session.add(stream)
        await session.flush()
        print("  create stream A")
    return stream


async def _subjects(session) -> None:
    """Every active GCE course as a Test School subject (code GCE-O-xxxx / GCE-A-xxxx).

    The GCE catalogue is the source of the names, so a subject created earlier
    under a wrong name is corrected; its id, marks and links stay the same.
    """
    catalogue = (
        await session.execute(
            text(
                "SELECT board_code, exam_level, name FROM gce_courses "
                "WHERE active ORDER BY exam_level DESC, board_code"
            )
        )
    ).all()
    subjects = [
        (f"GCE-{'O' if level == 'O_LEVEL' else 'A'}-{board}", name, "1st Cycle" if level == "O_LEVEL" else "2nd Cycle")
        for board, level, name in catalogue
        if level in ("O_LEVEL", "A_LEVEL")
    ] or list(SUBJECTS)
    for code, name, cycle in subjects:
        row = await session.scalar(
            select(Subject).where(Subject.school_id == SCHOOL_ID, Subject.code == code)
        )
        if row is None:
            session.add(
                Subject(school_id=SCHOOL_ID, code=code, name=name, cycle=cycle)
            )
            print(f"  create subject {code} {name}")
        elif row.name != name:
            print(f"  rename subject {code} {row.name} -> {name}")
            row.name = name
    await session.flush()


async def _enrollments(
    session,
    stream: Stream,
    classes: dict[str, Class],
    students: tuple[Student, Student],
) -> None:
    form_one = classes["Form 1"]
    for student in students:
        enrollment = await session.scalar(
            select(Enrollment).where(
                Enrollment.school_id == SCHOOL_ID,
                Enrollment.student_id == student.id,
                Enrollment.academic_year == YEAR,
            )
        )
        if enrollment is None:
            session.add(
                Enrollment(
                    school_id=SCHOOL_ID,
                    academic_year=YEAR,
                    student_id=student.id,
                    class_id=form_one.id,
                    stream_id=stream.id,
                    cycle=form_one.cycle or "1st Cycle",
                    track="GENERAL",
                    status="ACTIVE",
                )
            )
            print(f"  create enrollment {student.id} Form 1 / A / {YEAR}")
    await session.flush()


async def _subscription(session) -> None:
    """The same Legacy Active plan the subscription migration gave existing schools,
    so the Subscription page shows a plan. An existing subscription is left alone."""
    from datetime import datetime, timedelta, timezone

    from app.db.models.subscriptions import SubscriptionPlan, TenantSubscription

    if await session.scalar(select(TenantSubscription).where(TenantSubscription.school_id == SCHOOL_ID)):
        return
    plan = await session.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == "LEGACY_ACTIVE"))
    if plan is None:
        print("  skip subscription: plan LEGACY_ACTIVE is missing (apply the reference seed)")
        return
    now = datetime.now(timezone.utc)
    session.add(
        TenantSubscription(
            school_id=SCHOOL_ID,
            plan_id=plan.id,
            status="ACTIVE",
            starts_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=plan.duration_days or 3650),
        )
    )
    await session.flush()
    print("  create subscription LEGACY_ACTIVE")


async def _advance_sequences(session) -> None:
    for table in ("schools", "users", "teachers", "students"):
        await session.execute(
            text(
                f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                f"(SELECT COALESCE(MAX(id), 1) FROM {table}))"
            )
        )


async def main() -> None:
    async with AsyncSessionLocal() as session:
        await _school(session)

        users: dict[int, User] = {}
        for user_id, role, name, env_name, default_email, default_password in USERS:
            email = _env(env_name, default_email)
            password_env = env_name.replace("_EMAIL", "_PASSWORD")
            password = _env(password_env, default_password)
            users[user_id] = await _user(session, user_id, role, name, email, password)

        for user in users.values():
            await _membership(session, user)

        await _teacher(session, users[TEACHER_USER_ID])
        first = await _student(session, FIRST_STUDENT_ID, users[FIRST_STUDENT_USER_ID])
        second = await _student(session, SECOND_STUDENT_ID, users[SECOND_STUDENT_USER_ID])
        await _parent(session, users[PARENT_USER_ID], (first, second))

        classes = await _classes(session)
        stream = await _stream(session)
        await _subjects(session)
        await _enrollments(session, stream, classes, (first, second))
        await _subscription(session)
        await _advance_sequences(session)

        await session.commit()

    print(f"Test School {SCHOOL_ID} base data ready.")
    print("  demo logins: " + ", ".join(email for _, _, _, _, email, _ in USERS))
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
