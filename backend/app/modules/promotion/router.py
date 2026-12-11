"""Promotion module - promotion rules, engine, results, track/series choice."""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from typing import List, Optional
from datetime import datetime, timezone
import re

from app.core.database import get_db
from app.modules.notifications.dispatch import notify_payload
from app.core.security import get_current_user, require_roles
from app.core.tenant import get_tenant_context
from app.db.models.identity import User, Student, Parent, ParentLink
from app.db.models.promotion import PromotionRule, PromotionResult
from app.db.models.enrollment import Enrollment
from app.db.models.attendance import StudentAttendance
from app.db.models.academic_structure import Class, Stream
from app.db.models.academics import Grade, Assessment
from app.db.models.fees import Invoice
from app.modules.academic_calendar.service import get_effective_calendar
from app.modules.academic_structure.router import institution_class_level
from app.modules.audit.service import record_academic_audit
from app.modules.curriculum.rules import ARTS_SERIES, SCIENCE_SERIES
from app.schemas.promotion import (
    PromotionRuleCreateRequest,
    PromotionRuleUpdateRequest,
    PromotionRunRequest,
    PromotionResultAdjustRequest,
    TrackChoiceRequest,
    PromotionRuleResponse,
    PromotionResultResponse,
)

router = APIRouter()

_KNOWN_CLASS_ORDERS = (
    ("cp1", "cp2", "ce1", "ce2", "cm1", "cm2", "6e"),
    ("6e", "5e", "4e", "3e", "2nde", "terminale"),
    ("form 1", "form 2", "form 3", "form 4", "form 5", "lower sixth", "upper sixth"),
    ("grade 1", "grade 2", "grade 3", "grade 4", "grade 5", "grade 6"),
)


def _normalise_class_name(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).lower()


def _is_terminal_class(value: str) -> bool:
    normalised = _normalise_class_name(value)
    return any(marker in normalised for marker in ("terminale", "terminal", "upper sixth", "final year"))


def _class_number(value: str) -> Optional[int]:
    match = re.search(r"\d+", value)
    return int(match.group()) if match else None


def _next_class_name(candidates, current_name: str) -> Optional[str]:
    names = [candidate.name for candidate in candidates]
    normalised_names = {_normalise_class_name(name): name for name in names}
    current_normalised = _normalise_class_name(current_name)

    for order in _KNOWN_CLASS_ORDERS:
        if current_normalised not in order:
            continue
        for target in order[order.index(current_normalised) + 1:]:
            if target in normalised_names:
                return normalised_names[target]
        return "GRADUATED"

    if not _is_terminal_class(current_name):
        terminal = next(
            (name for name in names if _is_terminal_class(name) and _normalise_class_name(name) != current_normalised),
            None,
        )
        if terminal is not None:
            return terminal

    current_number = _class_number(current_name)
    numbered = [(candidate.name, _class_number(candidate.name)) for candidate in candidates]
    numbered = [(name, number) for name, number in numbered if number is not None]
    if current_number is None or not numbered:
        return "GRADUATED" if current_number is None else None

    numbers = sorted({number for _, number in numbered})
    if current_number == min(numbers):
        candidates_after = [number for number in numbers if number > current_number]
        target_number = min(candidates_after) if candidates_after else None
    else:
        candidates_before = [number for number in numbers if number < current_number]
        target_number = max(candidates_before) if candidates_before else None
    if target_number is None:
        return "GRADUATED"
    return next((name for name, number in numbered if number == target_number), None)


def _subject_averages(grade_rows) -> List[float]:
    scores: dict[int, List[float]] = {}
    for grade, assessment in grade_rows:
        max_mark = grade.max_mark or assessment.max_mark
        if not max_mark or max_mark <= 0:
            continue
        scores.setdefault(assessment.subject_id, []).append(grade.mark / max_mark * 20)
    return [sum(values) / len(values) for values in scores.values() if values]


# ============================================================
# PROMOTION RULES
# ============================================================

