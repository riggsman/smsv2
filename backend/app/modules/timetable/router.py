"""Tenant timetable slots, plus platform create and update for one institution."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.attendance import Timetable, TimetableSlotSwap
from app.db.models.identity import School, Teacher, User
from app.db.models.notifications import InAppNotification
from app.modules.access.academic_year import read_school_academic_year
from app.modules.audit.service import record_academic_audit
from app.modules.timetable.service import (
    SLOT_ADMINS,
    SLOT_VIEWERS,
    accept_swap,
    assert_no_overlap,
    describe_slots,
    notify_user,
    parse_clock,
    reject_platform,
    resolve_teacher,
    stamp,
    teacher_for_user,
)

router = APIRouter()
platform_router = APIRouter()


class SlotCreateRequest(BaseModel):
    academic_year: str = Field(min_length=4, max_length=20)
    day: int = Field(ge=1, le=7)
    start_time: str
    end_time: str
    class_id: int
    stream_id: int
    subject_id: int
    teacher_id: Optional[int] = None
    phone: Optional[str] = None
    contract_number: Optional[str] = None


class PlatformSlotRequest(BaseModel):
    academic_year: str = Field(min_length=4, max_length=20)
    day: int = Field(ge=1, le=7)
    start_time: str
    end_time: str
    class_id: int
    stream_id: int
    subject_id: int
    teacher_id: int


class SwapCreateRequest(BaseModel):
    entry_id: int
    counterpart_entry_id: int
    reason: str = Field(min_length=3, max_length=500)


def _require(current_user: dict, roles: set[str]) -> None:
    reject_platform(current_user)
    if current_user.get("role") not in roles:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


async def _owned(db: AsyncSession, school_id: int, model, object_id: int, label: str):
    row = await db.get(model, object_id)
    if row is None or row.school_id != school_id:
        raise HTTPException(status_code=404, detail=f"{label} not found in your school")
    return row


@router.post("/slots", status_code=201)
async def create_slot(
    payload: SlotCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Tenant admin allocates one lesson for one day. Choose a teacher, or identify one by phone or contract number."""
    _require(current_user, SLOT_ADMINS)
    school_id = tenant["school_id"]
    await _owned(db, school_id, Class, payload.class_id, "Class")
    await _owned(db, school_id, Stream, payload.stream_id, "Stream")
    await _owned(db, school_id, Subject, payload.subject_id, "Subject")
    if payload.teacher_id is not None:
        teacher = await db.get(Teacher, payload.teacher_id)
        if teacher is None or teacher.school_id != school_id:
            raise HTTPException(status_code=404, detail="Teacher not found in your school")
    else:
        teacher = await resolve_teacher(db, school_id, payload.phone, payload.contract_number)
    start = stamp(parse_clock(payload.start_time))
    end = stamp(parse_clock(payload.end_time))
    await assert_no_overlap(
        db,
        school_id=school_id,
        academic_year=payload.academic_year.strip(),
        day=payload.day,
        start=start,
        end=end,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        teacher_id=teacher.id,
    )
    row = Timetable(
        school_id=school_id,
        academic_year=payload.academic_year.strip(),
        day=payload.day,
        period=start.hour * 60 + start.minute,
        start=start,
        end=end,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        subject_id=payload.subject_id,
        teacher_id=teacher.id,
        classroom_id=None,
        swapped=False,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    described = await describe_slots(db, school_id, [row])
    return described[0]


@router.get("/slots")
async def list_slots(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    teacher_id: Optional[int] = Query(None),
    day: Optional[int] = Query(None, ge=1, le=7),
):
    """Teachers see only their own slots. Admin, principal and vice principal can view every teacher or one teacher."""
    reject_platform(current_user)
    school_id = tenant["school_id"]
    role = current_user.get("role")
    stmt = select(Timetable).where(Timetable.school_id == school_id)
    if role == "TEACHER":
        teacher = await teacher_for_user(db, school_id, int(current_user["user_id"]))
        stmt = stmt.where(Timetable.teacher_id == teacher.id)
    elif role in SLOT_VIEWERS:
        if teacher_id is not None:
            stmt = stmt.where(Timetable.teacher_id == teacher_id)
    else:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if academic_year:
        stmt = stmt.where(Timetable.academic_year == academic_year)
    if day is not None:
        stmt = stmt.where(Timetable.day == day)
    stmt = stmt.order_by(Timetable.day, Timetable.start)
    rows = (await db.scalars(stmt)).all()
    return await describe_slots(db, school_id, rows)


@router.get("/swap-targets")
async def swap_targets(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    phone: Optional[str] = Query(None),
    contract_number: Optional[str] = Query(None),
    academic_year: Optional[str] = Query(None),
):
    """A teacher looks up one colleague's slots in order to request a swap."""
    _require(current_user, {"TEACHER"})
    school_id = tenant["school_id"]
    me = await teacher_for_user(db, school_id, int(current_user["user_id"]))
    other = await resolve_teacher(db, school_id, phone, contract_number)
    if other.id == me.id:
        raise HTTPException(status_code=422, detail="Choose another teacher")
    stmt = select(Timetable).where(Timetable.school_id == school_id, Timetable.teacher_id == other.id)
    if academic_year:
        stmt = stmt.where(Timetable.academic_year == academic_year)
    stmt = stmt.order_by(Timetable.day, Timetable.start)
    return await describe_slots(db, school_id, (await db.scalars(stmt)).all())


@router.post("/swaps", status_code=201)
async def request_swap(
    payload: SwapCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, {"TEACHER"})
    school_id = tenant["school_id"]
    me = await teacher_for_user(db, school_id, int(current_user["user_id"]))
    mine = await db.get(Timetable, payload.entry_id)
    theirs = await db.get(Timetable, payload.counterpart_entry_id)
    if mine is None or mine.school_id != school_id or mine.teacher_id != me.id:
        raise HTTPException(status_code=404, detail="Choose one of your own slots")
    if theirs is None or theirs.school_id != school_id or theirs.teacher_id == me.id:
        raise HTTPException(status_code=404, detail="Choose the other teacher's slot")
    if mine.academic_year != theirs.academic_year:
        raise HTTPException(status_code=422, detail="Both slots must be in the same academic year")
    pending = await db.scalar(
        select(TimetableSlotSwap.id).where(
            TimetableSlotSwap.school_id == school_id,
            TimetableSlotSwap.status == "PENDING",
            or_(
                TimetableSlotSwap.requester_entry_id.in_([mine.id, theirs.id]),
                TimetableSlotSwap.counterpart_entry_id.in_([mine.id, theirs.id]),
            ),
        )
    )
    if pending is not None:
        raise HTTPException(status_code=409, detail="One of these slots already has a pending swap")
    swap = TimetableSlotSwap(
        school_id=school_id,
        academic_year=mine.academic_year,
        requester_entry_id=mine.id,
        counterpart_entry_id=theirs.id,
        requester_teacher_id=me.id,
        counterpart_teacher_id=theirs.teacher_id,
        reason=payload.reason.strip(),
        status="PENDING",
    )
    db.add(swap)
    counterpart = await db.get(Teacher, theirs.teacher_id)
    other = await db.get(User, counterpart.user_id) if counterpart is not None else None
    if other is not None:
        await notify_user(
            db,
            school_id=school_id,
            user=other,
            event_type="timetable_swap_requested",
            title="Timetable swap request",
            body=f"A colleague asked to swap a lesson with you. Reason: {payload.reason.strip()}",
        )
    await db.commit()
    await db.refresh(swap)
    return {"id": swap.id, "status": swap.status}


@router.get("/swaps")
async def list_swaps(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    reject_platform(current_user)
    school_id = tenant["school_id"]
    stmt = select(TimetableSlotSwap).where(TimetableSlotSwap.school_id == school_id)
    if current_user.get("role") == "TEACHER":
        me = await teacher_for_user(db, school_id, int(current_user["user_id"]))
        stmt = stmt.where(
            or_(
                TimetableSlotSwap.requester_teacher_id == me.id,
                TimetableSlotSwap.counterpart_teacher_id == me.id,
            )
        )
    elif current_user.get("role") not in SLOT_VIEWERS:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    stmt = stmt.order_by(TimetableSlotSwap.created_at.desc())
    rows = (await db.scalars(stmt)).all()
    return [
        {
            "id": row.id,
            "academic_year": row.academic_year,
            "requester_entry_id": row.requester_entry_id,
            "counterpart_entry_id": row.counterpart_entry_id,
            "requester_teacher_id": row.requester_teacher_id,
            "counterpart_teacher_id": row.counterpart_teacher_id,
            "reason": row.reason,
            "status": row.status,
        }
        for row in rows
    ]


@router.post("/swaps/{swap_id}/accept")
async def accept_slot_swap(
    swap_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, {"TEACHER"})
    school_id = tenant["school_id"]
    me = await teacher_for_user(db, school_id, int(current_user["user_id"]))
    swap = await db.get(TimetableSlotSwap, swap_id)
    if swap is None or swap.school_id != school_id:
        raise HTTPException(status_code=404, detail="Swap request not found")
    if swap.counterpart_teacher_id != me.id:
        raise HTTPException(status_code=403, detail="Only the teacher who was asked can accept this swap")
    if swap.status != "PENDING":
        raise HTTPException(status_code=409, detail="This swap has already been decided")
    await accept_swap(db, swap, int(current_user["user_id"]))
    await db.commit()
    return {"id": swap.id, "status": swap.status}


@router.post("/swaps/{swap_id}/reject")
async def reject_slot_swap(
    swap_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, {"TEACHER"})
    school_id = tenant["school_id"]
    me = await teacher_for_user(db, school_id, int(current_user["user_id"]))
    swap = await db.get(TimetableSlotSwap, swap_id)
    if swap is None or swap.school_id != school_id:
        raise HTTPException(status_code=404, detail="Swap request not found")
    if swap.counterpart_teacher_id != me.id:
        raise HTTPException(status_code=403, detail="Only the teacher who was asked can reject this swap")
    if swap.status != "PENDING":
        raise HTTPException(status_code=409, detail="This swap has already been decided")
    swap.status = "REJECTED"
    from datetime import datetime, timezone
    swap.decided_at = datetime.now(timezone.utc)
    await db.commit()
    return {"id": swap.id, "status": swap.status}


@router.get("/notifications")
async def list_in_app_notifications(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    reject_platform(current_user)
    rows = (
        await db.scalars(
            select(InAppNotification)
            .where(
                InAppNotification.school_id == tenant["school_id"],
                InAppNotification.user_id == int(current_user["user_id"]),
            )
            .order_by(InAppNotification.created_at.desc())
            .limit(30)
        )
    ).all()
    return [
        {"id": row.id, "title": row.title, "body": row.body, "event_type": row.event_type, "created_at": row.created_at.isoformat()}
        for row in rows
    ]


def _require_platform_admin(current_user: dict) -> None:
    if current_user.get("user_type") != "PLATFORM" or current_user.get("role") not in (
        "SUPER_ADMIN",
        "PLATFORM_ADMIN",
    ):
        raise HTTPException(status_code=403, detail="Platform administrator access required")


async def _platform_school(db: AsyncSession, school_id: int) -> School:
    school = await db.get(School, school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    return school


async def _apply_slot(
    db: AsyncSession,
    school_id: int,
    payload: PlatformSlotRequest,
    existing: Optional[Timetable],
    user_id: int,
) -> dict:
    await _owned(db, school_id, Class, payload.class_id, "Class")
    await _owned(db, school_id, Stream, payload.stream_id, "Stream")
    await _owned(db, school_id, Subject, payload.subject_id, "Subject")
    teacher = await db.get(Teacher, payload.teacher_id)
    if teacher is None or teacher.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher not found in this institution")
    start = stamp(parse_clock(payload.start_time))
    end = stamp(parse_clock(payload.end_time))
    year = payload.academic_year.strip()
    await assert_no_overlap(
        db,
        school_id=school_id,
        academic_year=year,
        day=payload.day,
        start=start,
        end=end,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        teacher_id=teacher.id,
        ignore_ids={existing.id} if existing is not None else None,
    )
    created = existing is None
    row = existing or Timetable(school_id=school_id, classroom_id=None, swapped=False)
    before = None if created else {
        "academic_year": row.academic_year,
        "day": row.day,
        "class_id": row.class_id,
        "stream_id": row.stream_id,
        "subject_id": row.subject_id,
        "teacher_id": row.teacher_id,
    }
    row.academic_year = year
    row.day = payload.day
    row.period = start.hour * 60 + start.minute
    row.start = start
    row.end = end
    row.class_id = payload.class_id
    row.stream_id = payload.stream_id
    row.subject_id = payload.subject_id
    if not created and row.teacher_id != teacher.id:
        row.swapped = False
    row.teacher_id = teacher.id
    if created:
        db.add(row)
    await db.flush()
    record_academic_audit(
        db,
        school_id=school_id,
        user_id=user_id,
        action="TIMETABLE_SLOT_CREATE" if created else "TIMETABLE_SLOT_UPDATE",
        entity="timetable",
        entity_id=str(row.id),
        academic_year=year,
        old_value=before,
        new_value={
            "day": payload.day,
            "start": payload.start_time,
            "end": payload.end_time,
            "class_id": payload.class_id,
            "stream_id": payload.stream_id,
            "subject_id": payload.subject_id,
            "teacher_id": teacher.id,
        },
    )
    await db.commit()
    await db.refresh(row)
    return (await describe_slots(db, school_id, [row]))[0]


@platform_router.get("/institutions/{school_id}/timetable/options")
async def platform_timetable_options(
    school_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    await _platform_school(db, school_id)
    classes = (await db.scalars(select(Class).where(Class.school_id == school_id).order_by(Class.name))).all()
    streams = (await db.scalars(select(Stream).where(Stream.school_id == school_id).order_by(Stream.name))).all()
    subjects = (await db.scalars(select(Subject).where(Subject.school_id == school_id).order_by(Subject.name))).all()
    teachers = (await db.scalars(select(Teacher).where(Teacher.school_id == school_id))).all()
    users = {
        user.id: user.name
        for user in (
            await db.scalars(select(User).where(User.id.in_([item.user_id for item in teachers] or [0])))
        ).all()
    }
    return {
        "academic_year": await read_school_academic_year(db, school_id),
        "classes": [{"id": item.id, "name": item.name} for item in classes],
        "streams": [{"id": item.id, "name": item.name} for item in streams],
        "subjects": [{"id": item.id, "name": item.name} for item in subjects],
        "teachers": [
            {"id": item.id, "name": users.get(item.user_id) or f"Teacher {item.id}"}
            for item in sorted(teachers, key=lambda item: users.get(item.user_id) or "")
        ],
    }


@platform_router.get("/institutions/{school_id}/timetable")
async def platform_list_slots(
    school_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    academic_year: Optional[str] = Query(None),
):
    _require_platform_admin(current_user)
    await _platform_school(db, school_id)
    stmt = select(Timetable).where(Timetable.school_id == school_id)
    if academic_year:
        stmt = stmt.where(Timetable.academic_year == academic_year.strip())
    stmt = stmt.order_by(Timetable.day, Timetable.start)
    return await describe_slots(db, school_id, (await db.scalars(stmt)).all())


@platform_router.post("/institutions/{school_id}/timetable", status_code=201)
async def platform_create_slot(
    school_id: int,
    payload: PlatformSlotRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    await _platform_school(db, school_id)
    return await _apply_slot(db, school_id, payload, None, int(current_user["user_id"]))


@platform_router.patch("/institutions/{school_id}/timetable/{slot_id}")
async def platform_update_slot(
    school_id: int,
    slot_id: int,
    payload: PlatformSlotRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    await _platform_school(db, school_id)
    row = await db.get(Timetable, slot_id)
    if row is None or row.school_id != school_id:
        raise HTTPException(status_code=404, detail="Timetable lesson not found")
    return await _apply_slot(db, school_id, payload, row, int(current_user["user_id"]))
