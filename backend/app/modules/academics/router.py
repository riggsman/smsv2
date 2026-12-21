"""Academics module - assessments, grades, remark rules, report cards."""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, or_, update
from typing import List, Optional
from datetime import datetime, timezone

from app.core.database import get_db
from app.modules.notifications.dispatch import notify_payload
from app.core.security import get_current_user, require_roles
from app.core.tenant import get_tenant_context
from app.db.models.academics import Assessment, Grade, GradeHistory, RemarkRule, ReportCard, TermLock
from app.db.models.identity import User, Teacher, Student, Parent, ParentLink
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.enrollment import Enrollment
from app.db.models.teachers import TeacherAssignment
from app.modules.academic_calendar.service import ReportPeriodError, resolve_report_period
from app.modules.academic_structure.router import institution_class_level
from app.modules.family_portal.scope import family_placements, family_student_ids
from app.modules.audit.service import record_academic_audit
from app.schemas.academics import (
    AssessmentCreateRequest,
    AssessmentUpdateRequest,
    GradeCreateRequest,
    GradeUpdateRequest,
    GradeSubmissionRequest,
    GradeDecisionRequest,
    RemarkRuleCreateRequest,
    RemarkRuleUpdateRequest,
    TermLockRequest,
    ReportCardGenerateRequest,
    ReportCardPublishRequest,
    AssessmentResponse,
    GradeResponse,
    GradeHistoryResponse,
    PendingGradeResponse,
    RemarkRuleResponse,
    ReportCardResponse,
)

router = APIRouter()

# Proprietor is included for read visibility only. Write routes keep their own role checks.
STAFF_ROLES = ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "TEACHER", "PROPRIETOR")


def _deny_platform_grades(current_user: dict) -> None:
    if current_user.get("user_type") == "PLATFORM":
        raise HTTPException(
            status_code=403,
            detail="Platform administrators cannot view or enter grades",
        )


async def _visible_student_ids(
    db: AsyncSession,
    school_id: int,
    current_user: dict,
) -> Optional[List[int]]:
    role = current_user["role"]
    if role in STAFF_ROLES:
        return None

    user_id = current_user["user_id"]
    if role == "STUDENT":
        result = await db.execute(
            select(Student.id).where(
                Student.school_id == school_id,
                Student.user_id == user_id,
            )
        )
        return list(result.scalars().all())

    if role == "PARENT":
        parent = await db.scalar(
            select(Parent).where(
                Parent.school_id == school_id,
                Parent.user_id == user_id,
            )
        )
        if parent is None:
            return []
        result = await db.execute(
            select(ParentLink.student_id).where(
                ParentLink.school_id == school_id,
                ParentLink.parent_id == parent.id,
                ParentLink.verified.is_(True),
            )
        )
        return list(result.scalars().all())

    return []


async def _require_student_scope(
    db: AsyncSession,
    school_id: int,
    current_user: dict,
    student_id: int,
) -> None:
    allowed_ids = await _visible_student_ids(db, school_id, current_user)
    if allowed_ids is None or student_id in allowed_ids:
        return
    raise HTTPException(status_code=403, detail="Insufficient permissions")


def _parse_assessment_date(value: str) -> datetime:
    """Accept an ISO timestamp or a plain YYYY-MM-DD date (taken as midnight UTC)."""
    try:
        if len(value) == 10:
            return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise HTTPException(status_code=422, detail="date must be an ISO date or timestamp")
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


# ============================================================
# ASSESSMENTS
# ============================================================

