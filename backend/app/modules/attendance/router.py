"""Attendance & Timetable module - student attendance, teacher attendance, timetable generator."""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, or_
from typing import List, Optional
from datetime import datetime, timezone, timedelta

from app.core.database import get_db
from app.modules.family_portal.scope import family_placements, family_student_ids
from app.core.config import settings
from app.modules.notifications.dispatch import notify_payload
from app.core.security import get_current_user, require_roles
from app.core.tenant import get_tenant_context
from app.db.models.identity import User, Teacher, Student, Parent, ParentLink
from app.db.models.attendance import StudentAttendance, TeacherAttendance, Timetable, TimetableSettings
from app.db.models.academic_structure import Class, Stream, Subject, Classroom, StreamAssignment
from app.db.models.enrollment import Enrollment
from app.db.models.teachers import TeacherAssignment
from app.schemas.attendance import (
    StudentAttendanceCreateRequest,
    StudentAttendanceUpdateRequest,
    TeacherAttendanceCreateRequest,
    TeacherAttendanceUpdateRequest,
    TimetableSettingsCreateRequest,
    TimetableSettingsUpdateRequest,
    TimetableEntryCreateRequest,
    TimetableEntryUpdateRequest,
    TimetablePublishRequest,
    TimetableGenerateRequest,
    StudentAttendanceResponse,
    TeacherAttendanceResponse,
    TimetableSettingsResponse,
    TimetableEntryResponse,
)

router = APIRouter()

