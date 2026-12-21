"""Student performance dashboard data and result publishing. Mounted under /api/v1/academics."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.modules.academic_calendar.service import list_effective_calendars, resolve_active_period
from app.modules.access.academic_year import read_school_academic_year
from app.db.models.academic_structure import Class, Stream
from app.db.models.academics import Assessment
from app.db.models.identity import Student
from app.modules.audit.service import record_academic_audit
from app.modules.performance.service import build_performance
from app.modules.transcripts.router import _authorize_student_scope

router = APIRouter()

PUBLISH_ROLES = ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL")


class PublishBulkRequest(BaseModel):
    academic_year: Optional[str] = Field(None, min_length=9, max_length=20)
    term: Optional[int] = Field(None, ge=1, le=3)
    class_id: int
    stream_id: Optional[int] = None
    subject_id: Optional[int] = None


def _require_publisher(current_user: dict) -> None:
    if current_user["role"] not in PUBLISH_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


@router.get("/performance/{student_id}", tags=["Academics"])
async def get_student_performance(
    student_id: int,
    academic_year: Optional[str] = Query(None, min_length=9, max_length=20),
    term: Optional[int] = Query(None, ge=1, le=3),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Performance dashboard for one student. Published marks only. Defaults to the latest published period."""
    await _authorize_student_scope(db, tenant["school_id"], current_user, student_id)
    return await build_performance(db, tenant["school_id"], student_id, academic_year, term)


@router.get("/me/performance", tags=["Academics"])
async def get_my_performance(
    academic_year: Optional[str] = Query(None, min_length=9, max_length=20),
    term: Optional[int] = Query(None, ge=1, le=3),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """The signed-in student's own performance dashboard."""
    if current_user["role"] != "STUDENT":
        raise HTTPException(status_code=403, detail="This view is for students")
    student = await db.scalar(select(Student).where(
        Student.school_id == tenant["school_id"],
        Student.user_id == current_user["user_id"],
    ))
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return await build_performance(db, tenant["school_id"], student.id, academic_year, term)


async def _period_context(db, school_id: int, academic_year: str | None = None) -> dict:
    calendars = await list_effective_calendars(db, school_id)
    stored = (academic_year or "").strip() or await read_school_academic_year(db, int(school_id))
    context = resolve_active_period(calendars.items, academic_year=stored or None)
    if context is None:
        return {
            "academic_year": stored,
            "period_type": calendars.period_type,
            "term": None,
            "period_label": None,
            "is_active": False,
            "periods": [],
        }
    if stored:
        context["academic_year"] = stored
    return context


@router.get("/results/publish-context", tags=["Academics"])
async def get_results_publish_context(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Active academic year and term/semester defaults for result publishing."""
    _require_publisher(current_user)
    return await _period_context(db, tenant["school_id"])


@router.post("/assessments/{assessment_id}/publish", tags=["Academics"])
async def publish_assessment(
    assessment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Publish one assessment's marks to students. Idempotent. Role: PRINCIPAL | SCHOOL_ADMIN."""
    _require_publisher(current_user)
    from app.modules.results.router import refuse_if_chain

    await refuse_if_chain(db, tenant["school_id"])
    school_id = tenant["school_id"]
    assessment = await db.get(Assessment, assessment_id)
    if assessment is None or assessment.school_id != school_id:
        raise HTTPException(status_code=404, detail="Assessment not found")
    was_published = assessment.published_at is not None
    if not was_published:
        assessment.published_at = datetime.now(timezone.utc)
        record_academic_audit(
            db,
            school_id=school_id,
            user_id=current_user["user_id"],
            action="RESULT_PUBLISH",
            entity="assessment",
            entity_id=str(assessment.id),
            academic_year=assessment.academic_year,
            new_value={"term": assessment.term, "subject_id": assessment.subject_id},
        )
        await db.commit()
    return {
        "id": assessment.id,
        "published_at": assessment.published_at.isoformat(),
        "already_published": was_published,
    }


@router.post("/assessments/publish-bulk", tags=["Academics"])
async def publish_assessments_bulk(
    payload: PublishBulkRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Publish unpublished assessments for a class and term, across all streams by default."""
    _require_publisher(current_user)
    from app.modules.results.router import refuse_if_chain

    await refuse_if_chain(db, tenant["school_id"])
    school_id = tenant["school_id"]

    academic_year = payload.academic_year
    term = payload.term
    if not academic_year or term is None:
        context = await _period_context(db, school_id, academic_year)
        if context is None or not context["academic_year"] or context["term"] is None:
            raise HTTPException(status_code=422, detail="No active academic period is configured")
        academic_year = academic_year or context["academic_year"]
        term = term if term is not None else context["term"]

    if await db.scalar(select(Class.id).where(Class.id == payload.class_id, Class.school_id == school_id)) is None:
        raise HTTPException(status_code=404, detail="Class not found")
    if payload.stream_id is not None and await db.scalar(
        select(Stream.id).where(Stream.id == payload.stream_id, Stream.school_id == school_id)
    ) is None:
        raise HTTPException(status_code=404, detail="Stream not found")

    conditions = [
        Assessment.school_id == school_id,
        Assessment.academic_year == academic_year,
        Assessment.term == term,
        Assessment.class_id == payload.class_id,
        Assessment.published_at.is_(None),
    ]
    if payload.stream_id is not None:
        conditions.append(Assessment.stream_id == payload.stream_id)
    if payload.subject_id is not None:
        conditions.append(Assessment.subject_id == payload.subject_id)

    ids = list((await db.execute(select(Assessment.id).where(and_(*conditions)))).scalars().all())
    if ids:
        now = datetime.now(timezone.utc)
        await db.execute(update(Assessment).where(Assessment.id.in_(ids)).values(published_at=now))
        record_academic_audit(
            db,
            school_id=school_id,
            user_id=current_user["user_id"],
            action="RESULT_PUBLISH",
            entity="assessment_batch",
            entity_id=f"{academic_year}:{term}:{payload.class_id}:{payload.stream_id or '*'}:{payload.subject_id or '*'}",
            academic_year=academic_year,
            new_value={"published": len(ids), "term": term},
        )
        await db.commit()
    return {
        "published": len(ids),
        "academic_year": academic_year,
        "term": term,
        "class_id": payload.class_id,
        "stream_id": payload.stream_id,
        "subject_id": payload.subject_id,
    }