@router.post("/assessments", response_model=AssessmentResponse, status_code=201, tags=["Academics"])
async def create_assessment(
    payload: AssessmentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create an assessment. Role: TEACHER | SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("TEACHER", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    # Verify class, stream, subject belong to school
    for model, obj_id, name in [
        (Class, payload.class_id, "class"),
        (Stream, payload.stream_id, "stream"),
        (Subject, payload.subject_id, "subject"),
    ]:
        obj = await db.get(model, obj_id)
        if not obj or obj.school_id != school_id:
            raise HTTPException(status_code=404, detail=f"{name} not found in your school")

    # Teacher scope: only assigned subject+stream (FR-3.5)
    if current_user["role"] == "TEACHER":
        teacher = await db.execute(select(Teacher).where(and_(
            Teacher.user_id == current_user["user_id"],
            Teacher.school_id == school_id,
        )))
        teacher_obj = teacher.scalar_one_or_none()
        if not teacher_obj:
            raise HTTPException(status_code=404, detail="Teacher profile not found")

        assignment = await db.execute(select(__import__("app.db.models.teachers", fromlist=["TeacherAssignment"]).TeacherAssignment).where(
            and_(
                __import__("app.db.models.teachers", fromlist=["TeacherAssignment"]).TeacherAssignment.school_id == school_id,
                __import__("app.db.models.teachers", fromlist=["TeacherAssignment"]).TeacherAssignment.teacher_id == teacher_obj.id,
                __import__("app.db.models.teachers", fromlist=["TeacherAssignment"]).TeacherAssignment.subject_id == payload.subject_id,
                __import__("app.db.models.teachers", fromlist=["TeacherAssignment"]).TeacherAssignment.class_id == payload.class_id,
                __import__("app.db.models.teachers", fromlist=["TeacherAssignment"]).TeacherAssignment.stream_id == payload.stream_id,
            )
        ))
        if not assignment.scalar_one_or_none():
            raise HTTPException(status_code=403, detail="Not assigned to this subject + class + stream")

    obj = Assessment(
        school_id=school_id,
        academic_year=payload.academic_year,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        subject_id=payload.subject_id,
        term=payload.term,
        sequence=payload.sequence,
        type=payload.type,
        date=_parse_assessment_date(payload.date),
        max_mark=payload.max_mark,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/assessments", response_model=List[AssessmentResponse], tags=["Academics"])
async def list_assessments(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    class_id: Optional[int] = Query(None),
    stream_id: Optional[int] = Query(None),
    subject_id: Optional[int] = Query(None),
    term: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List assessments for the current school."""
    school_id = tenant["school_id"]
    allowed_ids = await family_student_ids(db, school_id, current_user)
    stmt = select(Assessment).where(Assessment.school_id == school_id)
    if allowed_ids is not None:
        placements = await family_placements(db, school_id, allowed_ids)
        if not placements:
            return []
        stmt = stmt.where(or_(*[
            and_(
                Assessment.class_id == class_id,
                Assessment.stream_id == stream_id,
                Assessment.academic_year == year,
            )
            for class_id, stream_id, year in placements
        ]))
    if academic_year:
        stmt = stmt.where(Assessment.academic_year == academic_year)
    if class_id:
        stmt = stmt.where(Assessment.class_id == class_id)
    if stream_id:
        stmt = stmt.where(Assessment.stream_id == stream_id)
    if subject_id:
        stmt = stmt.where(Assessment.subject_id == subject_id)
    if term:
        stmt = stmt.where(Assessment.term == term)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/assessments/{assessment_id}", response_model=AssessmentResponse, tags=["Academics"])
async def get_assessment(
    assessment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get an assessment by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(Assessment, assessment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Assessment not found")
    return obj


@router.patch("/assessments/{assessment_id}", response_model=AssessmentResponse, tags=["Academics"])
async def update_assessment(
    assessment_id: int,
    payload: AssessmentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update an assessment. Role: TEACHER (own) | SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("TEACHER", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Assessment, assessment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Assessment not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


# ============================================================
# GRADES
# ============================================================

@router.post("/grades", response_model=GradeResponse, status_code=201, tags=["Academics"])
async def create_grade(
    payload: GradeCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Enter a grade. Only assigned teachers may enter or change marks."""
    _deny_platform_grades(current_user)
    if current_user["role"] != "TEACHER":
        raise HTTPException(status_code=403, detail="Only teachers can enter marks")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    # Verify assessment belongs to school
    assessment = await db.get(Assessment, payload.assessment_id)
    if not assessment or assessment.school_id != school_id:
        raise HTTPException(status_code=404, detail="Assessment not found")
    await ensure_assessment_unlocked(db, school_id, assessment)

    # Verify student belongs to school
    student = await db.get(Student, payload.student_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")

    # Validate mark range (FR-5.4)
    if payload.mark < 0 or payload.mark > payload.max_mark:
        raise HTTPException(status_code=422, detail="Mark must be between 0 and max_mark")

    teacher_obj = await db.scalar(select(Teacher).where(and_(
        Teacher.user_id == user_id,
        Teacher.school_id == school_id,
    )))
    if not teacher_obj:
        raise HTTPException(status_code=404, detail="Teacher profile not found")

    assignment = await db.scalar(select(TeacherAssignment).where(and_(
        TeacherAssignment.school_id == school_id,
        TeacherAssignment.academic_year == assessment.academic_year,
        TeacherAssignment.teacher_id == teacher_obj.id,
        TeacherAssignment.subject_id == assessment.subject_id,
        TeacherAssignment.class_id == assessment.class_id,
        TeacherAssignment.stream_id == assessment.stream_id,
    )))
    if assignment is None:
        raise HTTPException(status_code=403, detail="Not assigned to this subject + class + stream for this year")

    grade_teacher_id = teacher_obj.id

    # Check unique student + assessment (one grade per assessment)
    existing = await db.execute(select(Grade).where(
        and_(
            Grade.student_id == payload.student_id,
            Grade.assessment_id == payload.assessment_id,
        )
    ))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Grade already exists for this student and assessment")

    # Create grade
    obj = Grade(
        school_id=school_id,
        student_id=payload.student_id,
        assessment_id=payload.assessment_id,
        subject_id=assessment.subject_id,
        mark=payload.mark,
        max_mark=payload.max_mark,
        teacher_id=grade_teacher_id,
    )
    db.add(obj)
    await db.flush()

    # Create grade history (FR-5.10)
    history = GradeHistory(
        grade_id=obj.id,
        old_mark=None,
        new_mark=payload.mark,
        changed_by=user_id,
        reason="Initial entry",
    )
    db.add(history)
    record_academic_audit(
        db,
        school_id=school_id,
        user_id=user_id,
        action="GRADE_CREATE",
        entity="grade",
        entity_id=str(obj.id),
        academic_year=assessment.academic_year,
        new_value={"mark": payload.mark, "max_mark": payload.max_mark, "student_id": payload.student_id},
    )

    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/grades", response_model=List[GradeResponse], tags=["Academics"])
async def list_grades(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    assessment_id: Optional[int] = Query(None),
    student_id: Optional[int] = Query(None),
    subject_id: Optional[int] = Query(None),
    term: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List grades for the current school."""
    _deny_platform_grades(current_user)
    school_id = tenant["school_id"]
    allowed_ids = await _visible_student_ids(db, school_id, current_user)
    if allowed_ids is not None and student_id is not None and student_id not in allowed_ids:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    stmt = (
        select(Grade, Assessment.type, Assessment.sequence)
        .join(Assessment, Assessment.id == Grade.assessment_id)
        .where(Grade.school_id == school_id)
    )
    if allowed_ids is not None:
        stmt = (
            stmt.where(Grade.student_id.in_(allowed_ids or [-1]))
            .where(Grade.approval_status == "APPROVED")
            .where(Assessment.published_at.is_not(None))
        )
    if assessment_id:
        stmt = stmt.where(Grade.assessment_id == assessment_id)
    if student_id:
        stmt = stmt.where(Grade.student_id == student_id)
    if subject_id:
        stmt = stmt.where(Grade.subject_id == subject_id)
    stmt = stmt.offset(skip).limit(limit)
    rows = (await db.execute(stmt)).all()
    if current_user.get("role") == "STUDENT" and allowed_ids:
        from app.modules.timetable.visibility import registered_subject_ids
        allowed_subjects = await registered_subject_ids(db, school_id, allowed_ids[0])
        if allowed_subjects is not None:
            rows = [row for row in rows if row[0].subject_id in allowed_subjects]
    items = []
    for grade, assessment_type, sequence in rows:
        item = GradeResponse.model_validate(grade)
        item.assessment_type = assessment_type
        item.assessment_sequence = sequence
        items.append(item)
    return items


@router.post("/grades/submit", tags=["Academics"])
async def submit_grades_for_approval(
    payload: GradeSubmissionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Submit draft marks for approval. Only assigned teachers may submit marks."""
    _deny_platform_grades(current_user)
    if current_user["role"] != "TEACHER":
        raise HTTPException(status_code=403, detail="Only teachers can submit marks")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    if current_user["role"] == "TEACHER":
        teacher = await db.scalar(select(Teacher).where(and_(
            Teacher.user_id == user_id,
            Teacher.school_id == school_id,
        )))
        if not teacher:
            raise HTTPException(status_code=404, detail="Teacher profile not found")
        assignment = await db.scalar(select(TeacherAssignment).where(and_(
            TeacherAssignment.school_id == school_id,
            TeacherAssignment.academic_year == payload.academic_year,
            TeacherAssignment.teacher_id == teacher.id,
            TeacherAssignment.class_id == payload.class_id,
            TeacherAssignment.stream_id == payload.stream_id,
            TeacherAssignment.subject_id == payload.subject_id,
        )))
        if not assignment:
            raise HTTPException(status_code=403, detail="Not assigned to this subject + class + stream")

    conditions = [
        Grade.school_id == school_id,
        Assessment.academic_year == payload.academic_year,
        Assessment.term == payload.term,
        Assessment.class_id == payload.class_id,
        Assessment.stream_id == payload.stream_id,
        Assessment.subject_id == payload.subject_id,
        Grade.approval_status.in_(["DRAFT", "REJECTED"]),
    ]
    if payload.student_id:
        conditions.append(Grade.student_id == payload.student_id)

    stmt = select(Grade.id).join(Assessment, Grade.assessment_id == Assessment.id).where(and_(*conditions))
    grade_ids = list((await db.execute(stmt)).scalars().all())
    if not grade_ids:
        return {"submitted": 0}

    await db.execute(
        update(Grade).where(Grade.id.in_(grade_ids)).values(
            approval_status="SUBMITTED",
            submitted_at=datetime.now(timezone.utc),
            rejection_reason=None,
        )
    )
    record_academic_audit(
        db,
        school_id=school_id,
        user_id=user_id,
        action="GRADE_SUBMIT",
        entity="grade_batch",
        entity_id=f"{payload.academic_year}:{payload.term}:{payload.subject_id}",
        academic_year=payload.academic_year,
        new_value={"submitted": len(grade_ids)},
    )
    await db.commit()
    return {"submitted": len(grade_ids)}


@router.get("/grades/pending", response_model=List[PendingGradeResponse], tags=["Academics"])
async def list_pending_grades(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    term: Optional[int] = Query(None),
    class_id: Optional[int] = Query(None),
    stream_id: Optional[int] = Query(None),
    subject_id: Optional[int] = Query(None),
):
    """List marks for the principal to review. Role: PRINCIPAL | SCHOOL_ADMIN | INSTITUTION_ADMIN."""
    _deny_platform_grades(current_user)
    if current_user["role"] not in ("PRINCIPAL", "SCHOOL_ADMIN", "INSTITUTION_ADMIN", "SUPER_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    conditions = [
        Grade.school_id == school_id,
    ]
    if academic_year:
        conditions.append(Assessment.academic_year == academic_year)
    if term:
        conditions.append(Assessment.term == term)
    if class_id:
        conditions.append(Assessment.class_id == class_id)
    if stream_id:
        conditions.append(Assessment.stream_id == stream_id)
    if subject_id:
        conditions.append(Assessment.subject_id == subject_id)

    rows = (await db.execute(
        select(Grade, Assessment, Student, Subject)
        .join(Assessment, Grade.assessment_id == Assessment.id)
        .join(Student, Grade.student_id == Student.id)
        .join(Subject, Grade.subject_id == Subject.id)
        .where(and_(*conditions))
        .order_by(Assessment.academic_year, Assessment.term, Student.name, Subject.name)
    )).all()

    return [
        PendingGradeResponse(
            id=grade.id,
            student_id=grade.student_id,
            student_name=student.name,
            assessment_id=assessment.id,
            assessment_type=assessment.type,
            assessment_sequence=assessment.sequence,
            subject_id=grade.subject_id,
            subject_name=subject.name,
            academic_year=assessment.academic_year,
            term=assessment.term,
            mark=grade.mark,
            max_mark=grade.max_mark,
            approval_status=grade.approval_status,
            submitted_at=grade.submitted_at,
            rejection_reason=grade.rejection_reason,
        )
        for grade, assessment, student, subject in rows
    ]


@router.post("/grades/{grade_id}/approve", response_model=GradeResponse, tags=["Academics"])
async def approve_grade(
    grade_id: int,
    payload: GradeDecisionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Approve one mark. Publishes the assessment once every mark is approved."""
    _deny_platform_grades(current_user)
    if current_user["role"] not in ("PRINCIPAL", "SCHOOL_ADMIN", "INSTITUTION_ADMIN", "SUPER_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    from app.modules.results.router import refuse_if_chain

    await refuse_if_chain(db, school_id)
    grade = await db.get(Grade, grade_id)
    if not grade or grade.school_id != school_id:
        raise HTTPException(status_code=404, detail="Grade not found")
    assessment = await db.get(Assessment, grade.assessment_id)
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found")

    now = datetime.now(timezone.utc)
    grade.approval_status = "APPROVED"
    grade.approved_by = current_user["user_id"]
    grade.approved_at = now
    grade.rejection_reason = None

    outstanding = await db.scalar(
        select(func.count(Grade.id)).where(
            and_(Grade.assessment_id == assessment.id, Grade.approval_status != "APPROVED")
        )
    )
    if outstanding == 0:
        assessment.published_at = now

    record_academic_audit(
        db,
        school_id=school_id,
        user_id=current_user["user_id"],
        action="GRADE_APPROVE",
        entity="grade",
        entity_id=str(grade.id),
        academic_year=assessment.academic_year,
        new_value={"approval_status": "APPROVED", "published": outstanding == 0},
    )
    await db.commit()
    await db.refresh(grade)
    return grade


@router.post("/grades/{grade_id}/reject", response_model=GradeResponse, tags=["Academics"])
async def reject_grade(
    grade_id: int,
    payload: GradeDecisionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Return one mark to the teacher for correction."""
    _deny_platform_grades(current_user)
    if current_user["role"] not in ("PRINCIPAL", "SCHOOL_ADMIN", "INSTITUTION_ADMIN", "SUPER_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if not payload.reason or not payload.reason.strip():
        raise HTTPException(status_code=422, detail="A rejection reason is required")

    school_id = tenant["school_id"]
    grade = await db.get(Grade, grade_id)
    if not grade or grade.school_id != school_id:
        raise HTTPException(status_code=404, detail="Grade not found")
    assessment = await db.get(Assessment, grade.assessment_id)

    grade.approval_status = "REJECTED"
    grade.rejection_reason = payload.reason.strip()
    grade.approved_by = None
    grade.approved_at = None
    if assessment is not None:
        assessment.published_at = None

    record_academic_audit(
        db,
        school_id=school_id,
        user_id=current_user["user_id"],
        action="GRADE_REJECT",
        entity="grade",
        entity_id=str(grade.id),
        academic_year=assessment.academic_year if assessment else None,
        new_value={"approval_status": "REJECTED", "reason": grade.rejection_reason},
    )
    await db.commit()
    await db.refresh(grade)
    return grade


@router.get("/grades/{grade_id}", response_model=GradeResponse, tags=["Academics"])
async def get_grade(
    grade_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a grade by ID."""
    _deny_platform_grades(current_user)
    school_id = tenant["school_id"]
    obj = await db.get(Grade, grade_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Grade not found")
    await _require_student_scope(db, school_id, current_user, obj.student_id)
    return obj


@router.patch("/grades/{grade_id}", response_model=GradeResponse, tags=["Academics"])
async def update_grade(
    grade_id: int,
    payload: GradeUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a grade. Only the assigned teacher who owns the mark may change it."""
    _deny_platform_grades(current_user)
    if current_user["role"] != "TEACHER":
        raise HTTPException(status_code=403, detail="Only teachers can change marks")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    obj = await db.get(Grade, grade_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Grade not found")

    locked_assessment = await db.get(Assessment, obj.assessment_id)
    if locked_assessment is not None:
        await ensure_assessment_unlocked(db, school_id, locked_assessment)

    # Teacher scope
    if current_user["role"] == "TEACHER":
        teacher = await db.execute(select(Teacher).where(and_(
            Teacher.user_id == user_id,
            Teacher.school_id == school_id,
        )))
        teacher_obj = teacher.scalar_one_or_none()
        if not teacher_obj or obj.teacher_id != teacher_obj.id:
            raise HTTPException(status_code=403, detail="Not your grade to edit")

    update_data = payload.model_dump(exclude_unset=True)
    old_mark = obj.mark

    if "mark" in update_data:
        if update_data["mark"] < 0 or update_data["mark"] > obj.max_mark:
            raise HTTPException(status_code=422, detail="Mark must be between 0 and max_mark")

    for field, value in update_data.items():
        setattr(obj, field, value)

    if "mark" in update_data and update_data["mark"] != old_mark:
        if obj.approval_status in ("SUBMITTED", "APPROVED"):
            obj.approval_status = "DRAFT"
            obj.submitted_at = None
            obj.approved_by = None
            obj.approved_at = None
            obj.rejection_reason = None
        if locked_assessment is not None:
            locked_assessment.published_at = None

    # Write grade history (FR-5.10)
    if "mark" in update_data and update_data["mark"] != old_mark:
        history = GradeHistory(
            grade_id=obj.id,
            old_mark=old_mark,
            new_mark=update_data["mark"],
            changed_by=user_id,
            reason="Grade update",
        )
        db.add(history)
        record_academic_audit(
            db,
            school_id=school_id,
            user_id=user_id,
            action="GRADE_CHANGE",
            entity="grade",
            entity_id=str(obj.id),
            academic_year=locked_assessment.academic_year if locked_assessment is not None else None,
            old_value={"mark": old_mark},
            new_value={"mark": update_data["mark"]},
        )

    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/grades/history", response_model=List[GradeHistoryResponse], tags=["Academics"])
async def get_grade_history(
    grade_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get grade history (FR-5.10)."""
    _deny_platform_grades(current_user)
    school_id = tenant["school_id"]
    # Verify grade belongs to school
    grade = await db.get(Grade, grade_id)
    if not grade or grade.school_id != school_id:
        raise HTTPException(status_code=404, detail="Grade not found")

    stmt = select(GradeHistory).where(GradeHistory.grade_id == grade_id)
    result = await db.execute(stmt)
    return result.scalars().all()


# ============================================================
# REMARK RULES
# ============================================================

@router.post("/remark-rules", response_model=RemarkRuleResponse, status_code=201, tags=["Academics"])
async def create_remark_rule(
    payload: RemarkRuleCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Configure remark rules. Role: SCHOOL_ADMIN | PRINCIPAL (FR-5.8)."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    level = await institution_class_level(db, school_id)

    obj = RemarkRule(
        school_id=school_id,
        level=level,
        system=payload.system,
        min_mark=payload.min_mark,
        max_mark=payload.max_mark,
        grade=payload.grade,
        mention_fr=payload.mention_fr,
        mention_en=payload.mention_en,
        remark_fr=payload.remark_fr,
        remark_en=payload.remark_en,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/remark-rules", response_model=List[RemarkRuleResponse], tags=["Academics"])
async def list_remark_rules(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    level: Optional[str] = Query(None),
    system: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List remark rules for the current school."""
    school_id = tenant["school_id"]
    stmt = select(RemarkRule).where(RemarkRule.school_id == school_id)
    if level:
        stmt = stmt.where(RemarkRule.level == level)
    if system:
        stmt = stmt.where(RemarkRule.system == system)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/remark-rules/{rule_id}", response_model=RemarkRuleResponse, tags=["Academics"])
async def update_remark_rule(
    rule_id: int,
    payload: RemarkRuleUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a remark rule. Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(RemarkRule, rule_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Remark rule not found")

    update_data = payload.model_dump(exclude_unset=True)
    update_data.pop("level", None)
    update_data["level"] = await institution_class_level(db, school_id)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


# ============================================================
# TERM LOCK
# ============================================================

LOCK_ROLES = ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL")


async def _find_term_lock(db: AsyncSession, school_id: int, payload: TermLockRequest) -> Optional[TermLock]:
    return await db.scalar(select(TermLock).where(and_(
        TermLock.school_id == school_id,
        TermLock.academic_year == payload.academic_year,
        TermLock.term == payload.term,
        TermLock.class_id == payload.class_id,
        TermLock.stream_id == payload.stream_id,
        TermLock.subject_id == payload.subject_id,
    )))


async def ensure_assessment_unlocked(db: AsyncSession, school_id: int, assessment: Assessment) -> None:
    """Raise 423 when the assessment's term is locked for its class, stream and subject."""
    lock = await db.scalar(select(TermLock).where(and_(
        TermLock.school_id == school_id,
        TermLock.academic_year == assessment.academic_year,
        TermLock.term == assessment.term,
        TermLock.class_id == assessment.class_id,
        TermLock.stream_id == assessment.stream_id,
        TermLock.subject_id == assessment.subject_id,
    )))
    if lock is not None:
        raise HTTPException(
            status_code=423,
            detail=f"Term {assessment.term} is locked for this class, stream and subject",
        )


@router.post("/terms/lock", tags=["Academics"])
async def lock_term(
    payload: TermLockRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Lock a term for a class, stream and subject: grades for its assessments cannot change.
    Idempotent: locking an already-locked term returns the existing lock. Role: PRINCIPAL (FR-5.11)."""
    if current_user["role"] not in LOCK_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    existing = await _find_term_lock(db, school_id, payload)
    if existing is not None:
        lock = existing
    else:
        lock = TermLock(
            school_id=school_id,
            academic_year=payload.academic_year,
            term=payload.term,
            class_id=payload.class_id,
            stream_id=payload.stream_id,
            subject_id=payload.subject_id,
            locked_by=current_user["user_id"],
        )
        db.add(lock)
        record_academic_audit(
            db,
            school_id=school_id,
            user_id=current_user["user_id"],
            action="TERM_LOCK",
            entity="term_lock",
            entity_id=f"{payload.academic_year}:{payload.term}:{payload.class_id}:{payload.stream_id}:{payload.subject_id}",
            academic_year=payload.academic_year,
            new_value={"term": payload.term, "class_id": payload.class_id, "stream_id": payload.stream_id, "subject_id": payload.subject_id},
        )
        await db.commit()
        await db.refresh(lock)

    return {
        "id": lock.id,
        "message": f"Term {payload.term} locked for {payload.class_id}/{payload.stream_id}/{payload.subject_id}",
        "academic_year": lock.academic_year,
        "term": lock.term,
        "class_id": lock.class_id,
        "stream_id": lock.stream_id,
        "subject_id": lock.subject_id,
        "locked_by": lock.locked_by,
        "locked_at": lock.locked_at.isoformat() if lock.locked_at else None,
        "already_locked": existing is not None,
    }


@router.post("/terms/unlock", tags=["Academics"])
async def unlock_term(
    payload: TermLockRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Remove a term lock so grades can be edited again. Role: PRINCIPAL."""
    if current_user["role"] not in LOCK_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    lock = await _find_term_lock(db, school_id, payload)
    if lock is None:
        raise HTTPException(status_code=404, detail="Term lock not found")
    await db.delete(lock)
    record_academic_audit(
        db,
        school_id=school_id,
        user_id=current_user["user_id"],
        action="TERM_UNLOCK",
        entity="term_lock",
        entity_id=f"{payload.academic_year}:{payload.term}:{payload.class_id}:{payload.stream_id}:{payload.subject_id}",
        academic_year=payload.academic_year,
    )
    await db.commit()
    return {
        "message": f"Term {payload.term} unlocked for {payload.class_id}/{payload.stream_id}/{payload.subject_id}",
        "academic_year": payload.academic_year,
        "term": payload.term,
    }


@router.get("/terms/locks", tags=["Academics"])
async def list_term_locks(
    academic_year: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """List term locks for the school, optionally for one academic year."""
    stmt = select(TermLock).where(TermLock.school_id == tenant["school_id"])
    if academic_year:
        stmt = stmt.where(TermLock.academic_year == academic_year)
    result = await db.execute(stmt.order_by(TermLock.locked_at.desc()))
    return [
        {
            "id": lock.id,
            "academic_year": lock.academic_year,
            "term": lock.term,
            "class_id": lock.class_id,
            "stream_id": lock.stream_id,
            "subject_id": lock.subject_id,
            "locked_by": lock.locked_by,
            "locked_at": lock.locked_at.isoformat() if lock.locked_at else None,
        }
        for lock in result.scalars().all()
    ]


# ============================================================
# REPORT CARDS - GENERATE & PUBLISH
# ============================================================

async def rank_report_cards(db: AsyncSession, school_id: int, academic_year: str, term: int) -> None:
    """Rank every report card of a period within its class and stream (ties share a rank)."""
    rows = (
        await db.execute(
            select(ReportCard, Enrollment.class_id, Enrollment.stream_id)
            .join(
                Enrollment,
                and_(
                    Enrollment.student_id == ReportCard.student_id,
                    Enrollment.school_id == ReportCard.school_id,
                    Enrollment.academic_year == ReportCard.academic_year,
                    Enrollment.status == "ACTIVE",
                ),
            )
            .where(
                ReportCard.school_id == school_id,
                ReportCard.academic_year == academic_year,
                ReportCard.term == term,
            )
        )
    ).all()
    groups: dict[tuple, list[ReportCard]] = {}
    for card, class_id, stream_id in rows:
        groups.setdefault((class_id, stream_id), []).append(card)
    for cards in groups.values():
        ranked = sorted((c for c in cards if c.average is not None), key=lambda c: -c.average)
        previous, position = None, 0
        for index, card in enumerate(ranked, start=1):
            if card.average != previous:
                position, previous = index, card.average
            card.rank = position
            card.total_students = len(cards)
        for card in cards:
            if card.average is None:
                card.rank = None
                card.total_students = len(cards)


@router.post("/report-cards/generate", tags=["Academics"])
async def generate_report_cards(
    payload: ReportCardGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Generate report cards for all students in Class/Stream + Term (FR-5.13).
    Async job; returns jobId. <10s for 45 students (NFR-1). Role: PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    try:
        period_type, period_start, period_end = await resolve_report_period(
            db, school_id, payload.academic_year, payload.term
        )
    except ReportPeriodError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    # Get students enrolled in class/stream for the year
    stmt = select(Enrollment).where(
        and_(
            Enrollment.school_id == school_id,
            Enrollment.academic_year == payload.academic_year,
            Enrollment.status == "ACTIVE",
        )
    )
    if payload.class_id:
        stmt = stmt.where(Enrollment.class_id == payload.class_id)
    if payload.stream_id:
        stmt = stmt.where(Enrollment.stream_id == payload.stream_id)

    enrollments = await db.execute(stmt)
    enrollment_list = enrollments.scalars().all()

    coefficients = {
        subject.id: float(subject.coefficient or 1) or 1.0
        for subject in (await db.scalars(select(Subject).where(Subject.school_id == school_id))).all()
    }
    generated = 0
    regenerated = 0
    for enrollment in enrollment_list:
        # Check if report card already exists for this student/year/term
        existing = (
            await db.execute(
                select(ReportCard).where(
                    and_(
                        ReportCard.school_id == school_id,
                        ReportCard.student_id == enrollment.student_id,
                        ReportCard.academic_year == payload.academic_year,
                        ReportCard.term == payload.term,
                    )
                )
            )
        ).scalars().first()
        if existing is not None and not payload.regenerate:
            continue

        grades = await db.execute(
            select(Grade, Assessment).join(
                Assessment, Grade.assessment_id == Assessment.id
            ).where(
                and_(
                    Grade.school_id == school_id,
                    Grade.student_id == enrollment.student_id,
                    Grade.approval_status == "APPROVED",
                    Assessment.academic_year == payload.academic_year,
                    Assessment.term == payload.term,
                )
            )
        )
        student_grades = grades.all()
        from app.modules.timetable.visibility import graded_subject_ids
        allowed_subjects = await graded_subject_ids(
            db, school_id, enrollment.student_id, payload.academic_year, payload.term
        )
        if allowed_subjects is not None:
            student_grades = [row for row in student_grades if row[1].subject_id in allowed_subjects]
        from app.modules.performance.service import weighted_average_20, weighted_components
        by_subject: dict[int, list] = {}
        for grade, assessment in student_grades:
            by_subject.setdefault(assessment.subject_id, []).append((grade, assessment))
        # Subject average as on the report card (sequences 15 + 15, exam 70, total / 5);
        # each subject then counts by its coefficient (1 when unset).
        weighted = []
        for subject_id, pairs in by_subject.items():
            subject_average = weighted_average_20(weighted_components(pairs))
            if subject_average is not None:
                weighted.append((subject_average, coefficients.get(subject_id, 1.0)))
        weight = sum(coefficient for _, coefficient in weighted)
        average = round(sum(value * coefficient for value, coefficient in weighted) / weight, 2) if weight else None

        if existing is not None:
            existing.average = average
            existing.mention = None  # follows the new average (shown from the grading scale)
            existing.period_type = period_type
            existing.period_start_date = period_start
            existing.period_end_date = period_end
            regenerated += 1
            continue

        report_card = ReportCard(
            school_id=school_id,
            student_id=enrollment.student_id,
            academic_year=payload.academic_year,
            term=payload.term,
            period_type=period_type,
            period_start_date=period_start,
            period_end_date=period_end,
            average=average,
            status="DRAFT",
        )
        db.add(report_card)
        generated += 1

    await db.flush()
    await rank_report_cards(db, school_id, payload.academic_year, payload.term)

    record_academic_audit(
        db,
        school_id=school_id,
        user_id=current_user["user_id"],
        action="REPORT_CARD_GENERATE",
        entity="report_card_batch",
        entity_id=f"{payload.academic_year}:{payload.term}",
        academic_year=payload.academic_year,
        new_value={
            "generated": generated,
            "regenerated": regenerated,
            "class_id": payload.class_id,
            "stream_id": payload.stream_id,
        },
    )
    await db.commit()

    return {
        "message": f"Report cards generated for {generated} students"
        + (f", {regenerated} recomputed" if regenerated else ""),
        "regenerated": regenerated,
        "academic_year": payload.academic_year,
        "term": payload.term,
        "period_type": period_type,
        "period_start_date": period_start.isoformat(),
        "period_end_date": period_end.isoformat(),
        "generated": generated,
    }


@router.post("/report-cards/{report_card_id}/publish", tags=["Academics"])
async def publish_report_card(
    report_card_id: int,
    payload: ReportCardPublishRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Publish a report card (make available to students/parents). Role: PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(ReportCard, report_card_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Report card not found")

    obj.status = "PUBLISHED"
    await db.commit()
    await db.refresh(obj)

    # Fire-and-forget notification: results_published
    await notify_payload(db, school_id, {
                    "event_type": "results_published",
                    "recipients": [
                        {"type": "student", "id": obj.student_id},
                    ],
                    "variables": {
                        "studentName": obj.student_id,
                        "term": obj.term,
                    },
                    "mode": "ordered_fallback",
                })

    return {
        "message": "Report card published",
        "report_card_id": report_card_id,
        "status": "PUBLISHED",
    }


# ============================================================
# REPORT CARDS (existing list/get)
# ============================================================
# REPORT CARDS
# ============================================================

def _report_card_for_role(obj: ReportCard, role: str) -> ReportCardResponse:
    """Students and parents open the card itself. The list does not carry average, rank or grade."""
    card = ReportCardResponse.model_validate(obj)
    if role in ("STUDENT", "PARENT"):
        return card.model_copy(update={
            "average": None,
            "rank": None,
            "total_students": None,
            "mention": None,
            "overall_remark": None,
        })
    return card


@router.get("/report-cards", response_model=List[ReportCardResponse], tags=["Academics"])
async def list_report_cards(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    student_id: Optional[int] = Query(None),
    academic_year: Optional[str] = Query(None),
    term: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List report cards for the current school."""
    school_id = tenant["school_id"]
    allowed_ids = await _visible_student_ids(db, school_id, current_user)
    if allowed_ids is not None and student_id is not None and student_id not in allowed_ids:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    stmt = select(ReportCard).where(ReportCard.school_id == school_id)
    if allowed_ids is not None:
        stmt = stmt.where(ReportCard.student_id.in_(allowed_ids or [-1]))
        stmt = stmt.where(ReportCard.status.in_(("PUBLISHED", "DOWNLOADED")))
    if student_id:
        stmt = stmt.where(ReportCard.student_id == student_id)
    if academic_year:
        stmt = stmt.where(ReportCard.academic_year == academic_year)
    if term:
        stmt = stmt.where(ReportCard.term == term)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return [_report_card_for_role(card, current_user["role"]) for card in result.scalars().all()]


@router.get("/report-cards/{report_card_id}", response_model=ReportCardResponse, tags=["Academics"])
async def get_report_card(
    report_card_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a report card by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(ReportCard, report_card_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Report card not found")
    await _require_student_scope(db, school_id, current_user, obj.student_id)
    if current_user["role"] in ("STUDENT", "PARENT") and obj.status not in ("PUBLISHED", "DOWNLOADED"):
        raise HTTPException(status_code=404, detail="Report card not found")
    return _report_card_for_role(obj, current_user["role"])