@router.post("/rules", response_model=PromotionRuleResponse, status_code=201, tags=["Promotion"])
async def create_promotion_rule(
    payload: PromotionRuleCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create promotion rule. Role: SCHOOL_ADMIN | PRINCIPAL (FR-9.2)."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    level = await institution_class_level(db, school_id)

    obj = PromotionRule(
        school_id=school_id,
        academic_year=payload.academic_year,
        level=level,
        class_from=payload.class_from,
        min_average=payload.min_average,
        max_failed_subjects=payload.max_failed_subjects,
        min_attendance=payload.min_attendance,
        fees_must_be_paid=payload.fees_must_be_paid,
        exam_required=payload.exam_required,
        repeat_limit=payload.repeat_limit,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/rules", response_model=List[PromotionRuleResponse], tags=["Promotion"])
async def list_promotion_rules(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    level: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List promotion rules for the current school."""
    school_id = tenant["school_id"]
    stmt = select(PromotionRule).where(PromotionRule.school_id == school_id)
    if academic_year:
        stmt = stmt.where(PromotionRule.academic_year == academic_year)
    if level:
        stmt = stmt.where(PromotionRule.level == level)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/rules/{rule_id}", response_model=PromotionRuleResponse, tags=["Promotion"])
async def get_promotion_rule(
    rule_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a promotion rule by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(PromotionRule, rule_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Promotion rule not found")
    return obj


@router.patch("/rules/{rule_id}", response_model=PromotionRuleResponse, tags=["Promotion"])
async def update_promotion_rule(
    rule_id: int,
    payload: PromotionRuleUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a promotion rule. Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(PromotionRule, rule_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Promotion rule not found")

    update_data = payload.model_dump(exclude_unset=True)
    update_data.pop("level", None)
    update_data["level"] = await institution_class_level(db, school_id)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


# ============================================================
# PROMOTION ENGINE RUN
# ============================================================

@router.post("/run", tags=["Promotion"])
async def run_promotion(
    payload: PromotionRunRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Run promotion engine: Year From → Year To (FR-9.2).
    <5s for 1000 students (NFR-1). Role: PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    year_from = payload.year_from
    year_to = payload.year_to

    # Promotion decides on a finished year: the calendar must exist and its year must have ended.
    calendar = await get_effective_calendar(db, school_id, year_from)
    if calendar.effective is None:
        raise HTTPException(
            status_code=409,
            detail=f"No academic calendar is configured for {year_from}; configure it before promotion",
        )
    year_end = calendar.effective.academic_year_end_date
    if year_end >= datetime.now(timezone.utc).date():
        raise HTTPException(
            status_code=409,
            detail=f"Promotion for {year_from} can run only after the academic year ends ({year_end.isoformat()})",
        )

    # Get all active students in year_from
    enrollments = await db.execute(
        select(Enrollment).where(
            and_(
                Enrollment.school_id == school_id,
                Enrollment.academic_year == year_from,
                Enrollment.status == "ACTIVE",
            )
        )
    )
    students_enrollments = enrollments.scalars().all()
    classes = (await db.execute(select(Class).where(Class.school_id == school_id))).scalars().all()

    results = []
    for enrollment in students_enrollments:
        student = await db.get(Student, enrollment.student_id)
        if not student:
            continue
        class_obj = next((item for item in classes if item.id == enrollment.class_id), None)
        if class_obj is None:
            continue

        from app.modules.timetable.visibility import registered_subject_ids
        grade_rows = (await db.execute(
            select(Grade, Assessment).join(
                Assessment, Grade.assessment_id == Assessment.id
            ).where(
                and_(
                    Grade.school_id == school_id,
                    Grade.student_id == enrollment.student_id,
                    Grade.approval_status == "APPROVED",
                    Assessment.academic_year == year_from,
                )
            )
        )).all()
        allowed_subjects = await registered_subject_ids(db, school_id, enrollment.student_id, year_from)
        if allowed_subjects is not None:
            grade_rows = [row for row in grade_rows if row[1].subject_id in allowed_subjects]

        subject_averages = _subject_averages(grade_rows)
        average = sum(subject_averages) / len(subject_averages) if subject_averages else 0.0
        failed_count = sum(1 for value in subject_averages if value < 10)

        attendance_records = await db.execute(
            select(StudentAttendance).where(
                and_(
                    StudentAttendance.school_id == school_id,
                    StudentAttendance.student_id == enrollment.student_id,
                    StudentAttendance.academic_year == year_from,
                )
            )
        )
        att_records = attendance_records.scalars().all()
        if att_records:
            present_pct = sum(1 for a in att_records if a.status == "PRESENT") / len(att_records) * 100
        else:
            present_pct = 100.0

        invoices = await db.execute(
            select(Invoice).where(
                and_(
                    Invoice.school_id == school_id,
                    Invoice.owner_type == "STUDENT",
                    Invoice.student_id == enrollment.student_id,
                    Invoice.academic_year == year_from,
                )
            )
        )
        student_invoices = invoices.scalars().all()
        fees_paid = all(inv.balance <= 0 for inv in student_invoices) if student_invoices else True

        rule = await db.execute(
            select(PromotionRule).where(
                and_(
                    PromotionRule.school_id == school_id,
                    PromotionRule.academic_year == year_from,
                    PromotionRule.level == class_obj.level,
                    func.lower(PromotionRule.class_from) == class_obj.name.lower(),
                )
            )
        )
        rule_obj = rule.scalar_one_or_none()

        decision = "PROMOTED"
        reasons = []

        if rule_obj:
            if average < rule_obj.min_average:
                decision = "REPEAT"
                reasons.append(f"Average {average:.2f} below minimum {rule_obj.min_average}")
            if failed_count > rule_obj.max_failed_subjects:
                decision = "REPEAT"
                reasons.append(f"Failed {failed_count} subjects (max {rule_obj.max_failed_subjects})")
            if present_pct < rule_obj.min_attendance:
                decision = "REPEAT"
                reasons.append(f"Attendance {present_pct:.1f}% below {rule_obj.min_attendance}%")
            if rule_obj.fees_must_be_paid and not fees_paid:
                decision = "BLOCKED"
                reasons.append("Fees not fully paid")

        if not reasons:
            reasons.append("All criteria met")

        candidates = [
            item for item in classes
            if item.level == class_obj.level
            and item.section == class_obj.section
            and (not class_obj.cycle or item.cycle == class_obj.cycle)
        ]
        next_class_name = _next_class_name(candidates, class_obj.name)
        if decision == "PROMOTED" and next_class_name == "GRADUATED":
            decision = "GRADUATED"
            reasons.append("Final class completed")
        class_to = class_obj.name if decision in ("REPEAT", "BLOCKED") else next_class_name

        result = PromotionResult(
            school_id=school_id,
            student_id=enrollment.student_id,
            year_from=year_from,
            year_to=year_to,
            class_from=class_obj.name,
            class_to=class_to,
            average=average,
            decision=decision,
            reason="; ".join(reasons),
        )
        db.add(result)
        results.append(result)

    record_academic_audit(
        db,
        school_id=school_id,
        user_id=current_user["user_id"],
        action="PROMOTION",
        entity="promotion_run",
        entity_id=f"{year_from}->{year_to}",
        academic_year=year_from,
        new_value={"total": len(results)},
    )
    await db.commit()
    for r in results:
        await db.refresh(r)

    promoted = sum(1 for r in results if r.decision == "PROMOTED")
    repeat = sum(1 for r in results if r.decision == "REPEAT")
    blocked = sum(1 for r in results if r.decision == "BLOCKED")

    return {
        "message": f"Promotion run completed: {year_from} → {year_to}",
        "total": len(results),
        "promoted": promoted,
        "repeat": repeat,
        "blocked": blocked,
        "graduated": sum(1 for r in results if r.decision == "GRADUATED"),
        "council": sum(1 for r in results if r.decision == "COUNCIL"),
    }


@router.get("/results", response_model=List[PromotionResultResponse], tags=["Promotion"])
async def list_promotion_results(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    year_from: Optional[str] = Query(None),
    year_to: Optional[str] = Query(None),
    class_id: Optional[str] = Query(None, alias="classFrom"),
    decision: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List promotion results."""
    school_id = tenant["school_id"]
    stmt = select(PromotionResult).where(PromotionResult.school_id == school_id)
    if year_from:
        stmt = stmt.where(PromotionResult.year_from == year_from)
    if year_to:
        stmt = stmt.where(PromotionResult.year_to == year_to)
    if class_id:
        stmt = stmt.where(PromotionResult.class_from == class_id)
    if decision:
        stmt = stmt.where(PromotionResult.decision == decision)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/results/{result_id}", response_model=PromotionResultResponse, tags=["Promotion"])
async def adjust_promotion_result(
    result_id: int,
    payload: PromotionResultAdjustRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Approve/adjust one student's promotion decision with reason (FR-9.12). Role: PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(PromotionResult, result_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Promotion result not found")

    obj.decision = payload.decision
    obj.reason = payload.reason or obj.reason
    obj.approved_by = current_user["user_id"]
    obj.approved_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(obj)

    # Fire-and-forget notification: promotion_decision
    await notify_payload(db, school_id, {
                    "event_type": "promotion_decision",
                    "recipients": [
                        {"type": "student", "id": obj.student_id},
                    ],
                    "variables": {
                        "studentName": obj.student_id,
                        "decision": obj.decision,
                        "reason": obj.reason or "",
                    },
                    "mode": "ordered_fallback",
                })

    return obj


# ============================================================
# TRACK / SERIES CHOICE (Parent/Student)
# ============================================================

@router.post("/track-choice", tags=["Promotion"])
async def track_choice(
    payload: TrackChoiceRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Parent picks Track/Series after promotion (FR-9.7, FR-10.4). Role: PARENT | STUDENT."""
    role = current_user["role"]
    if role not in ("PARENT", "STUDENT"):
        raise HTTPException(status_code=403, detail="Only Parent or Student can choose track")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    student = await db.get(Student, payload.student_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found in your school")

    if role == "STUDENT" and student.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not linked to this student")

    if role == "PARENT":
        parent = await db.scalar(
            select(Parent).where(
                and_(Parent.school_id == school_id, Parent.user_id == user_id)
            )
        )
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent profile not found")
        link = await db.scalar(
            select(ParentLink).where(
                and_(
                    ParentLink.school_id == school_id,
                    ParentLink.parent_id == parent.id,
                    ParentLink.student_id == payload.student_id,
                )
            )
        )
        if link is None:
            raise HTTPException(status_code=403, detail="Not linked to this student")

    track = payload.track.strip().upper()
    if track == "SCIENCE":
        track = "SCIENCES"
    if track not in ("GENERAL", "ARTS", "SCIENCES"):
        raise HTTPException(status_code=422, detail="Invalid track")

    series = payload.series.strip().upper() if payload.series else None
    if track == "GENERAL" and series:
        raise HTTPException(status_code=422, detail="GENERAL track does not use a series")
    if track == "ARTS" and series not in ARTS_SERIES:
        raise HTTPException(status_code=422, detail="Invalid series for ARTS track")
    if track == "SCIENCES" and series not in SCIENCE_SERIES:
        raise HTTPException(status_code=422, detail="Invalid series for SCIENCES track")

    calendar = await get_effective_calendar(db, school_id, payload.year_to)
    if calendar.effective is None:
        raise HTTPException(
            status_code=409,
            detail=f"No academic calendar is configured for {payload.year_to}",
        )

    result = await db.scalar(
        select(PromotionResult)
        .where(
            and_(
                PromotionResult.school_id == school_id,
                PromotionResult.student_id == payload.student_id,
                PromotionResult.year_from == payload.year_from,
                PromotionResult.year_to == payload.year_to,
                PromotionResult.decision.in_(["PROMOTED", "REPEAT"]),
            )
        )
        .order_by(PromotionResult.id.desc())
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Promotion decision not found")

    target_class_name = result.class_to if result.decision == "PROMOTED" else result.class_from
    class_obj = await db.scalar(
        select(Class).where(
            and_(
                Class.school_id == school_id,
                func.lower(Class.name) == func.lower(target_class_name),
            )
        )
    )
    if class_obj is None:
        raise HTTPException(status_code=404, detail="Promotion class not found")

    prior_enrollment = await db.scalar(
        select(Enrollment).where(
            and_(
                Enrollment.school_id == school_id,
                Enrollment.student_id == payload.student_id,
                Enrollment.academic_year == payload.year_from,
            )
        )
    )
    if prior_enrollment is None:
        raise HTTPException(status_code=404, detail="Prior enrollment not found")

    enroll_obj = await db.scalar(
        select(Enrollment).where(
            and_(
                Enrollment.school_id == school_id,
                Enrollment.student_id == payload.student_id,
                Enrollment.academic_year == payload.year_to,
            )
        )
    )
    stream_id = enroll_obj.stream_id if enroll_obj is not None else prior_enrollment.stream_id

    stream = await db.get(Stream, stream_id)
    if stream is None or stream.school_id != school_id:
        raise HTTPException(status_code=404, detail="Stream not found in your school")

    enrolled_count = await db.scalar(
        select(func.count(Enrollment.id)).where(
            and_(
                Enrollment.school_id == school_id,
                Enrollment.stream_id == stream_id,
                Enrollment.academic_year == payload.year_to,
                Enrollment.status == "ACTIVE",
            )
        )
    )
    occupied = enrolled_count or 0
    if enroll_obj is not None:
        occupied -= 1
    if occupied >= stream.capacity:
        raise HTTPException(status_code=409, detail="Stream is full")

    if enroll_obj is None:
        enroll_obj = Enrollment(
            school_id=school_id,
            academic_year=payload.year_to,
            student_id=payload.student_id,
            class_id=class_obj.id,
            stream_id=stream_id,
            cycle=class_obj.cycle or class_obj.level,
            track=track,
            series=series,
            status="ACTIVE",
        )
        db.add(enroll_obj)
    else:
        enroll_obj.track = track
        enroll_obj.series = series

    await db.commit()
    await db.refresh(enroll_obj)
    return {
        "message": f"Track {track} / Series {series or 'N/A'} selected",
        "student_id": payload.student_id,
        "enrollment_id": enroll_obj.id,
        "class_id": enroll_obj.class_id,
        "stream_id": enroll_obj.stream_id,
        "track": enroll_obj.track,
        "series": enroll_obj.series,
    }
