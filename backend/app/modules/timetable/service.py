"""Day-by-day timetable slots and teacher slot swaps for one school."""

from datetime import datetime, time, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.attendance import Timetable, TimetableSlotSwap
from app.db.models.identity import InstitutionMembership, Teacher, User
from app.db.models.notifications import InAppNotification, NotificationLog
from app.modules.audit.service import record_academic_audit

SLOT_ADMINS = {"SCHOOL_ADMIN", "INSTITUTION_ADMIN"}
SLOT_VIEWERS = SLOT_ADMINS | {"PRINCIPAL", "VICE_PRINCIPAL"}
ADMIN_NOTICE_ROLES = SLOT_VIEWERS


def reject_platform(current_user: dict) -> None:
    if current_user.get("user_type") == "PLATFORM":
        raise HTTPException(status_code=403, detail="Platform administrators cannot view a school's timetable")


def parse_clock(value: str) -> time:
    text = (value or "").strip()
    try:
        parts = text.split(":")
        if len(parts) < 2:
            raise ValueError
        clock = time(int(parts[0]), int(parts[1]))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Times must use HH:MM")
    return clock


def stamp(clock: time) -> datetime:
    return datetime(2000, 1, 1, clock.hour, clock.minute, tzinfo=timezone.utc)


def clock_text(value: datetime) -> str:
    return value.strftime("%H:%M")


def overlaps(start: datetime, end: datetime, other_start: datetime, other_end: datetime) -> bool:
    return start.time() < other_end.time() and other_start.time() < end.time()


async def assert_no_overlap(
    db: AsyncSession,
    *,
    school_id: int,
    academic_year: str,
    day: int,
    start: datetime,
    end: datetime,
    class_id: int,
    stream_id: int,
    teacher_id: int,
    ignore_ids: Optional[set[int]] = None,
) -> None:
    if start.time() >= end.time():
        raise HTTPException(status_code=422, detail="The slot end must be after the start")
    rows = (
        await db.scalars(
            select(Timetable).where(
                Timetable.school_id == school_id,
                Timetable.academic_year == academic_year,
                Timetable.day == day,
            )
        )
    ).all()
    skipped = ignore_ids or set()
    for row in rows:
        if row.id in skipped or not overlaps(start, end, row.start, row.end):
            continue
        if row.class_id == class_id and row.stream_id == stream_id:
            raise HTTPException(
                status_code=409,
                detail="This class already has a lesson at that time",
            )
        if row.teacher_id == teacher_id:
            raise HTTPException(
                status_code=409,
                detail="This teacher already has a lesson at that time",
            )


async def resolve_teacher(
    db: AsyncSession,
    school_id: int,
    phone: Optional[str],
    contract_number: Optional[str],
) -> Teacher:
    phone_text = (phone or "").strip()
    contract_text = (contract_number or "").strip()
    if not phone_text and not contract_text:
        raise HTTPException(status_code=422, detail="Provide a phone number or a contract number")
    stmt = select(Teacher).join(User, User.id == Teacher.user_id).where(Teacher.school_id == school_id)
    if phone_text:
        stmt = stmt.where(or_(Teacher.phone == phone_text, User.phone == phone_text))
    if contract_text:
        stmt = stmt.where(Teacher.contract_number == contract_text)
    matches = (await db.scalars(stmt)).all()
    if not matches:
        raise HTTPException(status_code=404, detail="No teacher in this school matches those details")
    if len(matches) > 1:
        raise HTTPException(status_code=409, detail="More than one teacher matches. Provide both phone and contract number")
    return matches[0]


async def teacher_for_user(db: AsyncSession, school_id: int, user_id: int) -> Teacher:
    teacher = await db.scalar(
        select(Teacher).where(Teacher.school_id == school_id, Teacher.user_id == user_id)
    )
    if teacher is None:
        raise HTTPException(status_code=403, detail="Teacher profile required")
    return teacher


def slot_payload(row: Timetable, class_name: str, stream_name: str, subject_name: str, teacher_name: str) -> dict:
    return {
        "id": row.id,
        "academic_year": row.academic_year,
        "day": row.day,
        "start": clock_text(row.start),
        "end": clock_text(row.end),
        "class_id": row.class_id,
        "class_name": class_name,
        "stream_id": row.stream_id,
        "stream_name": stream_name,
        "subject_id": row.subject_id,
        "subject_name": subject_name,
        "teacher_id": row.teacher_id,
        "teacher_name": teacher_name,
        "swapped": bool(row.swapped),
    }


