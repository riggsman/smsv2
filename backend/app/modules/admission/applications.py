"""Admission applications (v3 §9): submitted, reviewed, approved or rejected, and only then
converted, once, into a student with enrolment and invoice through the admission wizard.

Staff API under /api/v1/admission/applications; public form under /api/v1/public/{school code}.
The public form is on by default (decision 2, 17/12/2026); a school can switch it off with the
institution setting ``public_applications_enabled = false``.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import Class, Stream, StreamAssignment
from app.db.models.access import InstitutionSetting
from app.db.models.admission import (
    AdmissionApplication,
    AdmissionApplicationDocument,
    AdmissionApplicationEvent,
    AdmissionDocument,
)
from app.db.models.enrollment import Enrollment
from app.db.models.identity import School
from app.modules.audit.service import record_academic_audit

logger = logging.getLogger(__name__)
router = APIRouter()
public_router = APIRouter()

# REGISTRAR: a university's admissions office.
REVIEWERS = {"SCHOOL_ADMIN", "PRINCIPAL", "INSTITUTION_ADMIN", "VICE_PRINCIPAL", "REGISTRAR", "SUPER_ADMIN"}
CONVERTERS = {"SCHOOL_ADMIN", "PRINCIPAL", "SUPER_ADMIN"}
PUBLIC_SETTING = "public_applications_enabled"
MAX_FILE_BYTES = 5 * 1024 * 1024

TRANSITIONS: dict[str, set[str]] = {
    "DRAFT": {"SUBMITTED", "WITHDRAWN"},
    "SUBMITTED": {"UNDER_REVIEW", "REJECTED", "WITHDRAWN"},
    "UNDER_REVIEW": {"AWAITING_DOCUMENTS", "AWAITING_PAYMENT", "APPROVED", "REJECTED", "WITHDRAWN"},
    "AWAITING_DOCUMENTS": {"UNDER_REVIEW", "REJECTED", "WITHDRAWN"},
    "AWAITING_PAYMENT": {"UNDER_REVIEW", "APPROVED", "REJECTED", "WITHDRAWN"},
    "APPROVED": {"REJECTED"},
    "REJECTED": set(),
    "WITHDRAWN": set(),
    "CONVERTED": set(),
}
OPEN = {"DRAFT", "SUBMITTED", "UNDER_REVIEW", "AWAITING_DOCUMENTS", "AWAITING_PAYMENT", "APPROVED"}


class ApplicationFields(BaseModel):
    academic_year: str = Field(..., pattern=r"^\d{4}-\d{4}$")
    applicant_name: str = Field(..., min_length=2, max_length=255)
    dob: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    gender: Optional[Literal["M", "F", "OTHER"]] = None
    birth_place: Optional[str] = Field(None, max_length=120)
    phone: Optional[str] = Field(None, max_length=50)
    email: Optional[EmailStr] = None
    address: Optional[str] = Field(None, max_length=500)
    previous_school: Optional[str] = Field(None, max_length=255)
    class_id: int
    stream_id: Optional[int] = None
    track: Optional[str] = Field(None, max_length=30)
    series: Optional[str] = Field(None, max_length=20)
    guardian_name: Optional[str] = Field(None, max_length=255)
    guardian_phone: Optional[str] = Field(None, max_length=50)
    guardian_email: Optional[EmailStr] = None
    guardian_relationship: Optional[Literal["FATHER", "MOTHER", "GUARDIAN", "OTHER"]] = None
    notes: Optional[str] = Field(None, max_length=2000)


class StaffApplication(ApplicationFields):
    status: Literal["DRAFT", "SUBMITTED"] = "SUBMITTED"


class PublicApplication(ApplicationFields):
    # Honeypot: real visitors never fill this hidden field.
    website: Optional[str] = None


class TransitionRequest(BaseModel):
    status: Literal["SUBMITTED", "UNDER_REVIEW", "AWAITING_DOCUMENTS", "AWAITING_PAYMENT", "APPROVED", "REJECTED", "WITHDRAWN"]
    comment: Optional[str] = Field(None, max_length=500)


class ConvertRequest(BaseModel):
    stream_id: Optional[int] = None


def _require(current_user: dict, roles: set[str]) -> None:
    if current_user.get("role") not in roles:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


def payload(app: AdmissionApplication, class_name: Optional[str] = None) -> dict:
    data = {c.name: getattr(app, c.name) for c in AdmissionApplication.__table__.columns}
    for key in ("created_at", "updated_at"):
        data[key] = data[key].isoformat() if data[key] else None
    data["class_name"] = class_name
    return data


async def _next_reference(db: AsyncSession, school_id: int, academic_year: str) -> str:
    prefix = f"APP-{academic_year[:4]}-"
    references = (await db.scalars(
        select(AdmissionApplication.reference).where(
            AdmissionApplication.school_id == school_id, AdmissionApplication.reference.like(f"{prefix}%")
        )
    )).all()
    highest = max((int(r[len(prefix):]) for r in references if r[len(prefix):].isdigit()), default=0)
    return f"{prefix}{highest + 1:05d}"


async def _check_class(db: AsyncSession, school_id: int, class_id: int, stream_id: Optional[int]) -> Class:
    klass = await db.get(Class, class_id)
    if klass is None or klass.school_id != school_id:
        raise HTTPException(status_code=422, detail="Choose a class of this school")
    if stream_id is not None:
        stream = await db.get(Stream, stream_id)
        if stream is None or stream.school_id != school_id:
            raise HTTPException(status_code=422, detail="Choose a stream of this school")
    return klass


async def _create(db: AsyncSession, school_id: int, fields: ApplicationFields, status: str, source: str, actor: Optional[int]) -> AdmissionApplication:
    await _check_class(db, school_id, fields.class_id, fields.stream_id)
    values = fields.model_dump(exclude={"status", "website"})
    app = AdmissionApplication(
        school_id=school_id,
        reference=await _next_reference(db, school_id, fields.academic_year),
        source=source,
        status=status,
        created_by=actor,
        **values,
    )
    db.add(app)
    await db.flush()
    db.add(AdmissionApplicationEvent(application_id=app.id, from_status=None, to_status=status, actor_id=actor,
                                     comment="Submitted through the public form" if source == "PUBLIC" else None))
    record_academic_audit(db, school_id=school_id, user_id=actor, action="APPLICATION_CREATE",
                          entity="admission_application", entity_id=app.reference,
                          academic_year=app.academic_year, new_value={"status": status, "source": source})
    return app


async def _load(db: AsyncSession, school_id: int, application_id: int, lock: bool = False) -> AdmissionApplication:
    stmt = select(AdmissionApplication).where(
        AdmissionApplication.id == application_id, AdmissionApplication.school_id == school_id
    )
    if lock:
        stmt = stmt.with_for_update()
    app = await db.scalar(stmt)
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return app


async def _class_names(db: AsyncSession, school_id: int) -> dict[int, str]:
    return {c.id: c.name for c in (await db.scalars(select(Class).where(Class.school_id == school_id))).all()}


# ---------------------------------------------------------------- emails to the applicant

def _send_email(to: str, subject: str, title: str, body: str, school_name: str, details: list[tuple[str, str]]) -> None:
    if not to or not settings.SMTP_USERNAME or not settings.SMTP_PASSWORD:
        return
    from app.adapters.email import EmailAdapter
    from app.modules.invitations.service import system_email_html

    adapter = EmailAdapter(
        smtp_host=settings.SMTP_HOST, smtp_port=settings.SMTP_PORT, smtp_username=settings.SMTP_USERNAME,
        smtp_password=settings.SMTP_PASSWORD, smtp_use_tls=settings.SMTP_USE_TLS,
        from_email=settings.SMTP_FROM_EMAIL, from_name=school_name or settings.SMTP_FROM_NAME,
    )
    text = body + "\n\n" + "\n".join(f"{k}: {v}" for k, v in details)
    try:
        adapter.send(to, subject, text, system_email_html(title, body, school_name, details=details))
    except Exception:  # never block the application on email
        logger.exception("Application email to %s failed", to)


async def notify_applicant(db: AsyncSession, app: AdmissionApplication, event: str) -> None:
    to = app.guardian_email or app.email
    if not to:
        return
    school = await db.get(School, app.school_id)
    name = school.name if school else "School"
    status_text = app.status.replace("_", " ").lower()
    if event == "received":
        subject, title = f"{name}: application {app.reference} received", "Application received"
        body = f"Thank you. {name} has received the application for {app.applicant_name}. Keep the reference below to follow it up."
    else:
        subject, title = f"{name}: application {app.reference} is now {status_text}", "Application update"
        body = f"The application for {app.applicant_name} is now {status_text}."
        if app.decision_reason and app.status in ("REJECTED", "AWAITING_DOCUMENTS", "AWAITING_PAYMENT"):
            body += f"\n\n{app.decision_reason}"
    details = [("Reference", app.reference), ("Academic year", app.academic_year), ("Status", status_text)]
    await asyncio.to_thread(_send_email, to, subject, title, body, name, details)


# ---------------------------------------------------------------- staff endpoints

@router.post("/applications", status_code=201, tags=["Admission"])
async def create_application(
    body: StaffApplication,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Record an application. It creates no student. Role: admin, principal, vice principal."""
    _require(current_user, REVIEWERS)
    app = await _create(db, tenant["school_id"], body, body.status, "STAFF", int(current_user["user_id"]))
    await db.commit()
    await db.refresh(app)
    if app.status == "SUBMITTED":
        await notify_applicant(db, app, "received")
    return payload(app, (await _class_names(db, app.school_id)).get(app.class_id))


