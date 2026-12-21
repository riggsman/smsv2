"""Courses, prerequisites and course offerings (v3 §12-15). Mounted under /api/v1/academic.

Offering lifecycle: DRAFT -> PUBLISHED -> ACTIVE -> COMPLETED, or CANCELLED. An offering needs
exactly one active PRIMARY lecturer to become ACTIVE (a second active PRIMARY is refused by a
partial unique index). Registration (/university/course-enrollments) checks the offering is open,
capacity, prerequisites and the semester credit limit, and lists every failed rule.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.academics import Assessment, Grade
from app.db.models.access import InstitutionSetting
from app.db.models.attendance import UniversityCourseEnrollment
from app.db.models.courses import Course, CourseOffering, CoursePrerequisite, OfferingTeacher
from app.db.models.identity import Teacher
from app.modules.audit.service import record_academic_audit

router = APIRouter()
MANAGERS = {"SCHOOL_ADMIN", "PRINCIPAL", "INSTITUTION_ADMIN", "REGISTRAR", "SUPER_ADMIN"}
VIEWERS = MANAGERS | {"HEAD_OF_DEPARTMENT", "FACULTY_DEAN", "EXAMINATION_OFFICER", "ACADEMIC_BOARD_SENATE", "LECTURER", "TEACHER"}
TRANSITIONS = {
    "DRAFT": {"PUBLISHED", "CANCELLED"},
    "PUBLISHED": {"ACTIVE", "DRAFT", "CANCELLED"},
    "ACTIVE": {"COMPLETED", "CANCELLED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}
OPEN_FOR_REGISTRATION = ("PUBLISHED", "ACTIVE")
CREDIT_SETTING = "max_credits_per_semester"
DEFAULT_MAX_CREDITS = 30
PASS_MARK = 10.0


class CourseBody(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    title: str = Field(..., min_length=2, max_length=150)
    credit_value: int = Field(3, ge=0, le=60)
    department: Optional[str] = Field(None, max_length=80)
    subject_id: Optional[int] = None


class PrerequisiteBody(BaseModel):
    requires_course_id: int


class OfferingBody(BaseModel):
    course_id: int
    academic_year: str = Field(..., pattern=r"^\d{4}-\d{4}$")
    semester: Literal["1", "2"]
    class_id: int
    stream_id: int
    capacity: int = Field(30, ge=1, le=2000)
    code: Optional[str] = Field(None, max_length=40)


class TransitionBody(BaseModel):
    status: Literal["DRAFT", "PUBLISHED", "ACTIVE", "COMPLETED", "CANCELLED"]
    reason: Optional[str] = Field(None, max_length=300)


class TeacherBody(BaseModel):
    teacher_id: int
    role: Literal["PRIMARY", "ASSISTANT", "SUPPORTING"] = "PRIMARY"


class EndTeacherBody(BaseModel):
    reason: str = Field(..., min_length=3, max_length=300)
    replacement_teacher_id: Optional[int] = None


def _require(current_user: dict, roles: set[str]) -> None:
    if current_user.get("role") not in roles:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


def _course(c: Course) -> dict:
    return {"id": c.id, "code": c.code, "title": c.title, "credit_value": c.credit_value,
            "department": c.department, "subject_id": c.legacy_subject_id, "status": c.status}


async def _offering_payload(db: AsyncSession, o: CourseOffering) -> dict:
    course = await db.get(Course, o.course_id)
    teachers = (await db.scalars(select(OfferingTeacher).where(OfferingTeacher.offering_id == o.id)
                                 .order_by(OfferingTeacher.started_at))).all()
    registered = await _registered(db, o)
    return {
        "id": o.id, "code": o.code, "course_id": o.course_id, "course_code": course.code if course else None,
        "course_title": course.title if course else None, "credits": course.credit_value if course else None,
        "subject_id": o.subject_id, "academic_year": o.academic_year, "semester": o.semester,
        "class_id": o.class_id, "stream_id": o.stream_id, "capacity": o.capacity, "registered": registered,
        "status": o.status,
        "teachers": [{"id": t.id, "teacher_id": t.teacher_id, "role": t.role, "status": t.status,
                      "started_at": t.started_at.isoformat() if t.started_at else None,
                      "ended_at": t.ended_at.isoformat() if t.ended_at else None, "end_reason": t.end_reason}
                     for t in teachers],
    }


async def _keys(db: AsyncSession, subject_id: int) -> set[str]:
    subject = await db.get(Subject, subject_id)
    keys = {str(subject_id)}
    if subject and subject.code:
        keys.add(subject.code)
    return keys


async def _registered(db: AsyncSession, o: CourseOffering) -> int:
    return await db.scalar(select(func.count(UniversityCourseEnrollment.id)).where(
        UniversityCourseEnrollment.school_id == o.school_id, UniversityCourseEnrollment.academic_year == o.academic_year,
        UniversityCourseEnrollment.term == int(o.semester), UniversityCourseEnrollment.status == "ACTIVE",
        UniversityCourseEnrollment.course_id.in_(await _keys(db, o.subject_id)),
    )) or 0


async def _load_offering(db: AsyncSession, school_id: int, offering_id: int) -> CourseOffering:
    o = await db.get(CourseOffering, offering_id)
    if o is None or o.school_id != school_id:
        raise HTTPException(status_code=404, detail="Offering not found")
    return o


# ------------------------------------------------------------------ courses and prerequisites

@router.get("/courses", tags=["Courses"])
async def list_courses(db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                       tenant: dict = Depends(get_tenant_context)):
    _require(current_user, VIEWERS | {"STUDENT"})
    rows = (await db.scalars(select(Course).where(Course.school_id == tenant["school_id"]).order_by(Course.code))).all()
    out = []
    for c in rows:
        item = _course(c)
        item["prerequisites"] = list((await db.scalars(select(CoursePrerequisite.requires_course_id).where(
            CoursePrerequisite.course_id == c.id))).all())
        out.append(item)
    return out


@router.post("/courses", status_code=201, tags=["Courses"])
async def create_course(body: CourseBody, db: AsyncSession = Depends(get_db),
                        current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    """A course of the catalogue; it is taught through offerings. Course codes are unique per school."""
    _require(current_user, MANAGERS)
    school_id = tenant["school_id"]
    code = body.code.strip().upper()
    if await db.scalar(select(Course.id).where(Course.school_id == school_id, func.upper(Course.code) == code)):
        raise HTTPException(status_code=409, detail="A course with this code already exists")
    subject_id = body.subject_id
    if subject_id is None:
        subject = await db.scalar(select(Subject).where(Subject.school_id == school_id, func.upper(Subject.code) == code))
        if subject is None:
            subject = Subject(school_id=school_id, name=body.title, code=code, credits=body.credit_value or 1)
            db.add(subject)
            await db.flush()
        subject_id = subject.id
    course = Course(school_id=school_id, code=code, title=body.title, credit_value=body.credit_value,
                    department=body.department, legacy_subject_id=subject_id)
    db.add(course)
    await db.commit()
    await db.refresh(course)
    return _course(course)


async def _creates_cycle(db: AsyncSession, course_id: int, requires_id: int) -> bool:
    """Would course -> requires close a loop (requires already depends on course)?"""
    seen, stack = set(), [requires_id]
    while stack:
        current = stack.pop()
        if current == course_id:
            return True
        if current in seen:
            continue
        seen.add(current)
        stack.extend((await db.scalars(select(CoursePrerequisite.requires_course_id).where(
            CoursePrerequisite.course_id == current))).all())
    return False


@router.post("/courses/{course_id}/prerequisites", status_code=201, tags=["Courses"])
async def add_prerequisite(course_id: int, body: PrerequisiteBody, db: AsyncSession = Depends(get_db),
                           current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    _require(current_user, MANAGERS)
    school_id = tenant["school_id"]
    course, required = await db.get(Course, course_id), await db.get(Course, body.requires_course_id)
    if not course or not required or course.school_id != school_id or required.school_id != school_id:
        raise HTTPException(status_code=404, detail="Course not found")
    if course.id == required.id or await _creates_cycle(db, course.id, required.id):
        raise HTTPException(status_code=422, detail="This prerequisite would create a circular chain")
    if await db.scalar(select(CoursePrerequisite.id).where(
            CoursePrerequisite.course_id == course.id, CoursePrerequisite.requires_course_id == required.id)):
        raise HTTPException(status_code=409, detail="Already a prerequisite")
    db.add(CoursePrerequisite(school_id=school_id, course_id=course.id, requires_course_id=required.id))
    await db.commit()
    return {"course_id": course.id, "requires_course_id": required.id}


@router.delete("/courses/{course_id}/prerequisites/{requires_course_id}", status_code=204, tags=["Courses"])
async def remove_prerequisite(course_id: int, requires_course_id: int, db: AsyncSession = Depends(get_db),
                              current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    _require(current_user, MANAGERS)
    row = await db.scalar(select(CoursePrerequisite).where(
        CoursePrerequisite.school_id == tenant["school_id"], CoursePrerequisite.course_id == course_id,
        CoursePrerequisite.requires_course_id == requires_course_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Prerequisite not found")
    await db.delete(row)
    await db.commit()


# ------------------------------------------------------------------ offerings

@router.get("/offerings", tags=["Courses"])
async def list_offerings(academic_year: Optional[str] = None, semester: Optional[str] = None, status: Optional[str] = None,
                         mine: bool = False, db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                         tenant: dict = Depends(get_tenant_context)):
    """mine=true: only the offerings the caller currently teaches."""
    _require(current_user, VIEWERS | {"STUDENT"})
    stmt = select(CourseOffering).where(CourseOffering.school_id == tenant["school_id"])
    if mine:
        stmt = stmt.where(CourseOffering.id.in_(
            select(OfferingTeacher.offering_id).join(Teacher, Teacher.id == OfferingTeacher.teacher_id).where(
                Teacher.user_id == int(current_user["user_id"]), OfferingTeacher.status == "ACTIVE")))
    if academic_year:
        stmt = stmt.where(CourseOffering.academic_year == academic_year)
    if semester:
        stmt = stmt.where(CourseOffering.semester == semester)
    if status:
        stmt = stmt.where(CourseOffering.status == status.upper())
    if current_user.get("role") == "STUDENT":
        stmt = stmt.where(CourseOffering.status.in_(OPEN_FOR_REGISTRATION + ("COMPLETED",)))
    rows = (await db.scalars(stmt.order_by(CourseOffering.academic_year, CourseOffering.semester, CourseOffering.code))).all()
    return [await _offering_payload(db, o) for o in rows]


@router.post("/offerings", status_code=201, tags=["Courses"])
async def create_offering(body: OfferingBody, db: AsyncSession = Depends(get_db),
                          current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    """Offer a course for a year, semester and group. Starts as DRAFT, without a lecturer."""
    _require(current_user, MANAGERS)
    school_id = tenant["school_id"]
    course = await db.get(Course, body.course_id)
    if course is None or course.school_id != school_id:
        raise HTTPException(status_code=404, detail="Course not found")
    klass, stream = await db.get(Class, body.class_id), await db.get(Stream, body.stream_id)
    if not klass or not stream or klass.school_id != school_id or stream.school_id != school_id:
        raise HTTPException(status_code=422, detail="Choose a group (class and stream) of this school")
    code = (body.code or f"{course.code}-{body.academic_year[:4]}-S{body.semester}").upper()
    offering = CourseOffering(school_id=school_id, course_id=course.id, subject_id=course.legacy_subject_id,
                              class_id=klass.id, stream_id=stream.id, code=code, academic_year=body.academic_year,
                              semester=body.semester, capacity=body.capacity, status="DRAFT", lifecycle_stage="DRAFT")
    db.add(offering)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="This course is already offered to this group in this semester")
    await db.refresh(offering)
    return await _offering_payload(db, offering)


@router.post("/offerings/{offering_id}/transition", tags=["Courses"])
async def transition_offering(offering_id: int, body: TransitionBody, db: AsyncSession = Depends(get_db),
                              current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    _require(current_user, MANAGERS)
    o = await _load_offering(db, tenant["school_id"], offering_id)
    if body.status not in TRANSITIONS.get(o.status, set()):
        raise HTTPException(status_code=409, detail=f"A {o.status.lower()} offering cannot become {body.status.lower()}")
    if body.status == "ACTIVE" and o.primary_teacher_required:
        primaries = await db.scalar(select(func.count(OfferingTeacher.id)).where(
            OfferingTeacher.offering_id == o.id, OfferingTeacher.role == "PRIMARY", OfferingTeacher.status == "ACTIVE"))
        if primaries != 1:
            raise HTTPException(status_code=409, detail="An offering needs exactly one active primary lecturer to start")
    if body.status == "CANCELLED" and await _registered(db, o) and not (body.reason or "").strip():
        raise HTTPException(status_code=422, detail="Students are registered: give a reason for cancelling")
    previous = o.status
    o.status = o.lifecycle_stage = body.status
    record_academic_audit(db, school_id=o.school_id, user_id=int(current_user["user_id"]), action="OFFERING_STATUS",
                          entity="course_offering", entity_id=o.code, academic_year=o.academic_year,
                          old_value={"status": previous}, new_value={"status": body.status, "reason": body.reason})
    await db.commit()
    await db.refresh(o)
    return await _offering_payload(db, o)


@router.post("/offerings/{offering_id}/teachers", status_code=201, tags=["Courses"])
async def assign_teacher(offering_id: int, body: TeacherBody, db: AsyncSession = Depends(get_db),
                         current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    _require(current_user, MANAGERS)
    school_id = tenant["school_id"]
    o = await _load_offering(db, school_id, offering_id)
    if o.status in ("COMPLETED", "CANCELLED"):
        raise HTTPException(status_code=409, detail="This offering is closed")
    teacher = await db.get(Teacher, body.teacher_id)
    if teacher is None or teacher.school_id != school_id:
        raise HTTPException(status_code=404, detail="Lecturer not found")
    if await db.scalar(select(OfferingTeacher.id).where(
            OfferingTeacher.offering_id == o.id, OfferingTeacher.teacher_id == teacher.id, OfferingTeacher.status == "ACTIVE")):
        raise HTTPException(status_code=409, detail="This lecturer is already on the offering")
    row = OfferingTeacher(school_id=school_id, offering_id=o.id, teacher_id=teacher.id, role=body.role, status="ACTIVE")
    db.add(row)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="The offering already has an active primary lecturer; replace them instead")
    record_academic_audit(db, school_id=school_id, user_id=int(current_user["user_id"]), action="OFFERING_TEACHER_ADD",
                          entity="course_offering", entity_id=o.code, academic_year=o.academic_year,
                          new_value={"teacher_id": teacher.id, "role": body.role})
    await db.commit()
    return await _offering_payload(db, o)


@router.post("/offering-teachers/{assignment_id}/end", tags=["Courses"])
async def end_teacher(assignment_id: int, body: EndTeacherBody, db: AsyncSession = Depends(get_db),
                      current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    """End a lecturer's assignment (kept as history); with replacement_teacher_id the new lecturer
    takes the same role in the same transaction."""
    _require(current_user, MANAGERS)
    school_id = tenant["school_id"]
    row = await db.get(OfferingTeacher, assignment_id)
    if row is None or row.school_id != school_id or row.status != "ACTIVE":
        raise HTTPException(status_code=404, detail="Active assignment not found")
    o = await _load_offering(db, school_id, row.offering_id)
    if body.replacement_teacher_id is None and row.role == "PRIMARY" and o.status == "ACTIVE" and o.primary_teacher_required:
        raise HTTPException(status_code=409, detail="An active offering needs its primary lecturer: give a replacement")
    row.status, row.ended_at, row.end_reason = "ENDED", datetime.now(timezone.utc), body.reason
    await db.flush()
    if body.replacement_teacher_id is not None:
        teacher = await db.get(Teacher, body.replacement_teacher_id)
        if teacher is None or teacher.school_id != school_id:
            raise HTTPException(status_code=404, detail="Replacement lecturer not found")
        db.add(OfferingTeacher(school_id=school_id, offering_id=o.id, teacher_id=teacher.id, role=row.role, status="ACTIVE"))
    record_academic_audit(db, school_id=school_id, user_id=int(current_user["user_id"]), action="OFFERING_TEACHER_END",
                          entity="course_offering", entity_id=o.code, academic_year=o.academic_year,
                          old_value={"teacher_id": row.teacher_id, "role": row.role},
                          new_value={"reason": body.reason, "replacement_teacher_id": body.replacement_teacher_id})
    await db.commit()
    return await _offering_payload(db, o)


# ------------------------------------------------------------------ registration rules

async def _passed(db: AsyncSession, school_id: int, student_id: int, subject_id: int, before: tuple[str, int]) -> bool:
    """Passed = published, approved marks for the subject in an earlier period averaging 10/20 or more."""
    from app.modules.performance.service import weighted_average_20, weighted_components

    rows = (await db.execute(select(Grade, Assessment).join(Assessment, Assessment.id == Grade.assessment_id).where(
        Grade.school_id == school_id, Grade.student_id == student_id, Grade.approval_status == "APPROVED",
        Assessment.subject_id == subject_id, Assessment.published_at.is_not(None)))).all()
    periods: dict[tuple[str, int], list] = {}
    for grade, assessment in rows:
        if (assessment.academic_year, assessment.term) < before:
            periods.setdefault((assessment.academic_year, assessment.term), []).append((grade, assessment))
    return any((weighted_average_20(weighted_components(pairs)) or 0) >= PASS_MARK for pairs in periods.values())


async def registration_problems(db: AsyncSession, school_id: int, student_id: int, course_key: str,
                                academic_year: str, term: int) -> Optional[list[dict]]:
    """None when the course has no offering this semester (registration works as before).
    Otherwise every rule the registration breaks: closed, full, prerequisite, credit limit."""
    subject = await db.scalar(select(Subject).where(Subject.school_id == school_id, Subject.code == course_key))
    if subject is None and course_key.isdigit():
        subject = await db.get(Subject, int(course_key))
    if subject is None or subject.school_id != school_id:
        return None
    offerings = (await db.scalars(select(CourseOffering).where(
        CourseOffering.school_id == school_id, CourseOffering.subject_id == subject.id,
        CourseOffering.academic_year == academic_year, CourseOffering.semester == str(term)))).all()
    if not offerings:
        return None
    problems: list[dict] = []
    open_ones = [o for o in offerings if o.status in OPEN_FOR_REGISTRATION]
    if not open_ones:
        problems.append({"rule": "WINDOW", "message": "Registration for this course is not open"})
    else:
        seats_left = False
        for o in open_ones:
            if await _registered(db, o) < o.capacity:
                seats_left = True
                break
        if not seats_left:
            problems.append({"rule": "CAPACITY", "message": "The course is full"})
    course = await db.scalar(select(Course).where(Course.school_id == school_id, Course.legacy_subject_id == subject.id))
    if course is not None:
        for requires_id in (await db.scalars(select(CoursePrerequisite.requires_course_id).where(
                CoursePrerequisite.course_id == course.id))).all():
            required = await db.get(Course, requires_id)
            if required and required.legacy_subject_id and not await _passed(
                    db, school_id, student_id, required.legacy_subject_id, (academic_year, term)):
                problems.append({"rule": "PREREQUISITE", "message": f"Pass {required.code} {required.title} first",
                                 "course": required.code})
    limit_raw = await db.scalar(select(InstitutionSetting.value).where(
        InstitutionSetting.school_id == school_id, InstitutionSetting.key == CREDIT_SETTING))
    limit = int(limit_raw) if (limit_raw or "").strip().isdigit() else DEFAULT_MAX_CREDITS
    current = (await db.scalars(select(UniversityCourseEnrollment.course_id).where(
        UniversityCourseEnrollment.school_id == school_id, UniversityCourseEnrollment.student_id == student_id,
        UniversityCourseEnrollment.academic_year == academic_year, UniversityCourseEnrollment.term == term,
        UniversityCourseEnrollment.status == "ACTIVE"))).all()
    credits = 0
    for key in current:
        other = await db.scalar(select(Subject).where(Subject.school_id == school_id, Subject.code == key))
        if other is None and str(key).isdigit():
            other = await db.get(Subject, int(key))
        credits += (other.credits if other else 0) or 0
    if credits + (subject.credits or 0) > limit:
        problems.append({"rule": "CREDIT_LIMIT", "message": f"This would take you to {credits + (subject.credits or 0)} credits; the limit is {limit}"})
    return problems
