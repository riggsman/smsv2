"""Student assignments for Test School, 2026-2027, term 2 (term 1 is locked).

    Form 1 · Mathematics   "Fractions and decimals"   RETURNED, student 626 handed in two
                           versions and scored 8/10 ("Good method; check your signs").
                           The CA mark (16/20) is approved and published, so term 2's
                           report card shows a CA column for Mathematics (decision 5).
    Form 1 · Mathematics   "Geometry: angles"          PUBLISHED, due next week, not handed in.
    Upper Sixth · Physics  "Kinematics problem set"    PUBLISHED, due next week (student 1016).

Run after seed_academic_year (it needs the teaching assignments and enrolments) and before
seed_report_cards (which recomputes the cards). Idempotent. Run inside the api container:

    python -m scripts.seed_assignments
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.academics import Assessment, Grade
from app.db.models.assignments import Assignment, AssignmentGrade, AssignmentSubmission
from app.db.models.identity import School
from app.modules.assignments.router import sync_continuous_assessment

SCHOOL_ID = 5
YEAR = "2026-2027"
TERM = 2
TEACHER_ID = 726
PRINCIPAL_USER_ID = 3490
FIRST, SECOND = 626, 1016


def at(day: int, month: int, year: int, hour: int = 8) -> datetime:
    return datetime(year, month, day, hour, 0, tzinfo=timezone.utc)


async def main() -> None:
    notes: list[str] = []
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as session:
        school = await session.get(School, SCHOOL_ID)
        if school is None or school.name != "Test School":
            raise SystemExit("Refusing to seed: school 5 is not Test School.")
        classes = {c.name: c for c in (await session.scalars(select(Class).where(Class.school_id == SCHOOL_ID, Class.branch_id.is_(None)))).all()}
        stream = await session.scalar(select(Stream).where(Stream.school_id == SCHOOL_ID, Stream.name == "A"))
        subjects = {s.code: s for s in (await session.scalars(select(Subject).where(Subject.school_id == SCHOOL_ID))).all()}
        maths, physics = subjects["GCE-O-0570"], subjects["GCE-A-0780"]
        plan = (
            ("Fractions and decimals", classes["Form 1"], maths, at(18, 1, 2027), "RETURNED"),
            ("Geometry: angles", classes["Form 1"], maths, now + timedelta(days=7), "PUBLISHED"),
            ("Kinematics problem set", classes["Upper Sixth"], physics, now + timedelta(days=7), "PUBLISHED"),
        )
        created: dict[str, Assignment] = {}
        for title, klass, subject, due, status in plan:
            item = await session.scalar(select(Assignment).where(
                Assignment.school_id == SCHOOL_ID, Assignment.academic_year == YEAR, Assignment.title == title))
            if item is None:
                item = Assignment(
                    school_id=SCHOOL_ID, academic_year=YEAR, term=TERM, class_id=klass.id, stream_id=stream.id,
                    subject_id=subject.id, teacher_id=TEACHER_ID, title=title,
                    instructions="Answer every question. Show your working.", due_at=due, max_mark=10,
                    allow_late=False, allow_resubmission=True, counts_in_report=True, status=status,
                    published_at=at(11, 1, 2027),
                    closed_at=at(19, 1, 2027) if status == "RETURNED" else None,
                    returned_at=at(25, 1, 2027) if status == "RETURNED" else None,
                )
                session.add(item)
                await session.flush()
                notes.append(f"{title} ({status.lower()})")
            created[title] = item

        returned = created["Fractions and decimals"]
        if not (await session.scalars(select(AssignmentSubmission).where(AssignmentSubmission.assignment_id == returned.id))).first():
            session.add(AssignmentSubmission(assignment_id=returned.id, student_id=FIRST, version=1,
                                             text="1/2 + 1/4 = 2/6", submitted_at=at(14, 1, 2027, 17)))
            session.add(AssignmentSubmission(assignment_id=returned.id, student_id=FIRST, version=2,
                                             text="1/2 + 1/4 = 3/4", submitted_at=at(16, 1, 2027, 18)))
        grade = await session.scalar(select(AssignmentGrade).where(
            AssignmentGrade.assignment_id == returned.id, AssignmentGrade.student_id == FIRST))
        if grade is None:
            session.add(AssignmentGrade(assignment_id=returned.id, student_id=FIRST, mark=8,
                                        comment="Good method; check your signs.", graded_by=TEACHER_ID))
        await session.flush()

        # CA mark from the returned assignment, approved by the principal and published.
        outcome = await sync_continuous_assessment(session, returned, PRINCIPAL_USER_ID)
        if outcome.get("assessment_id"):
            assessment = await session.get(Assessment, outcome["assessment_id"])
            for row in (await session.scalars(select(Grade).where(Grade.assessment_id == assessment.id))).all():
                if row.approval_status != "APPROVED":
                    row.approval_status = "APPROVED"
                    row.approved_by = PRINCIPAL_USER_ID
                    row.approved_at = at(26, 1, 2027)
            if assessment.published_at is None:
                assessment.published_at = at(26, 1, 2027)
                notes.append("Mathematics term-2 CA mark approved")
        await session.commit()
    print("Test School assignments:", ", ".join(notes) if notes else "already up to date")


async def _run() -> None:
    try:
        await main()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