@router.get("/applications", tags=["Admission"])
async def list_applications(
    status: Optional[str] = None,
    academic_year: Optional[str] = None,
    class_id: Optional[int] = None,
    q: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, REVIEWERS | {"PROPRIETOR"})
    school_id = tenant["school_id"]
    stmt = select(AdmissionApplication).where(AdmissionApplication.school_id == school_id)
    if status:
        stmt = stmt.where(AdmissionApplication.status == status.upper())
    if academic_year:
        stmt = stmt.where(AdmissionApplication.academic_year == academic_year)
    if class_id:
        stmt = stmt.where(AdmissionApplication.class_id == class_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(AdmissionApplication.applicant_name.ilike(like) | AdmissionApplication.reference.ilike(like))
    rows = (await db.scalars(stmt.order_by(AdmissionApplication.created_at.desc()))).all()
    names = await _class_names(db, school_id)
    return [payload(row, names.get(row.class_id)) for row in rows]


@router.get("/applications/{application_id}", tags=["Admission"])
async def get_application(
    application_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, REVIEWERS | {"PROPRIETOR"})
    app = await _load(db, tenant["school_id"], application_id)
    events = (await db.scalars(
        select(AdmissionApplicationEvent).where(AdmissionApplicationEvent.application_id == app.id)
        .order_by(AdmissionApplicationEvent.created_at, AdmissionApplicationEvent.id)
    )).all()
    documents = (await db.scalars(
        select(AdmissionApplicationDocument).where(AdmissionApplicationDocument.application_id == app.id)
    )).all()
    data = payload(app, (await _class_names(db, app.school_id)).get(app.class_id))
    data["events"] = [
        {"from": e.from_status, "to": e.to_status, "comment": e.comment, "actor_id": e.actor_id,
         "at": e.created_at.isoformat() if e.created_at else None}
        for e in events
    ]
    data["documents"] = [
        {"id": d.id, "document_type": d.document_type, "file_name": d.file_name, "status": d.status, "file_size": d.file_size}
        for d in documents
    ]
    return data


@router.post("/applications/{application_id}/transition", tags=["Admission"])
async def transition_application(
    application_id: int,
    body: TransitionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Move an application through review. Rejecting, asking for documents or payment needs a comment."""
    _require(current_user, REVIEWERS)
    app = await _load(db, tenant["school_id"], application_id, lock=True)
    if body.status not in TRANSITIONS.get(app.status, set()):
        raise HTTPException(status_code=409, detail=f"An application that is {app.status.lower()} cannot become {body.status.lower()}")
    if body.status in ("REJECTED", "AWAITING_DOCUMENTS", "AWAITING_PAYMENT") and not (body.comment or "").strip():
        raise HTTPException(status_code=422, detail="Give a reason the applicant will see")
    previous = app.status
    app.status = body.status
    app.reviewed_by = int(current_user["user_id"])
    if body.comment:
        app.decision_reason = body.comment.strip()
    db.add(AdmissionApplicationEvent(application_id=app.id, from_status=previous, to_status=body.status,
                                     comment=body.comment, actor_id=int(current_user["user_id"])))
    record_academic_audit(db, school_id=app.school_id, user_id=int(current_user["user_id"]), action="APPLICATION_STATUS",
                          entity="admission_application", entity_id=app.reference, academic_year=app.academic_year,
                          old_value={"status": previous}, new_value={"status": body.status, "comment": body.comment})
    await db.commit()
    await db.refresh(app)
    await notify_applicant(db, app, "status")
    return payload(app, (await _class_names(db, app.school_id)).get(app.class_id))


@router.post("/applications/{application_id}/documents", status_code=201, tags=["Admission"])
async def upload_application_document(
    application_id: int,
    document_type: str = Form(..., max_length=50),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    _require(current_user, REVIEWERS)
    app = await _load(db, tenant["school_id"], application_id)
    if app.status not in OPEN:
        raise HTTPException(status_code=409, detail="This application is closed")
    content = await file.read()
    if not content or len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=422, detail="The file must be between 1 byte and 5 MB")
    from app.modules.admission.router import UPLOAD_ROOT

    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    stored = UPLOAD_ROOT / f"application-{app.id}-{uuid.uuid4().hex}-{(file.filename or 'file')[-80:]}"
    stored.write_bytes(content)
    document = AdmissionApplicationDocument(
        application_id=app.id, document_type=document_type, file_name=file.filename or "file",
        content_type=file.content_type, file_size=len(content), storage_path=str(stored),
        uploaded_by=int(current_user["user_id"]),
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)
    return {"id": document.id, "document_type": document.document_type, "file_name": document.file_name}


async def _free_stream(db: AsyncSession, school_id: int, academic_year: str, class_id: int) -> Optional[int]:
    """A stream of the class with room left this year (the wizard re-checks capacity)."""
    links = (await db.scalars(select(StreamAssignment).where(
        StreamAssignment.school_id == school_id, StreamAssignment.academic_year == academic_year,
        StreamAssignment.class_id == class_id,
    ))).all()
    for link in links:
        stream = await db.get(Stream, link.stream_id)
        used = await db.scalar(select(func.count(Enrollment.id)).where(
            Enrollment.school_id == school_id, Enrollment.academic_year == academic_year,
            Enrollment.stream_id == link.stream_id, Enrollment.class_id == class_id, Enrollment.status == "ACTIVE",
        ))
        if stream and (used or 0) < (stream.capacity or 0):
            return link.stream_id
    return None


@router.post("/applications/{application_id}/convert", tags=["Admission"])
async def convert_application(
    application_id: int,
    body: ConvertRequest = ConvertRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Turn an APPROVED application into a student with enrolment and invoice. Calling it again
    returns the same student (never two students). Role: admin, principal."""
    _require(current_user, CONVERTERS)
    school_id = tenant["school_id"]
    app = await _load(db, school_id, application_id, lock=True)
    if app.converted_student_id:
        return {"application": payload(app), "student_id": app.converted_student_id, "already_converted": True}
    if app.status != "APPROVED":
        raise HTTPException(status_code=409, detail="Only an approved application can be converted")
    stream_id = body.stream_id or app.stream_id or await _free_stream(db, school_id, app.academic_year, app.class_id)
    if stream_id is None:
        raise HTTPException(status_code=409, detail="No stream of this class has room; choose a stream")

    from app.modules.admission.router import admission_wizard
    from app.schemas.admission.request import AdmissionWizardRequest

    wizard = AdmissionWizardRequest(
        student_name=app.applicant_name, dob=app.dob, gender=app.gender, phone=app.phone,
        email=app.email, birth_place=app.birth_place, address=app.address,
        previous_school=app.previous_school, guardian_name=app.guardian_name,
        guardian_phone=app.guardian_phone, guardian_email=app.guardian_email,
        guardian_relationship=app.guardian_relationship, academic_year=app.academic_year,
        class_id=app.class_id, stream_id=stream_id, track=app.track, series=app.series,
    )
    reference, application_db_id = app.reference, app.id
    result = await admission_wizard(wizard, db=db, current_user=current_user, tenant=tenant)

    app = await _load(db, school_id, application_db_id, lock=True)
    app.converted_student_id = result.student_id
    app.status = "CONVERTED"
    db.add(AdmissionApplicationEvent(application_id=app.id, from_status="APPROVED", to_status="CONVERTED",
                                     comment=f"Student {result.student_id} created", actor_id=int(current_user["user_id"])))
    for doc in (await db.scalars(select(AdmissionApplicationDocument).where(
        AdmissionApplicationDocument.application_id == app.id))).all():
        db.add(AdmissionDocument(
            school_id=school_id, student_id=result.student_id, document_type=doc.document_type,
            file_name=doc.file_name, content_type=doc.content_type, file_size=doc.file_size,
            storage_path=doc.storage_path, uploaded_by=doc.uploaded_by,
        ))
    record_academic_audit(db, school_id=school_id, user_id=int(current_user["user_id"]), action="APPLICATION_CONVERT",
                          entity="admission_application", entity_id=reference, academic_year=app.academic_year,
                          new_value={"student_id": result.student_id, "invoice_id": result.invoice_id})
    await db.commit()
    await db.refresh(app)
    return {
        "application": payload(app),
        "student_id": result.student_id,
        "enrollment_id": result.enrollment_id,
        "invoice_id": result.invoice_id,
        "registration_number": result.registration_number,
        "temporary_password": result.temporary_password,
        "already_converted": False,
    }


# ---------------------------------------------------------------- public form

_recent: dict[str, deque] = defaultdict(deque)
PUBLIC_LIMIT, PUBLIC_WINDOW = 5, 600  # 5 applications per address per 10 minutes


def _rate_limit(request: Request) -> None:
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    hits = _recent[key]
    while hits and now - hits[0] > PUBLIC_WINDOW:
        hits.popleft()
    if len(hits) >= PUBLIC_LIMIT:
        raise HTTPException(status_code=429, detail="Too many applications from this address; try again later")
    hits.append(now)


async def _public_school(db: AsyncSession, tenant_code: str) -> School:
    school = await db.scalar(select(School).where(func.upper(School.code) == tenant_code.upper()))
    if school is None or (school.status or "").upper() != "ACTIVE":
        raise HTTPException(status_code=404, detail="School not found")
    flag = await db.scalar(select(InstitutionSetting.value).where(
        InstitutionSetting.school_id == school.id, InstitutionSetting.key == PUBLIC_SETTING))
    if (flag or "true").strip().lower() in ("false", "0", "no", "off"):
        raise HTTPException(status_code=404, detail="This school does not accept online applications")
    return school


@public_router.get("/{tenant_code}/application-form", tags=["Admission"])
async def public_application_form(tenant_code: str, db: AsyncSession = Depends(get_db)):
    """What the public form needs: the school, the year and the classes that take applications."""
    from app.modules.access.academic_year import read_school_academic_year, read_school_academic_years

    school = await _public_school(db, tenant_code)
    year = await read_school_academic_year(db, school.id) or next(iter(await read_school_academic_years(db, school.id)), None)
    classes = (await db.scalars(select(Class).where(Class.school_id == school.id).order_by(Class.name))).all()
    return {
        "school": {"name": school.name, "code": school.code, "city": school.city, "phone": school.phone},
        "academic_year": year,
        "classes": [{"id": c.id, "name": c.name, "cycle": c.cycle} for c in classes],
    }


@public_router.post("/{tenant_code}/applications", status_code=201, tags=["Admission"])
async def public_application(
    tenant_code: str,
    body: PublicApplication,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Submit an application without an account. Returns only the reference."""
    _rate_limit(request)
    if body.website:
        raise HTTPException(status_code=422, detail="Invalid submission")
    if not (body.guardian_email or body.email or body.guardian_phone or body.phone):
        raise HTTPException(status_code=422, detail="Give an email or phone number so the school can reply")
    school = await _public_school(db, tenant_code)
    app = await _create(db, school.id, body, "SUBMITTED", "PUBLIC", None)
    await db.commit()
    await db.refresh(app)
    await notify_applicant(db, app, "received")
    return {"reference": app.reference, "status": app.status, "school": school.name}
