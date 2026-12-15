"""Transcript and result slip endpoints. Mounted under /api/v1/academics.

Access:
- Staff (SUPER_ADMIN, SCHOOL_ADMIN, PRINCIPAL, TEACHER): any student in the school.
- STUDENT: only their own record.
- PARENT: only students linked to them by a verified parent link.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.identity import Parent, ParentLink, Student
from app.modules.subscriptions.guards import require_downloads_allowed
from app.modules.branding.watermark import school_logo
from app.modules.transcripts.pdf import render_result_slip_pdf
from app.modules.transcripts.service import build_result_slip, build_transcript
from app.schemas.transcripts import ResultSlipResponse, TranscriptResponse

router = APIRouter()

STAFF_ROLES = ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "TEACHER")


async def _authorize_student_scope(
    db: AsyncSession, school_id: int, current_user: dict, student_id: int
) -> None:
    role = current_user["role"]
    if role in STAFF_ROLES:
        return
    user_id = current_user["user_id"]
    if role == "STUDENT":
        own = await db.scalar(select(Student).where(
            Student.school_id == school_id,
            Student.user_id == user_id,
            Student.id == student_id,
        ))
        if own is not None:
            return
    elif role == "PARENT":
        parent = await db.scalar(select(Parent).where(
            Parent.school_id == school_id,
            Parent.user_id == user_id,
        ))
        if parent is not None:
            link = await db.scalar(select(ParentLink).where(
                ParentLink.school_id == school_id,
                ParentLink.parent_id == parent.id,
                ParentLink.student_id == student_id,
                ParentLink.verified.is_(True),
            ))
            if link is not None:
                return
    raise HTTPException(status_code=403, detail="Insufficient permissions")


PDF_HEADERS = {"Content-Type": "application/pdf"}


@router.get("/transcripts/{student_id}", response_model=TranscriptResponse, tags=["Academics"])
async def get_transcript(
    student_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Transcript: every academic year on record, with term/semester subject averages (/20)."""
    await _authorize_student_scope(db, tenant["school_id"], current_user, student_id)
    return await build_transcript(db, tenant["school_id"], student_id)


@router.get("/transcripts/{student_id}/pdf", tags=["Academics"])
async def get_transcript_pdf(
    student_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    """Transcript as PDF, rendered by the documents module."""
    from app.modules.documents.router import transcript as transcript_document

    await _authorize_student_scope(db, tenant["school_id"], current_user, student_id)
    return await transcript_document(
        student_id, inline=True, language=None, db=db, current_user=current_user, tenant=tenant
    )


@router.get("/result-slips/{student_id}", response_model=ResultSlipResponse, tags=["Academics"])
async def get_result_slip(
    student_id: int,
    academic_year: str = Query(..., min_length=9, max_length=20),
    term: int = Query(..., ge=1, le=3),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Result slip for one student, year and term/semester. Requires an academic calendar (409 otherwise)."""
    await _authorize_student_scope(db, tenant["school_id"], current_user, student_id)
    return await build_result_slip(db, tenant["school_id"], student_id, academic_year, term)


@router.get("/result-slips/{student_id}/pdf", tags=["Academics"])
async def get_result_slip_pdf(
    student_id: int,
    academic_year: str = Query(..., min_length=9, max_length=20),
    term: int = Query(..., ge=1, le=3),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    """Result slip as PDF. Requires an academic calendar (409 otherwise)."""
    await _authorize_student_scope(db, tenant["school_id"], current_user, student_id)
    slip = await build_result_slip(db, tenant["school_id"], student_id, academic_year, term)
    pdf = render_result_slip_pdf(slip, await school_logo(db, tenant["school_id"]))
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="result-slip-{student_id}-{academic_year}-{term}.pdf"'},
    )
