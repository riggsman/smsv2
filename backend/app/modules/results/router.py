"""Results approval chain (UNI §7). Mounted under /api/v1/academics.

A result batch is the marks of one subject for one class, stream and period. The lecturer
submits it; each stage (role) approves it forward or returns it with a comment; the last stage
approves, then publishes (or withholds). Students see marks only once published.

A school uses the chain when it has its own stages, or is a university (default stages:
Head of Department -> Faculty Dean -> Examination Officer -> Academic Board / Senate).
Schools using the chain cannot approve or publish marks one by one; others are unchanged.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import Class, Subject
from app.db.models.academics import ApprovalStage, Assessment, Grade, ResultBatch, ResultBatchAction
from app.db.models.attendance import UniversityCourseEnrollment
from app.db.models.courses import CourseOffering, OfferingTeacher
from app.db.models.identity import Teacher
from app.db.models.teachers import TeacherAssignment
from app.modules.audit.service import record_academic_audit

router = APIRouter()
DEFAULT_UNIVERSITY_STAGES = [
    ("Head of Department", "HEAD_OF_DEPARTMENT"),
    ("Faculty Dean", "FACULTY_DEAN"),
    ("Examination Officer", "EXAMINATION_OFFICER"),
    ("Academic Board / Senate", "ACADEMIC_BOARD_SENATE"),
]
ADMINS = {"SCHOOL_ADMIN", "INSTITUTION_ADMIN", "SUPER_ADMIN"}


class StageBody(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    role_code: str = Field(..., min_length=2, max_length=50)


class StagesBody(BaseModel):
    stages: list[StageBody] = Field(default_factory=list, max_length=10)


class SubmitBody(BaseModel):
    academic_year: str = Field(..., pattern=r"^\d{4}-\d{4}$")
    term: int = Field(..., ge=1, le=3)
    class_id: int
    stream_id: int
    subject_id: int
    comment: Optional[str] = Field(None, max_length=1000)


class CommentBody(BaseModel):
    comment: Optional[str] = Field(None, max_length=1000)


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def stages_for(db: AsyncSession, school_id: int) -> list[tuple[str, str]]:
    rows = (await db.scalars(select(ApprovalStage).where(ApprovalStage.school_id == school_id)
                             .order_by(ApprovalStage.position))).all()
    if rows:
        return [(r.name, r.role_code) for r in rows]
    from app.modules.academic_calendar.service import get_institution_type_code
    from app.modules.timetable.visibility import is_university

    if is_university(await get_institution_type_code(db, school_id)):
        return list(DEFAULT_UNIVERSITY_STAGES)
    return []


async def uses_chain(db: AsyncSession, school_id: int) -> bool:
    return bool(await stages_for(db, school_id))


async def refuse_if_chain(db: AsyncSession, school_id: int) -> None:
    """Called by the one-by-one approve and publish endpoints."""
    if await uses_chain(db, school_id):
        raise HTTPException(status_code=409, detail="This institution approves results through the approval chain (Results approval)")


async def _batch_grades(db: AsyncSession, batch: ResultBatch) -> list[tuple[Grade, Assessment]]:
    return list((await db.execute(select(Grade, Assessment).join(Assessment, Assessment.id == Grade.assessment_id).where(
        Assessment.school_id == batch.school_id, Assessment.academic_year == batch.academic_year,
        Assessment.term == batch.term, Assessment.class_id == batch.class_id, Assessment.stream_id == batch.stream_id,
        Assessment.subject_id == batch.subject_id))).all())


async def _payload(db: AsyncSession, batch: ResultBatch, stages: list[tuple[str, str]]) -> dict:
    rows = await _batch_grades(db, batch)
    marks = [g.mark / g.max_mark * 20 for g, _ in rows if g.max_mark]
    subject = await db.get(Subject, batch.subject_id)
    klass = await db.get(Class, batch.class_id)
    actions = (await db.scalars(select(ResultBatchAction).where(ResultBatchAction.batch_id == batch.id)
                                .order_by(ResultBatchAction.created_at, ResultBatchAction.id))).all()
    stage = stages[batch.current_stage - 1] if 1 <= batch.current_stage <= len(stages) else None
    return {
        "id": batch.id, "academic_year": batch.academic_year, "term": batch.term, "class_id": batch.class_id,
        "class_name": klass.name if klass else None, "stream_id": batch.stream_id, "subject_id": batch.subject_id,
        "subject_name": subject.name if subject else None, "subject_code": subject.code if subject else None,
        "status": batch.status, "current_stage": batch.current_stage,
        "stage_name": stage[0] if stage else None, "stage_role": stage[1] if stage else None,
        "stages": [{"position": i + 1, "name": n, "role_code": r} for i, (n, r) in enumerate(stages)],
        "marks": len(rows), "students": len({g.student_id for g, _ in rows}),
        "average_20": round(sum(marks) / len(marks), 2) if marks else None,
        "below_10": sum(1 for m in marks if m < 10),
        "published_at": batch.published_at.isoformat() if batch.published_at else None,
        "history": [{"stage": a.stage, "action": a.action, "actor_id": a.actor_id, "comment": a.comment,
                     "at": a.created_at.isoformat() if a.created_at else None} for a in actions],
    }


def _act(db, batch: ResultBatch, action: str, user_id: int, comment: Optional[str]) -> None:
    db.add(ResultBatchAction(batch_id=batch.id, stage=batch.current_stage, action=action, actor_id=user_id, comment=comment))
    record_academic_audit(db, school_id=batch.school_id, user_id=user_id, action=f"RESULT_BATCH_{action}",
                          entity="result_batch", entity_id=str(batch.id), academic_year=batch.academic_year,
                          new_value={"status": batch.status, "stage": batch.current_stage, "comment": comment})


async def _load(db: AsyncSession, school_id: int, batch_id: int) -> ResultBatch:
    batch = await db.get(ResultBatch, batch_id)
    if batch is None or batch.school_id != school_id:
        raise HTTPException(status_code=404, detail="Result batch not found")
    return batch


# ------------------------------------------------------------------ stages

@router.get("/approval-stages", tags=["Results approval"])
async def get_stages(db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                     tenant: dict = Depends(get_tenant_context)):
    school_id = tenant["school_id"]
    custom = bool(await db.scalar(select(func.count(ApprovalStage.id)).where(ApprovalStage.school_id == school_id)))
    stages = await stages_for(db, school_id)
    return {"stages": [{"position": i + 1, "name": n, "role_code": r} for i, (n, r) in enumerate(stages)],
            "custom": custom, "uses_chain": bool(stages)}


@router.put("/approval-stages", tags=["Results approval"])
async def put_stages(body: StagesBody, db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                     tenant: dict = Depends(get_tenant_context)):
    """Set the chain (empty list = the institution's default)."""
    if current_user.get("role") not in ADMINS:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    school_id = tenant["school_id"]
    if await db.scalar(select(func.count(ResultBatch.id)).where(
            ResultBatch.school_id == school_id, ResultBatch.status == "UNDER_REVIEW")):
        raise HTTPException(status_code=409, detail="Finish or return the batches under review before changing the chain")
    await db.execute(delete(ApprovalStage).where(ApprovalStage.school_id == school_id))
    for position, stage in enumerate(body.stages, start=1):
        db.add(ApprovalStage(school_id=school_id, position=position, name=stage.name, role_code=stage.role_code.upper()))
    await db.commit()
    return await get_stages(db, current_user, tenant)


# ------------------------------------------------------------------ batches

async def _may_submit(db: AsyncSession, school_id: int, user_id: int, body: SubmitBody) -> bool:
    teacher = await db.scalar(select(Teacher).where(Teacher.school_id == school_id, Teacher.user_id == user_id))
    if teacher is None:
        return False
    if await db.scalar(select(TeacherAssignment.id).where(
            TeacherAssignment.school_id == school_id, TeacherAssignment.teacher_id == teacher.id,
            TeacherAssignment.academic_year == body.academic_year, TeacherAssignment.class_id == body.class_id,
            TeacherAssignment.stream_id == body.stream_id, TeacherAssignment.subject_id == body.subject_id)):
        return True
    return bool(await db.scalar(select(OfferingTeacher.id).join(CourseOffering, CourseOffering.id == OfferingTeacher.offering_id).where(
        OfferingTeacher.teacher_id == teacher.id, OfferingTeacher.status == "ACTIVE",
        CourseOffering.subject_id == body.subject_id, CourseOffering.academic_year == body.academic_year,
        CourseOffering.class_id == body.class_id, CourseOffering.stream_id == body.stream_id)))


@router.post("/result-batches", status_code=201, tags=["Results approval"])
async def submit_batch(body: SubmitBody, db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                       tenant: dict = Depends(get_tenant_context)):
    """The lecturer submits a subject's marks for a group and period into the chain (again after a return
    or a correction)."""
    school_id, user_id = tenant["school_id"], int(current_user["user_id"])
    stages = await stages_for(db, school_id)
    if not stages:
        raise HTTPException(status_code=409, detail="This institution does not use an approval chain")
    if not await _may_submit(db, school_id, user_id, body):
        raise HTTPException(status_code=403, detail="Only the subject's lecturer can submit these results")
    batch = await db.scalar(select(ResultBatch).where(
        ResultBatch.school_id == school_id, ResultBatch.academic_year == body.academic_year, ResultBatch.term == body.term,
        ResultBatch.class_id == body.class_id, ResultBatch.stream_id == body.stream_id, ResultBatch.subject_id == body.subject_id))
    if batch is not None and batch.status in ("UNDER_REVIEW", "WITHHELD"):
        raise HTTPException(status_code=409, detail=f"These results are {batch.status.lower().replace('_', ' ')}")
    if batch is None:
        offering = await db.scalar(select(CourseOffering.id).where(
            CourseOffering.school_id == school_id, CourseOffering.subject_id == body.subject_id,
            CourseOffering.academic_year == body.academic_year, CourseOffering.semester == str(body.term),
            CourseOffering.class_id == body.class_id, CourseOffering.stream_id == body.stream_id))
        batch = ResultBatch(school_id=school_id, academic_year=body.academic_year, term=body.term, class_id=body.class_id,
                            stream_id=body.stream_id, subject_id=body.subject_id, offering_id=offering)
        db.add(batch)
        await db.flush()
    rows = await _batch_grades(db, batch)
    pending = [g for g, _ in rows if g.approval_status in ("DRAFT", "REJECTED", "SUBMITTED")]
    if not rows:
        raise HTTPException(status_code=422, detail="There are no marks to submit")
    if batch.status in ("APPROVED", "PUBLISHED") and not pending:
        raise HTTPException(status_code=409, detail="Nothing has changed since these results were approved")
    now = _now()
    for grade in pending:
        grade.approval_status = "SUBMITTED"
        grade.submitted_at = now
        grade.rejection_reason = None
    reopened = batch.status in ("APPROVED", "PUBLISHED")
    batch.status, batch.current_stage, batch.submitted_by, batch.submitted_at = "UNDER_REVIEW", 1, user_id, now
    _act(db, batch, "REOPEN" if reopened else "SUBMIT", user_id, body.comment)
    await db.commit()
    await db.refresh(batch)
    return await _payload(db, batch, stages)


@router.get("/result-batches", tags=["Results approval"])
async def list_batches(queue: Optional[str] = None, academic_year: Optional[str] = None, status: Optional[str] = None,
                       db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                       tenant: dict = Depends(get_tenant_context)):
    """queue=mine: batches waiting at a stage held by the caller's role. Otherwise all (admins and
    chain members) or the lecturer's own submissions."""
    school_id = tenant["school_id"]
    stages = await stages_for(db, school_id)
    role = current_user.get("role")
    stmt = select(ResultBatch).where(ResultBatch.school_id == school_id)
    if academic_year:
        stmt = stmt.where(ResultBatch.academic_year == academic_year)
    if status:
        stmt = stmt.where(ResultBatch.status == status.upper())
    rows = (await db.scalars(stmt.order_by(ResultBatch.updated_at.desc()))).all()
    chain_roles = {r for _, r in stages}
    if queue == "mine":
        rows = [b for b in rows if b.status == "UNDER_REVIEW" and 1 <= b.current_stage <= len(stages)
                and stages[b.current_stage - 1][1] == role]
        rows += [b for b in (await db.scalars(stmt.where(ResultBatch.status == "APPROVED"))).all()
                 if stages and stages[-1][1] == role and b not in rows]
    elif role not in ADMINS | chain_roles | {"PRINCIPAL"}:
        rows = [b for b in rows if b.submitted_by == int(current_user["user_id"])]
    return [await _payload(db, b, stages) for b in rows]


async def _stage_actor(db: AsyncSession, batch: ResultBatch, current_user: dict) -> list[tuple[str, str]]:
    stages = await stages_for(db, batch.school_id)
    if batch.status != "UNDER_REVIEW" or not 1 <= batch.current_stage <= len(stages):
        raise HTTPException(status_code=409, detail="These results are not waiting for review")
    if stages[batch.current_stage - 1][1] != current_user.get("role"):
        raise HTTPException(status_code=403, detail=f"Waiting for the {stages[batch.current_stage - 1][0]}")
    return stages


@router.post("/result-batches/{batch_id}/approve", tags=["Results approval"])
async def approve_batch(batch_id: int, body: CommentBody = CommentBody(), db: AsyncSession = Depends(get_db),
                        current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    batch = await _load(db, tenant["school_id"], batch_id)
    stages = await _stage_actor(db, batch, current_user)
    user_id = int(current_user["user_id"])
    _act(db, batch, "APPROVE", user_id, body.comment)
    if batch.current_stage < len(stages):
        batch.current_stage += 1
    else:
        batch.status = "APPROVED"
        now = _now()
        for grade, _ in await _batch_grades(db, batch):
            if grade.approval_status == "SUBMITTED":
                grade.approval_status, grade.approved_by, grade.approved_at = "APPROVED", user_id, now
    await db.commit()
    await db.refresh(batch)
    return await _payload(db, batch, stages)


@router.post("/result-batches/{batch_id}/return", tags=["Results approval"])
async def return_batch(batch_id: int, body: CommentBody, db: AsyncSession = Depends(get_db),
                       current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    """Send back one stage with a comment; from the first stage it goes back to the lecturer."""
    if not (body.comment or "").strip():
        raise HTTPException(status_code=422, detail="Say what needs correcting")
    batch = await _load(db, tenant["school_id"], batch_id)
    stages = await _stage_actor(db, batch, current_user)
    _act(db, batch, "RETURN", int(current_user["user_id"]), body.comment)
    if batch.current_stage > 1:
        batch.current_stage -= 1
    else:
        batch.status, batch.current_stage = "RETURNED", 0
        for grade, _ in await _batch_grades(db, batch):
            if grade.approval_status == "SUBMITTED":
                grade.approval_status, grade.rejection_reason = "REJECTED", body.comment
    await db.commit()
    await db.refresh(batch)
    return await _payload(db, batch, stages)


async def _final_actor(db: AsyncSession, batch: ResultBatch, current_user: dict, allowed: tuple[str, ...]) -> list:
    stages = await stages_for(db, batch.school_id)
    if batch.status not in allowed:
        raise HTTPException(status_code=409, detail=f"These results are {batch.status.lower().replace('_', ' ')}")
    if not stages or stages[-1][1] != current_user.get("role"):
        raise HTTPException(status_code=403, detail=f"Only the {stages[-1][0] if stages else 'final stage'} can do this")
    return stages


@router.post("/result-batches/{batch_id}/publish", tags=["Results approval"])
async def publish_batch(batch_id: int, body: CommentBody = CommentBody(), db: AsyncSession = Depends(get_db),
                        current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    """Release approved results to students (the only way marks become visible in a chain institution)."""
    batch = await _load(db, tenant["school_id"], batch_id)
    stages = await _final_actor(db, batch, current_user, ("APPROVED",))
    now = _now()
    for _, assessment in await _batch_grades(db, batch):
        if assessment.published_at is None:
            assessment.published_at = now
    batch.status, batch.published_at = "PUBLISHED", now
    _act(db, batch, "PUBLISH", int(current_user["user_id"]), body.comment)
    await db.commit()
    await db.refresh(batch)
    return await _payload(db, batch, stages)


@router.post("/result-batches/{batch_id}/withhold", tags=["Results approval"])
async def withhold_batch(batch_id: int, body: CommentBody, db: AsyncSession = Depends(get_db),
                         current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context)):
    if not (body.comment or "").strip():
        raise HTTPException(status_code=422, detail="Give the reason for withholding")
    batch = await _load(db, tenant["school_id"], batch_id)
    stages = await _final_actor(db, batch, current_user, ("APPROVED", "PUBLISHED"))
    for _, assessment in await _batch_grades(db, batch):
        assessment.published_at = None
    batch.status, batch.published_at = "WITHHELD", None
    _act(db, batch, "WITHHOLD", int(current_user["user_id"]), body.comment)
    await db.commit()
    await db.refresh(batch)
    return await _payload(db, batch, stages)