_ATTENDANCE_OVERSIGHT = {"SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "PROPRIETOR"}


async def _attendance_teacher_scope(
    db: AsyncSession,
    current_user: dict,
    school_id: int,
) -> Optional[int]:
    """None shows the school. An id limits the list to that teacher."""
    role = current_user["role"]
    if role in _ATTENDANCE_OVERSIGHT or role in ("STUDENT", "PARENT", "FORM_MASTER"):
        return None
    if role != "TEACHER":
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    teacher = await db.scalar(
        select(Teacher).where(and_(Teacher.user_id == current_user["user_id"], Teacher.school_id == school_id))
    )
    return teacher.id if teacher is not None else -1


def _recipient(
    recipient_type: str,
    profile_id: int,
    name: str,
    phone: Optional[str],
    email: Optional[str],
    language: Optional[str],
) -> dict:
    return {
        "type": recipient_type,
        "id": profile_id,
        "name": name,
        "phone": phone,
        "email": email,
        "language": language or "FR",
    }


async def _parent_recipients(db: AsyncSession, school_id: int, student_ids: List[int]) -> List[dict]:
    if not student_ids:
        return []
    rows = (await db.execute(
        select(Parent, User)
        .join(ParentLink, ParentLink.parent_id == Parent.id)
        .join(User, User.id == Parent.user_id)
        .where(
            Parent.school_id == school_id,
            ParentLink.school_id == school_id,
            ParentLink.student_id.in_(student_ids),
        )
        .distinct()
    )).all()
    return [
        _recipient("parent", parent.id, parent.name, parent.phone or user.phone, user.email, user.language)
        for parent, user in rows
    ]


# ============================================================
# STUDENT ATTENDANCE
# ============================================================

@router.post("/student", response_model=StudentAttendanceResponse, status_code=201, tags=["Attendance"])
async def mark_student_attendance(
    payload: StudentAttendanceCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Mark student attendance. Teacher-scoped (FR-3.5, FR-6.1)."""
    if current_user["role"] not in ("TEACHER", "FORM_MASTER", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    objects = {}
    for model, obj_id, name in [
        (Student, payload.student_id, "student"),
        (Class, payload.class_id, "class"),
        (Stream, payload.stream_id, "stream"),
        (Subject, payload.subject_id, "subject"),
    ]:
        obj = await db.get(model, obj_id)
        if not obj or obj.school_id != school_id:
            raise HTTPException(status_code=404, detail=f"{name} not found in your school")
        objects[name] = obj

    # Teacher scope: only assigned streams (FR-3.5)
    if current_user["role"] == "TEACHER":
        teacher = await db.execute(select(Teacher).where(and_(
            Teacher.user_id == current_user["user_id"],
            Teacher.school_id == school_id,
        )))
        teacher_obj = teacher.scalar_one_or_none()
        if not teacher_obj:
            raise HTTPException(status_code=404, detail="Teacher profile not found")

        assignment = await db.execute(select(TeacherAssignment).where(
            and_(
                TeacherAssignment.school_id == school_id,
                TeacherAssignment.teacher_id == teacher_obj.id,
                TeacherAssignment.class_id == payload.class_id,
                TeacherAssignment.stream_id == payload.stream_id,
                TeacherAssignment.subject_id == payload.subject_id,
            )
        ))
        if not assignment.scalar_one_or_none():
            raise HTTPException(status_code=403, detail="Not assigned to this class + stream + subject")

    # Check for existing attendance on same date (FR-6.6 - same day edit only)
    existing = await db.execute(select(StudentAttendance).where(
        and_(
            StudentAttendance.school_id == school_id,
            StudentAttendance.student_id == payload.student_id,
            StudentAttendance.subject_id == payload.subject_id,
            StudentAttendance.date == payload.date,
        )
    ))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Attendance already marked for this student on this date")

    obj = StudentAttendance(
        school_id=school_id,
        academic_year=payload.academic_year,
        student_id=payload.student_id,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        subject_id=payload.subject_id,
        teacher_id=payload.teacher_id,
        date=payload.date,
        status=payload.status,
        reason=payload.reason,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)

    if payload.status == "ABSENT":
        recipients = await _parent_recipients(db, school_id, [payload.student_id])
        class_obj = objects["class"]
        stream = objects["stream"]
        class_display = class_obj.name if stream is None else f"{class_obj.name} - {stream.name}"
        await notify_payload(db, school_id, {
            "event_type": "absence_recorded",
            "recipients": recipients,
            "variables": {
                "studentName": objects["student"].name,
                "subject": objects["subject"].name,
                "classDisplay": class_display,
                "date": payload.date,
                "reason": payload.reason or "",
            },
            "mode": "ordered_fallback",
        })

    return obj


@router.get("/student", response_model=List[StudentAttendanceResponse], tags=["Attendance"])
async def list_student_attendance(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    student_id: Optional[int] = Query(None),
    class_id: Optional[int] = Query(None),
    stream_id: Optional[int] = Query(None),
    date: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List student attendance for the current school."""
    school_id = tenant["school_id"]
    teacher_scope = await _attendance_teacher_scope(db, current_user, school_id)
    allowed_ids = await family_student_ids(db, school_id, current_user)
    if allowed_ids is not None and student_id is not None and student_id not in allowed_ids:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    stmt = select(StudentAttendance).where(StudentAttendance.school_id == school_id)
    if teacher_scope is not None:
        stmt = stmt.where(StudentAttendance.teacher_id == teacher_scope)
    if allowed_ids is not None:
        stmt = stmt.where(StudentAttendance.student_id.in_(allowed_ids or [-1]))
    if student_id:
        stmt = stmt.where(StudentAttendance.student_id == student_id)
    if class_id:
        stmt = stmt.where(StudentAttendance.class_id == class_id)
    if stream_id:
        stmt = stmt.where(StudentAttendance.stream_id == stream_id)
    if date:
        stmt = stmt.where(StudentAttendance.date == date)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/student/{attendance_id}", response_model=StudentAttendanceResponse, tags=["Attendance"])
async def update_student_attendance(
    attendance_id: int,
    payload: StudentAttendanceUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update student attendance. Same-day edit only unless principal approval (FR-6.6)."""
    if current_user["role"] not in ("TEACHER", "FORM_MASTER", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(StudentAttendance, attendance_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Attendance record not found")

    # Teacher can only edit same-day (FR-6.6)
    if current_user["role"] == "TEACHER":
        if obj.date.date() != datetime.now(timezone.utc).date():
            raise HTTPException(status_code=403, detail="Can only edit attendance on the same day")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


# ============================================================
# TEACHER ATTENDANCE
# ============================================================

@router.post("/teacher", response_model=TeacherAttendanceResponse, status_code=201, tags=["Attendance"])
async def mark_teacher_attendance(
    payload: TeacherAttendanceCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Mark teacher attendance. Role: SCHOOL_ADMIN | PRINCIPAL (FR-6.7)."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    teacher = await db.get(Teacher, payload.teacher_id)
    if not teacher or teacher.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher not found in your school")

    obj = TeacherAttendance(
        school_id=school_id,
        date=payload.date,
        teacher_id=payload.teacher_id,
        status=payload.status,
        check_in=payload.check_in,
        check_out=payload.check_out,
        taught_periods=payload.taught_periods,
        missed_periods=payload.missed_periods,
        reason=payload.reason,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)

    # Flag if teacher absent and has scheduled periods (FR-6.8)
    if payload.status == "ABSENT":
        # In production: notify principal to assign substitute
        pass

    return obj


@router.get("/teacher", response_model=List[TeacherAttendanceResponse], tags=["Attendance"])
async def list_teacher_attendance(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    teacher_id: Optional[int] = Query(None),
    date: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List teacher attendance for the current school."""
    school_id = tenant["school_id"]
    teacher_scope = await _attendance_teacher_scope(db, current_user, school_id)
    stmt = select(TeacherAttendance).where(TeacherAttendance.school_id == school_id)
    if teacher_scope is not None:
        stmt = stmt.where(TeacherAttendance.teacher_id == teacher_scope)
    if teacher_id:
        stmt = stmt.where(TeacherAttendance.teacher_id == teacher_id)
    if date:
        stmt = stmt.where(TeacherAttendance.date == date)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/teacher/{attendance_id}", response_model=TeacherAttendanceResponse, tags=["Attendance"])
async def update_teacher_attendance(
    attendance_id: int,
    payload: TeacherAttendanceUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update teacher attendance. Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(TeacherAttendance, attendance_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher attendance record not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


# ============================================================
# TIMETABLE SETTINGS
# ============================================================

@router.post("/timetable/settings", response_model=TimetableSettingsResponse, status_code=201, tags=["Timetable"])
async def create_timetable_settings(
    payload: TimetableSettingsCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Configure timetable settings. Role: tenant administrator."""
    if current_user.get("user_type") == "PLATFORM" or current_user["role"] not in ("SCHOOL_ADMIN", "INSTITUTION_ADMIN"):
        raise HTTPException(status_code=403, detail="Only the institution administrator can configure the timetable")

    school_id = tenant["school_id"]

    obj = TimetableSettings(
        school_id=school_id,
        academic_year=payload.academic_year,
        school_days=payload.school_days,
        periods_per_day=payload.periods_per_day,
        start_time=payload.start_time,
        end_time=payload.end_time,
        break_time=payload.break_time,
        lunch_time=payload.lunch_time,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/timetable/settings", response_model=List[TimetableSettingsResponse], tags=["Timetable"])
async def list_timetable_settings(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List timetable settings for the current school."""
    school_id = tenant["school_id"]
    stmt = select(TimetableSettings).where(TimetableSettings.school_id == school_id)
    if academic_year:
        stmt = stmt.where(TimetableSettings.academic_year == academic_year)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


# ============================================================
# TIMETABLE GENERATE (Auto, conflict-free)
# ============================================================

@router.post("/timetable/generate", tags=["Timetable"])
async def generate_timetable(
    payload: TimetableGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Auto-generate draft timetable from teacher_assignments + stream_assignments + classrooms.
    Conflict-free: no teacher double-book, no classroom double-book, no stream 2 subjects same period (FR-7.2, FR-7.3).
    Role: tenant administrator."""
    if current_user.get("user_type") == "PLATFORM" or current_user["role"] not in ("SCHOOL_ADMIN", "INSTITUTION_ADMIN"):
        raise HTTPException(status_code=403, detail="Only the institution administrator can configure the timetable")

    school_id = tenant["school_id"]
    academic_year = payload.academic_year

    # Get stream assignments for the year
    stream_assignments = await db.execute(select(StreamAssignment).where(
        and_(
            StreamAssignment.school_id == school_id,
            StreamAssignment.academic_year == academic_year,
        )
    ))
    assignments = stream_assignments.scalars().all()

    # Get teacher assignments
    teacher_assignments = await db.execute(select(TeacherAssignment).where(
        and_(
            TeacherAssignment.school_id == school_id,
            TeacherAssignment.academic_year == academic_year,
        )
    ))
    teacher_assignments_list = teacher_assignments.scalars().all()

    # Get classrooms
    classrooms = await db.execute(select(Classroom).where(Classroom.school_id == school_id))
    classroom_list = classrooms.scalars().all()

    if not assignments or not teacher_assignments_list or not classroom_list:
        raise HTTPException(status_code=400, detail="Insufficient data to generate timetable")

    # Get timetable settings for periods per day
    settings = await db.execute(select(TimetableSettings).where(
        and_(
            TimetableSettings.school_id == school_id,
            TimetableSettings.academic_year == academic_year,
        )
    ))
    settings_obj = settings.scalar_one_or_none()
    periods_per_day = settings_obj.periods_per_day if settings_obj else 7

    # Simple greedy algorithm: assign subjects to slots avoiding conflicts
    generated = []
    used_teacher_slots = set()  # (day, period, teacher_id)
    used_classroom_slots = set()  # (day, period, classroom_id)
    used_stream_slots = set()  # (day, period, stream_id)

    day = 1
    period = 1
    classroom_idx = 0

    for sa in assignments:
        # Find teacher for this class+stream+subject combination
        # For simplicity, assign first available teacher
        ta = next((t for t in teacher_assignments_list
                   if t.class_id == sa.class_id and t.stream_id == sa.stream_id), None)
        if not ta:
            continue

        # Find next available slot
        placed = False
        for d in range(1, 6):  # Mon-Fri
            for p in range(1, periods_per_day + 1):
                slot_key_teacher = (d, p, ta.teacher_id)
                slot_key_classroom = (d, p, classroom_list[classroom_idx % len(classroom_list)].id)
                slot_key_stream = (d, p, sa.stream_id)

                if slot_key_teacher not in used_teacher_slots and \
                   slot_key_classroom not in used_classroom_slots and \
                   slot_key_stream not in used_stream_slots:
                    used_teacher_slots.add(slot_key_teacher)
                    used_classroom_slots.add(slot_key_classroom)
                    used_stream_slots.add(slot_key_stream)

                    entry = Timetable(
                        school_id=school_id,
                        academic_year=academic_year,
                        day=d,
                        period=p,
                        start=datetime.now(timezone.utc),
                        end=datetime.now(timezone.utc),
                        class_id=sa.class_id,
                        stream_id=sa.stream_id,
                        subject_id=ta.subject_id,
                        teacher_id=ta.teacher_id,
                        classroom_id=classroom_list[classroom_idx % len(classroom_list)].id,
                    )
                    db.add(entry)
                    generated.append(entry)
                    classroom_idx += 1
                    placed = True
                    break
            if placed:
                break

    await db.commit()
    return {"message": f"Timetable draft generated with {len(generated)} entries", "entries_generated": len(generated)}


@router.post("/timetable/entries", response_model=TimetableEntryResponse, status_code=201, tags=["Timetable"])
async def create_timetable_entry(
    payload: TimetableEntryCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create a timetable entry manually. Role: tenant administrator."""
    if current_user.get("user_type") == "PLATFORM" or current_user["role"] not in ("SCHOOL_ADMIN", "INSTITUTION_ADMIN"):
        raise HTTPException(status_code=403, detail="Only the institution administrator can configure the timetable")

    school_id = tenant["school_id"]

    # Verify all entities belong to school
    for model, obj_id, name in [
        (Class, payload.class_id, "class"),
        (Stream, payload.stream_id, "stream"),
        (Subject, payload.subject_id, "subject"),
        (Teacher, payload.teacher_id, "teacher"),
        (Classroom, payload.classroom_id, "classroom"),
    ]:
        obj = await db.get(model, obj_id)
        if not obj or obj.school_id != school_id:
            raise HTTPException(status_code=404, detail=f"{name} not found in your school")

    # Conflict detection (FR-7.3)
    # Teacher cannot be in 2 places same period
    teacher_conflict = await db.execute(select(Timetable).where(
        and_(
            Timetable.school_id == school_id,
            Timetable.academic_year == payload.academic_year,
            Timetable.day == payload.day,
            Timetable.period == payload.period,
            Timetable.teacher_id == payload.teacher_id,
        )
    ))
    if teacher_conflict.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Teacher already assigned at this time slot")

    # Classroom cannot be double-booked
    classroom_conflict = await db.execute(select(Timetable).where(
        and_(
            Timetable.school_id == school_id,
            Timetable.academic_year == payload.academic_year,
            Timetable.day == payload.day,
            Timetable.period == payload.period,
            Timetable.classroom_id == payload.classroom_id,
        )
    ))
    if classroom_conflict.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Classroom already booked at this time slot")

    # Stream cannot have 2 subjects same period
    stream_conflict = await db.execute(select(Timetable).where(
        and_(
            Timetable.school_id == school_id,
            Timetable.academic_year == payload.academic_year,
            Timetable.day == payload.day,
            Timetable.period == payload.period,
            Timetable.stream_id == payload.stream_id,
        )
    ))
    if stream_conflict.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Stream already has a subject at this time slot")

    from app.modules.timetable.service import assert_no_overlap
    await assert_no_overlap(
        db,
        school_id=school_id,
        academic_year=payload.academic_year,
        day=payload.day,
        start=payload.start,
        end=payload.end,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        teacher_id=payload.teacher_id,
    )

    obj = Timetable(
        school_id=school_id,
        academic_year=payload.academic_year,
        day=payload.day,
        period=payload.period,
        start=payload.start,
        end=payload.end,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        subject_id=payload.subject_id,
        teacher_id=payload.teacher_id,
        classroom_id=payload.classroom_id,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/timetable/entries", response_model=List[TimetableEntryResponse], tags=["Timetable"])
async def list_timetable_entries(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    class_id: Optional[int] = Query(None),
    stream_id: Optional[int] = Query(None),
    teacher_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List timetable entries for the current school. Platform administrators are excluded."""
    if current_user.get("user_type") == "PLATFORM":
        raise HTTPException(status_code=403, detail="Platform administrators cannot view a school's timetable")
    school_id = tenant["school_id"]
    teacher_scope = await _attendance_teacher_scope(db, current_user, school_id)
    allowed_ids = await family_student_ids(db, school_id, current_user)
    stmt = select(Timetable).where(Timetable.school_id == school_id)
    if teacher_scope is not None:
        stmt = stmt.where(Timetable.teacher_id == teacher_scope)
    if allowed_ids is not None:
        placements = await family_placements(db, school_id, allowed_ids)
        if not placements:
            return []
        stmt = stmt.where(or_(*[
            and_(Timetable.class_id == class_id, Timetable.stream_id == stream_id, Timetable.academic_year == year)
            for class_id, stream_id, year in placements
        ]))
    if academic_year:
        stmt = stmt.where(Timetable.academic_year == academic_year)
    if class_id:
        stmt = stmt.where(Timetable.class_id == class_id)
    if stream_id:
        stmt = stmt.where(Timetable.stream_id == stream_id)
    if teacher_id:
        stmt = stmt.where(Timetable.teacher_id == teacher_id)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    rows = result.scalars().all()
    if allowed_ids is not None:
        from app.db.models.academic_structure import Subject
        from app.modules.timetable.visibility import lesson_visible, scope_for_student
        scopes = [await scope_for_student(db, school_id, student_id) for student_id in allowed_ids]
        subject_ids = {row.subject_id for row in rows}
        codes = {}
        if subject_ids:
            subjects = (await db.scalars(select(Subject).where(Subject.id.in_(subject_ids)))).all()
            codes = {subject.id: subject.code for subject in subjects}
        rows = [
            row for row in rows
            if any(lesson_visible(scope, row, codes.get(row.subject_id)) for scope in scopes)
        ]
    return rows


@router.post("/timetable/publish", tags=["Timetable"])
async def publish_timetable(
    payload: TimetablePublishRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Publish timetable and notify students + teachers (FR-7.4, FR-7.7)."""
    if current_user.get("user_type") == "PLATFORM" or current_user["role"] not in ("SCHOOL_ADMIN", "INSTITUTION_ADMIN"):
        raise HTTPException(status_code=403, detail="Only the institution administrator can configure the timetable")

    school_id = tenant["school_id"]
    student_rows = (await db.execute(
        select(Student, User)
        .join(User, User.id == Student.user_id)
        .join(Enrollment, Enrollment.student_id == Student.id)
        .where(
            Enrollment.school_id == school_id,
            Enrollment.academic_year == payload.academic_year,
            Enrollment.status == "ACTIVE",
            Student.school_id == school_id,
            Student.status == "ACTIVE",
        )
        .distinct()
    )).all()
    student_ids = [student.id for student, _ in student_rows]

    teacher_rows = (await db.execute(
        select(Teacher, User)
        .join(User, User.id == Teacher.user_id)
        .join(TeacherAssignment, TeacherAssignment.teacher_id == Teacher.id)
        .where(
            TeacherAssignment.school_id == school_id,
            TeacherAssignment.academic_year == payload.academic_year,
            Teacher.school_id == school_id,
            Teacher.status == "ACTIVE",
        )
        .distinct()
    )).all()

    recipients = []
    for student, user in student_rows:
        recipients.append(_recipient(
            "student", student.id, student.name, user.phone, user.email, user.language
        ))
    for teacher, user in teacher_rows:
        recipients.append(_recipient(
            "teacher",
            teacher.id,
            user.name,
            teacher.phone or user.phone,
            teacher.email or user.email,
            user.language,
        ))
    recipients.extend(await _parent_recipients(db, school_id, student_ids))

    await notify_payload(db, school_id, {
        "event_type": "timetable_changed",
        "recipients": recipients,
        "variables": {
            "classDisplay": "All Classes",
            "academicYear": payload.academic_year,
        },
        "mode": "broadcast",
    })

    return {
        "message": f"Timetable published for {payload.academic_year}",
        "published_by": current_user["user_id"],
        "published_at": datetime.now(timezone.utc).isoformat(),
    }
