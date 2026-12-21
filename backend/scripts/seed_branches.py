"""A second campus for Test School and its branch administrator.

    Branch            Bonaberi (code BON), Douala
    Class             Form 1 at Bonaberi, stream A, classroom "Bonaberi Form 1 A", 2026-2027
    Teaching          teacher 726 teaches Mathematics there too (teachers work across
                      branches when assigned in each; decision 4)
    Branch admin      eyamberigobert2017+branch_admin@gmail.com / Branch#2026: a school
                      administrator limited to Bonaberi

The main campus is every class without a branch, so the existing demo data is untouched.
No student is enrolled at Bonaberi, so the documented counts and fees stay the same; the
branch admin therefore sees the Bonaberi class and no main-campus students.

Idempotent. Run inside the api container from /app:

    python -m scripts.seed_branches
"""

from __future__ import annotations

import asyncio
import os

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.core.security import hash_password
from app.db.models.academic_structure import Class, Classroom, Stream, StreamAssignment, Subject
from app.db.models.identity import School, User
from app.db.models.numbering import SchoolBranch, UserBranchScope
from app.db.models.teachers import TeacherAssignment
from scripts import seed_test_school_base as base

SCHOOL_ID = 5
YEAR = "2026-2027"
TEACHER_ID = 726
EMAIL = os.environ.get("SEED_TEST_SCHOOL_BRANCH_ADMIN_EMAIL") or "eyamberigobert2017+branch_admin@gmail.com"
PASSWORD = os.environ.get("SEED_TEST_SCHOOL_BRANCH_ADMIN_PASSWORD") or "Branch#2026"


async def main() -> None:
    notes: list[str] = []
    async with AsyncSessionLocal() as session:
        school = await session.get(School, SCHOOL_ID)
        if school is None or school.name != "Test School":
            raise SystemExit("Refusing to seed: school 5 is not Test School.")
        branch = await session.scalar(select(SchoolBranch).where(
            SchoolBranch.school_id == SCHOOL_ID, SchoolBranch.code == "BON"))
        if branch is None:
            branch = SchoolBranch(school_id=SCHOOL_ID, name="Bonaberi", code="BON", city="Douala", is_active=True)
            session.add(branch)
            await session.flush()
            notes.append("branch Bonaberi")

        main_form_one = await session.scalar(select(Class).where(
            Class.school_id == SCHOOL_ID, Class.name == "Form 1", Class.branch_id.is_(None)))
        klass = await session.scalar(select(Class).where(
            Class.school_id == SCHOOL_ID, Class.name == "Form 1", Class.branch_id == branch.id))
        if klass is None:
            klass = Class(school_id=SCHOOL_ID, section=main_form_one.section if main_form_one else "EN",
                          level=main_form_one.level if main_form_one else "SECONDARY", name="Form 1",
                          cycle=main_form_one.cycle if main_form_one else "1st Cycle", branch_id=branch.id)
            session.add(klass)
            await session.flush()
            notes.append("class Form 1 at Bonaberi")
        room = await session.scalar(select(Classroom).where(
            Classroom.school_id == SCHOOL_ID, Classroom.name == "Bonaberi Form 1 A"))
        if room is None:
            room = Classroom(school_id=SCHOOL_ID, name="Bonaberi Form 1 A", capacity=40, block="Bonaberi", branch_id=branch.id)
            session.add(room)
            await session.flush()
        stream = await session.scalar(select(Stream).where(Stream.school_id == SCHOOL_ID, Stream.name == "A"))
        if not await session.scalar(select(StreamAssignment.id).where(
                StreamAssignment.school_id == SCHOOL_ID, StreamAssignment.academic_year == YEAR,
                StreamAssignment.class_id == klass.id, StreamAssignment.stream_id == stream.id)):
            session.add(StreamAssignment(school_id=SCHOOL_ID, academic_year=YEAR, class_id=klass.id,
                                         stream_id=stream.id, classroom_id=room.id))
        maths = await session.scalar(select(Subject).where(Subject.school_id == SCHOOL_ID, Subject.code == "GCE-O-0570"))
        if not await session.scalar(select(TeacherAssignment.id).where(
                TeacherAssignment.school_id == SCHOOL_ID, TeacherAssignment.academic_year == YEAR,
                TeacherAssignment.teacher_id == TEACHER_ID, TeacherAssignment.class_id == klass.id,
                TeacherAssignment.stream_id == stream.id, TeacherAssignment.subject_id == maths.id)):
            session.add(TeacherAssignment(school_id=SCHOOL_ID, academic_year=YEAR, teacher_id=TEACHER_ID,
                                          class_id=klass.id, stream_id=stream.id, subject_id=maths.id))
            notes.append("teacher 726 teaches Mathematics at Bonaberi")

        user = await session.scalar(select(User).where(User.email == EMAIL))
        if user is not None and user.school_id != SCHOOL_ID:
            raise SystemExit(f"{EMAIL} belongs to another school; set SEED_TEST_SCHOOL_BRANCH_ADMIN_EMAIL.")
        if user is None:
            user = User(school_id=SCHOOL_ID, email=EMAIL)
            session.add(user)
            notes.append("branch administrator")
        user.user_type = "TENANT"
        user.role = "SCHOOL_ADMIN"
        user.name = "Bonaberi Branch Admin"
        user.password_hash = hash_password(PASSWORD)
        user.status = "ACTIVE"
        user.language = "EN"
        await session.flush()
        await base._membership(session, user)
        if not await session.scalar(select(UserBranchScope.id).where(
                UserBranchScope.user_id == user.id, UserBranchScope.branch_id == branch.id)):
            session.add(UserBranchScope(school_id=SCHOOL_ID, user_id=user.id, branch_id=branch.id))
        await session.commit()
    print("Test School branches:", ", ".join(notes) if notes else "already up to date")


async def _run() -> None:
    try:
        await main()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