async def describe_slots(db: AsyncSession, school_id: int, rows: list[Timetable]) -> list[dict]:
    if not rows:
        return []
    classes = {item.id: item.name for item in (await db.scalars(select(Class).where(Class.school_id == school_id))).all()}
    streams = {item.id: item.name for item in (await db.scalars(select(Stream).where(Stream.school_id == school_id))).all()}
    subjects = {item.id: item.name for item in (await db.scalars(select(Subject).where(Subject.school_id == school_id))).all()}
    teachers = (await db.scalars(select(Teacher).where(Teacher.school_id == school_id))).all()
    users = {
        user.id: user.name
        for user in (
            await db.scalars(select(User).where(User.id.in_([item.user_id for item in teachers] or [0])))
        ).all()
    }
    names = {teacher.id: users.get(teacher.user_id) or f"Teacher {teacher.id}" for teacher in teachers}
    return [
        slot_payload(
            row,
            classes.get(row.class_id) or f"Class {row.class_id}",
            streams.get(row.stream_id) or f"Stream {row.stream_id}",
            subjects.get(row.subject_id) or f"Subject {row.subject_id}",
            names.get(row.teacher_id) or f"Teacher {row.teacher_id}",
        )
        for row in rows
    ]


async def notify_user(
    db: AsyncSession,
    *,
    school_id: int,
    user: User,
    event_type: str,
    title: str,
    body: str,
) -> None:
    db.add(
        InAppNotification(
            school_id=school_id,
            user_id=user.id,
            event_type=event_type,
            title=title,
            body=body,
        )
    )
    db.add(
        NotificationLog(
            school_id=school_id,
            event_type=event_type,
            recipient_type=(user.role or "user").lower(),
            recipient_id=user.id,
            channel="inapp",
            status="sent",
        )
    )


async def notify_administration(
    db: AsyncSession,
    *,
    school_id: int,
    title: str,
    body: str,
) -> None:
    users = (
        await db.scalars(
            select(User)
            .join(InstitutionMembership, InstitutionMembership.user_id == User.id)
            .where(
                InstitutionMembership.school_id == school_id,
                InstitutionMembership.status == "ACTIVE",
                User.role.in_(ADMIN_NOTICE_ROLES),
                User.user_type != "PLATFORM",
            )
        )
    ).all()
    seen = set()
    for user in users:
        if user.id in seen:
            continue
        seen.add(user.id)
        await notify_user(
            db,
            school_id=school_id,
            user=user,
            event_type="timetable_slot_swapped",
            title=title,
            body=body,
        )


def _entry_label(row: Timetable) -> str:
    days = ["", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    day = days[row.day] if 0 < row.day < len(days) else f"Day {row.day}"
    return f"{day} {clock_text(row.start)}-{clock_text(row.end)}"


async def accept_swap(db: AsyncSession, swap: TimetableSlotSwap, actor_id: int) -> None:
    first = await db.get(Timetable, swap.requester_entry_id)
    second = await db.get(Timetable, swap.counterpart_entry_id)
    if first is None or second is None or first.school_id != swap.school_id or second.school_id != swap.school_id:
        raise HTTPException(status_code=404, detail="One of the timetable slots no longer exists")
    if first.teacher_id != swap.requester_teacher_id or second.teacher_id != swap.counterpart_teacher_id:
        raise HTTPException(status_code=409, detail="These slots have already changed")
    ignore = {first.id, second.id}
    await assert_no_overlap(
        db,
        school_id=swap.school_id,
        academic_year=second.academic_year,
        day=second.day,
        start=second.start,
        end=second.end,
        class_id=second.class_id,
        stream_id=second.stream_id,
        teacher_id=first.teacher_id,
        ignore_ids=ignore,
    )
    await assert_no_overlap(
        db,
        school_id=swap.school_id,
        academic_year=first.academic_year,
        day=first.day,
        start=first.start,
        end=first.end,
        class_id=first.class_id,
        stream_id=first.stream_id,
        teacher_id=second.teacher_id,
        ignore_ids=ignore,
    )
    old_first = first.teacher_id
    old_second = second.teacher_id
    first.teacher_id = old_second
    second.teacher_id = old_first
    first.swapped = True
    second.swapped = True
    swap.status = "ACCEPTED"
    swap.decided_at = datetime.now(timezone.utc)
    record_academic_audit(
        db,
        school_id=swap.school_id,
        user_id=actor_id,
        action="TIMETABLE_SLOT_SWAP",
        entity="timetable_slot_swap",
        entity_id=str(swap.id),
        academic_year=swap.academic_year,
        old_value={
            "entry": first.id,
            "teacher_id": old_first,
            "other_entry": second.id,
            "other_teacher_id": old_second,
        },
        new_value={
            "entry": first.id,
            "teacher_id": first.teacher_id,
            "slot": _entry_label(first),
            "other_entry": second.id,
            "other_teacher_id": second.teacher_id,
            "other_slot": _entry_label(second),
            "reason": swap.reason,
        },
    )
    await notify_administration(
        db,
        school_id=swap.school_id,
        title="Timetable slots swapped",
        body=(
            f"Two teachers exchanged slots ({_entry_label(second)} and {_entry_label(first)}). "
            f"Reason: {swap.reason}"
        ),
    )
