"""University course enrollment and personalized timetable (SRS v1.2).

New endpoints only — no existing routes modified.
- University students enroll in courses before they appear on their timetable
- Personalized timetable: students see enrolled courses; teachers see assigned subjects
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from typing import List, Optional
from datetime import datetime, timezone

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.core.tenant import get_tenant_context
from app.db.models.identity import User, Student, Teacher
from app.db.models.attendance import UniversityCourseEnrollment, Timetable
from app.db.models.academic_structure import Stream, Class
from app.db.models.teachers import TeacherAssignment
from app.modules.subscriptions.guards import require_downloads_allowed
from app.schemas.university import (
    UniversityCourseEnrollmentCreateRequest,
    UniversityCourseEnrollmentUpdateRequest,
    UniversityCourseEnrollmentDropRequest,
    UniversityCourseEnrollmentResponse,
)

router = APIRouter()


# ============================================================
# UNIVERSITY COURSE ENROLLMENTS
# ============================================================

@router.post("/course-enrollments", response_model=UniversityCourseEnrollmentResponse, status_code=201, tags=["University"])
async def enroll_course(
    payload: UniversityCourseEnrollmentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Enroll a student in a university course (FR-12.1).
    Role: STUDENT | SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("STUDENT", "SCHOOL_ADMIN", "PRINCIPAL", "SUPER_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    # Students can only enroll themselves
    if current_user["role"] == "STUDENT":
        student = await db.execute(
            select(Student).where(and_(
                Student.user_id == user_id,
                Student.school_id == school_id,
            ))
        )
        student_obj = student.scalar_one_or_none()
        if not student_obj:
            raise HTTPException(status_code=403, detail="Can only enroll yourself")
        student_id = student_obj.id
    else:
        if payload.student_id is None:
            raise HTTPException(status_code=422, detail="student_id is required")
        student = await db.get(Student, payload.student_id)
        if not student or student.school_id != school_id:
            raise HTTPException(status_code=404, detail="Student not found in your school")
        student_id = student.id

    existing = await db.scalar(
        select(UniversityCourseEnrollment).where(
            and_(
                UniversityCourseEnrollment.school_id == school_id,
                UniversityCourseEnrollment.student_id == student_id,
                UniversityCourseEnrollment.course_id == payload.course_id,
                UniversityCourseEnrollment.academic_year == payload.academic_year,
                UniversityCourseEnrollment.term == payload.term,
            )
        )
    )
    if existing is not None and existing.status == "ACTIVE":
        raise HTTPException(status_code=409, detail="Already enrolled in this course")
    if payload.status == "ACTIVE":
        from app.modules.offerings.router import registration_problems

        problems = await registration_problems(db, school_id, student_id, str(payload.course_id),
                                               payload.academic_year, payload.term)
        if problems:
            raise HTTPException(status_code=422, detail={
                "code": "REGISTRATION_RULES",
                "message": "; ".join(p["message"] for p in problems),
                "details": {"failed_rules": problems},
            })
    if existing is not None:
        existing.status = "ACTIVE"
        await db.commit()
        await db.refresh(existing)
        return existing

    enrollment = UniversityCourseEnrollment(
        school_id=school_id,
        student_id=student_id,
        course_id=payload.course_id,
        academic_year=payload.academic_year,
        term=payload.term,
        status=payload.status,
    )
    db.add(enrollment)
    await db.commit()
    await db.refresh(enrollment)
    return enrollment


@router.get("/course-catalog", tags=["University"])
async def course_catalog(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: str = Query(...),
    term: int = Query(..., ge=1, le=2),
):
    """Courses a university student can register for, with their current registration."""
    if current_user.get("role") != "STUDENT":
        raise HTTPException(status_code=403, detail="Course registration is for students")
    from app.modules.academic_calendar.service import get_institution_type_code
    from app.modules.timetable.visibility import is_university
    school_id = tenant["school_id"]
    if not is_university(await get_institution_type_code(db, school_id)):
        raise HTTPException(status_code=403, detail="Course registration is for university institutions")
    student = await db.scalar(select(Student).where(Student.user_id == current_user["user_id"], Student.school_id == school_id))
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")
    from app.db.models.academic_structure import Subject
    subjects = (await db.scalars(select(Subject).where(Subject.school_id == school_id).order_by(Subject.name))).all()
    registrations = (await db.scalars(select(UniversityCourseEnrollment).where(
        UniversityCourseEnrollment.school_id == school_id,
        UniversityCourseEnrollment.student_id == student.id,
        UniversityCourseEnrollment.academic_year == academic_year,
        UniversityCourseEnrollment.term == term,
    ))).all()
    by_course = {row.course_id: row for row in registrations}
    catalog = []
    for subject in subjects:
        code = subject.code or str(subject.id)
        row = by_course.get(code) or by_course.get(str(subject.id))
        catalog.append({
            "subject_id": subject.id,
            "code": code,
            "name": subject.name,
            "credits": subject.credits,
            "registered": row is not None and row.status == "ACTIVE",
            "enrollment_id": row.id if row is not None and row.status == "ACTIVE" else None,
        })
    return {"student_id": student.id, "academic_year": academic_year, "term": term, "courses": catalog}


@router.get("/course-enrollments", response_model=List[UniversityCourseEnrollmentResponse], tags=["University"])
async def list_course_enrollments(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    student_id: Optional[int] = Query(None),
    academic_year: Optional[str] = Query(None),
    term: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List course enrollments for the current school.
    Role: SCHOOL_ADMIN | PRINCIPAL | STUDENT | TEACHER."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "TEACHER", "STUDENT"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    # Students see only their own enrollments
    if current_user["role"] == "STUDENT":
        student = await db.execute(
            select(Student).where(and_(
                Student.user_id == user_id,
                Student.school_id == school_id,
            ))
        )
        student_obj = student.scalar_one_or_none()
        if not student_obj:
            raise HTTPException(status_code=404, detail="Student profile not found")
        student_id = student_obj.id

    stmt = select(UniversityCourseEnrollment).where(UniversityCourseEnrollment.school_id == school_id)
    if student_id:
        stmt = stmt.where(UniversityCourseEnrollment.student_id == student_id)
    if academic_year:
        stmt = stmt.where(UniversityCourseEnrollment.academic_year == academic_year)
    if term:
        stmt = stmt.where(UniversityCourseEnrollment.term == term)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/course-enrollments/{enrollment_id}", response_model=UniversityCourseEnrollmentResponse, tags=["University"])
async def update_course_enrollment(
    enrollment_id: int,
    payload: UniversityCourseEnrollmentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a course enrollment (drop/modify).
    Role: STUDENT | SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("STUDENT", "SCHOOL_ADMIN", "PRINCIPAL", "SUPER_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    enrollment = await db.get(UniversityCourseEnrollment, enrollment_id)
    if not enrollment or enrollment.school_id != school_id:
        raise HTTPException(status_code=404, detail="Enrollment not found")

    # Students can only modify their own
    if current_user["role"] == "STUDENT":
        user_id = current_user["user_id"]
        student = await db.execute(
            select(Student).where(and_(
                Student.user_id == user_id,
                Student.school_id == school_id,
            ))
        )
        student_obj = student.scalar_one_or_none()
        if not student_obj or enrollment.student_id != student_obj.id:
            raise HTTPException(status_code=403, detail="Can only modify your own enrollment")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(enrollment, field, value)

    await db.commit()
    await db.refresh(enrollment)
    return enrollment


@router.delete("/course-enrollments/{enrollment_id}", status_code=204, tags=["University"])
async def drop_course_enrollment(
    enrollment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Drop a course enrollment (mark as DROPPED).
    Role: STUDENT | SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("STUDENT", "SCHOOL_ADMIN", "PRINCIPAL", "SUPER_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    enrollment = await db.get(UniversityCourseEnrollment, enrollment_id)
    if not enrollment or enrollment.school_id != school_id:
        raise HTTPException(status_code=404, detail="Enrollment not found")

    # Students can only drop their own
    if current_user["role"] == "STUDENT":
        user_id = current_user["user_id"]
        student = await db.execute(
            select(Student).where(and_(
                Student.user_id == user_id,
                Student.school_id == school_id,
            ))
        )
        student_obj = student.scalar_one_or_none()
        if not student_obj or enrollment.student_id != student_obj.id:
            raise HTTPException(status_code=403, detail="Can only drop your own enrollment")

    enrollment.status = "DROPPED"
    await db.commit()
    return None


# ============================================================
# PERSONALIZED TIMETABLE
# ============================================================

@router.get("/timetable/personal", tags=["University"])
async def personal_timetable(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    term: Optional[int] = Query(None, ge=1, le=3, description="University semester; default: the current one"),
):
    """Personalized timetable (SRS v1.2).
    - Students: see Class+Stream subjects (Primary/Secondary) or enrolled courses (University)
    - Teachers: see only assigned subjects/streams
    Role: STUDENT | TEACHER | SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("STUDENT", "TEACHER", "SCHOOL_ADMIN", "PRINCIPAL", "SUPER_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    # Build filters based on role
    stmt = select(Timetable).where(Timetable.school_id == school_id)
    if academic_year:
        stmt = stmt.where(Timetable.academic_year == academic_year)

    if current_user["role"] == "STUDENT":
        student_obj = await db.scalar(
            select(Student).where(and_(Student.user_id == user_id, Student.school_id == school_id))
        )
        if not student_obj:
            raise HTTPException(status_code=404, detail="Student profile not found")
        from app.modules.timetable.visibility import visible_lessons_for_student
        timetable_entries = await visible_lessons_for_student(db, school_id, student_obj.id, academic_year, term)
        return [
            {
                "id": t.id,
                "academic_year": t.academic_year,
                "day": t.day,
                "period": t.period,
                "start": t.start,
                "end": t.end,
                "class_id": t.class_id,
                "stream_id": t.stream_id,
                "subject_id": t.subject_id,
                "teacher_id": t.teacher_id,
                "classroom_id": t.classroom_id,
                "course_id": t.course_id,
                "created_at": t.created_at,
                "updated_at": t.updated_at,
            }
            for t in timetable_entries
        ]

    elif current_user["role"] == "TEACHER":
        teacher = await db.execute(
            select(Teacher).where(and_(
                Teacher.user_id == user_id,
                Teacher.school_id == school_id,
            ))
        )
        teacher_obj = teacher.scalar_one_or_none()
        if not teacher_obj:
            raise HTTPException(status_code=404, detail="Teacher profile not found")

        stmt = stmt.where(Timetable.teacher_id == teacher_obj.id)

    result = await db.execute(stmt)
    timetable_entries = result.scalars().all()

    return [
        {
            "id": t.id,
            "academic_year": t.academic_year,
            "day": t.day,
            "period": t.period,
            "start": t.start,
            "end": t.end,
            "class_id": t.class_id,
            "stream_id": t.stream_id,
            "subject_id": t.subject_id,
            "teacher_id": t.teacher_id,
            "classroom_id": t.classroom_id,
            "course_id": t.course_id,
            "created_at": t.created_at,
            "updated_at": t.updated_at,
        }
        for t in timetable_entries
    ]


@router.get("/timetable/personal/pdf", tags=["University"])
async def personal_timetable_pdf(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    _download_access: dict = Depends(require_downloads_allowed),
):
    """Download personalized timetable PDF (SRS v1.2).
    Role: STUDENT | TEACHER | SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("STUDENT", "TEACHER", "SCHOOL_ADMIN", "PRINCIPAL", "SUPER_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    # Reuse the same logic as personal_timetable to get entries
    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    stmt = select(Timetable).where(Timetable.school_id == school_id)
    if academic_year:
        stmt = stmt.where(Timetable.academic_year == academic_year)

    if current_user["role"] == "STUDENT":
        student_obj = await db.scalar(
            select(Student).where(and_(Student.user_id == user_id, Student.school_id == school_id))
        )
        if not student_obj:
            raise HTTPException(status_code=404, detail="Student profile not found")
        from app.modules.timetable.visibility import visible_lessons_for_student
        entries = await visible_lessons_for_student(db, school_id, student_obj.id, academic_year)
        report_id = f"timetable_personal_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        return {
            "report_id": report_id,
            "download_url": f"/api/v1/university/timetable/personal/pdf/{report_id}",
            "entries_count": len(entries),
            "format": "PDF",
        }

    elif current_user["role"] == "TEACHER":
        teacher = await db.execute(
            select(Teacher).where(and_(
                Teacher.user_id == user_id,
                Teacher.school_id == school_id,
            ))
        )
        teacher_obj = teacher.scalar_one_or_none()
        if not teacher_obj:
            raise HTTPException(status_code=404, detail="Teacher profile not found")
        stmt = stmt.where(Timetable.teacher_id == teacher_obj.id)

    result = await db.execute(stmt)
    entries = result.scalars().all()

    # In production: generate PDF and upload to S3, return presigned URL
    report_id = f"timetable_personal_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    return {
        "report_id": report_id,
        "download_url": f"/api/v1/university/timetable/personal/pdf/{report_id}",
        "entries_count": len(entries),
        "format": "PDF",
    }
