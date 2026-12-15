"""Document endpoints. Mounted under /api/v1/documents.

Every document is rendered in memory on request and streamed back with
Cache-Control: no-store. Only a DownloadEvent (metadata) is recorded.

Access:
- Issuers (admins, principal, vice principal): every document, and the only
  roles that issue admission letters and certificates.
- Teachers and proprietors: report cards and transcripts.
- Bursars and proprietors: invoices and receipts.
- Students and parents: their own admission letter, transcript, invoices and
  receipts, and published report cards while no fee is outstanding.

The verification route is public: anyone holding a printed document can check
it is genuine at /{tenant_code}/verify/{token}.
"""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import Class
from app.db.models.academics import ReportCard
from app.db.models.enrollment import Enrollment
from app.db.models.fees import Invoice, Payment, Receipt
from app.db.models.identity import School, Student
from app.modules.branding.router import school_summary
from app.modules.documents import data as loaders
from app.modules.documents import verification as v
from app.modules.documents.common import Branding
from app.modules.documents.renderers.admission_letter import render_admission_letter
from app.modules.documents.renderers.certificate import KINDS, render_certificate
from app.modules.documents.renderers.finance import render_invoice, render_receipt
from app.modules.documents.renderers.report_card import render_report_card, render_report_cards
from app.modules.documents.renderers.transcript import render_transcript
from app.modules.exports.downloads import gate_download, record_download, refuse_download
from app.modules.family_portal.scope import family_student_ids

router = APIRouter()
public_router = APIRouter()

ISSUERS = ("SUPER_ADMIN", "SCHOOL_ADMIN", "INSTITUTION_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL")
ACADEMIC_READERS = ISSUERS + ("TEACHER", "PROPRIETOR")
FINANCE_READERS = ISSUERS + ("BURSAR", "PROPRIETOR")
FAMILY = ("STUDENT", "PARENT")
PUBLISHED_CARDS = ("PUBLISHED", "DOWNLOADED")
OUTSTANDING_FEE = "You cannot access this right now due to your outstanding fee."
PDF = "application/pdf"


# --- Shared plumbing ------------------------------------------------------------------


def _role(user: dict) -> str:
    return user.get("role") or ""


def _language(user: dict, requested: Optional[str] = None) -> Optional[str]:
    """Document language: an explicit ?language=, else the user's preferred language.

    None falls back to the school's language in load_branding.
    """
    value = (requested or user.get("language") or "").strip().upper()
    return value if value in ("EN", "FR") else None


async def _family_scope(db: AsyncSession, school_id: int, user: dict, student_id: Optional[int]) -> None:
    """Students and parents may only reach their own (or their verified child's) records."""
    allowed = await family_student_ids(db, school_id, user)
    if allowed is None or student_id is None or student_id not in allowed:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


async def _authorize(
    db: AsyncSession, school_id: int, user: dict, staff_roles: tuple, student_id: Optional[int], family: bool = True
) -> None:
    role = _role(user)
    if role in staff_roles:
        return
    if family and role in FAMILY:
        await _family_scope(db, school_id, user, student_id)
        return
    raise HTTPException(status_code=403, detail="Insufficient permissions")


async def _outstanding_fee(db: AsyncSession, school_id: int, student_id: int) -> bool:
    balance = await db.scalar(
        select(func.coalesce(func.sum(Invoice.balance), 0)).where(
            Invoice.school_id == school_id, Invoice.student_id == student_id
        )
    )
    return int(balance or 0) > 0


async def _tenant_code(db: AsyncSession, school_id: int, branding: Branding) -> str:
    """The verification path needs a tenant code; give an old tenant one on first use."""
    if branding.code:
        return branding.code
    from app.modules.schools.codes import generate_institution_code

    school = await db.get(School, school_id)
    school.code = await generate_institution_code(db, school.name, school.id)
    await db.commit()
    branding.code = school.code
    return school.code


async def _qr(db: AsyncSession, school_id: int, branding: Branding, doc_type: str, record_id: int, **extra) -> str:
    code = await _tenant_code(db, school_id, branding)
    return v.verify_url(code, v.make_token(doc_type, school_id, record_id, **extra))


async def _gate(db: AsyncSession, school_id: int, user: dict, resource: str, key: str, filename: str, year, term):
    access, block = await gate_download(db, school_id)
    if block:
        await record_download(
            db, school_id=school_id, user_id=int(user["user_id"]), resource=resource, resource_key=key,
            file_format="pdf", file_name=filename, academic_year=year, term=term,
            outcome="BLOCKED", access=access, block_code=block,
        )
        await refuse_download(db, access)
    return access


async def _deliver(
    db: AsyncSession,
    *,
    access,
    school_id: int,
    user: dict,
    resource: str,
    key: str,
    filename: str,
    body: bytes,
    inline: bool,
    year: Optional[str] = None,
    term: Optional[int] = None,
) -> Response:
    await record_download(
        db, school_id=school_id, user_id=int(user["user_id"]), resource=resource, resource_key=key,
        file_format="pdf", file_name=filename, academic_year=year, term=term,
        outcome="DELIVERED", access=access,
    )
    disposition = "inline" if inline else "attachment"
    return Response(
        content=body,
        media_type=PDF,
        headers={
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _slug(text: Optional[str]) -> str:
    cleaned = "".join(ch if ch.isalnum() else "-" for ch in (text or "").strip().lower())
    return "-".join(part for part in cleaned.split("-") if part)[:60] or "document"


# --- Admission letters --------------------------------------------------------------------


@router.get("/admission-letters/{student_id}", tags=["Documents"])
async def admission_letter(
    student_id: int,
    deadline: Optional[date] = Query(None),
    department: Optional[str] = Query(None, max_length=120),
    faculty: Optional[str] = Query(None, max_length=120),
    program: Optional[str] = Query(None, max_length=120),
    academic_year: Optional[str] = Query(None, max_length=20),
    inline: bool = Query(False),
    language: Optional[str] = Query(None, pattern="^(EN|FR)$"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    school_id = tenant["school_id"]
    await _authorize(db, school_id, current_user, ISSUERS, student_id)
    student = await loaders.load_student(db, school_id, student_id)
    branding = await loaders.load_branding(db, school_id, _language(current_user, language))
    facts = await loaders.student_facts(db, school_id, student, academic_year)
    filename = f"admission-letter-{_slug(student.name)}.pdf"
    access = await _gate(db, school_id, current_user, "documents.admission_letter", str(student_id), filename,
                         facts["academic_year"], None)
    reference = f"AL-{student.id:06d}"
    qr = await _qr(db, school_id, branding, v.ADMISSION, student.id)
    body = render_admission_letter(
        branding,
        {
            "student_name": student.name,
            "institution": branding.name,
            "academic_year": facts["academic_year"],
            "admission_number": facts["registration_number"],
            "class_name": facts["class_name"],
            "level": loaders.document_level(branding, facts),
            "issued_on": date.today(),
            "deadline": deadline,
            "department": department,
            "faculty": faculty,
            "program": program,
            "reference": reference,
        },
        qr,
    )
    return await _deliver(db, access=access, school_id=school_id, user=current_user,
                          resource="documents.admission_letter", key=str(student_id), filename=filename,
                          body=body, inline=inline, year=facts["academic_year"])


# --- Certificates -------------------------------------------------------------------------


class CertificateRequest(BaseModel):
    student_id: int
    kind: Literal["ACHIEVEMENT", "ENROLLMENT", "COMPLETION", "CONDUCT"] = "ACHIEVEMENT"
    academic_year: Optional[str] = Field(None, max_length=20)
    title: Optional[str] = Field(None, max_length=40)
    subtitle: Optional[str] = Field(None, max_length=60)
    ribbon: Optional[str] = Field(None, max_length=60)
    text: Optional[str] = Field(None, max_length=400)
    issued_on: Optional[date] = None
    signer_name: Optional[str] = Field(None, max_length=80)
    signer_title: Optional[str] = Field(None, max_length=60)
    inline: bool = False
    language: Optional[Literal["EN", "FR"]] = None


@router.post("/certificates", tags=["Documents"])
async def certificate(
    payload: CertificateRequest = Body(...),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    school_id = tenant["school_id"]
    await _authorize(db, school_id, current_user, ISSUERS, payload.student_id, family=False)
    if payload.kind not in KINDS:
        raise HTTPException(status_code=422, detail="Unknown certificate kind")
    student = await loaders.load_student(db, school_id, payload.student_id)
    branding = await loaders.load_branding(db, school_id, _language(current_user, payload.language))
    facts = await loaders.student_facts(db, school_id, student, payload.academic_year)
    issued_on = payload.issued_on or date.today()
    number = f"{payload.kind[:3]}-{student.id:06d}-{issued_on:%Y%m%d}"
    filename = f"certificate-{payload.kind.lower()}-{_slug(student.name)}.pdf"
    access = await _gate(db, school_id, current_user, "documents.certificate", number, filename,
                         facts["academic_year"], None)
    qr = await _qr(db, school_id, branding, v.CERTIFICATE, student.id, k=payload.kind[:3], n=number,
                   y=facts["academic_year"])
    body = render_certificate(
        branding,
        {
            "kind": payload.kind,
            "student_name": student.name,
            "institution": branding.name,
            "class_name": facts["class_name"],
            "academic_year": facts["academic_year"],
            "issued_on": issued_on,
            "number": number,
            "title": payload.title,
            "subtitle": payload.subtitle,
            "ribbon": payload.ribbon,
            "text": payload.text,
            "signer_name": payload.signer_name,
            "signer_title": payload.signer_title,
        },
        qr,
    )
    return await _deliver(db, access=access, school_id=school_id, user=current_user,
                          resource="documents.certificate", key=number, filename=filename,
                          body=body, inline=payload.inline, year=facts["academic_year"])


# --- Report cards --------------------------------------------------------------------------


async def _card_payload(db, school_id, student, academic_year, term, branding, card=None) -> tuple[dict, str]:
    data = await loaders.report_card_data(db, school_id, student, academic_year, term, branding, card)
    data["university"] = loaders.document_level(branding, data["student"]) == "UNIVERSITY"
    record = data.get("report_card_id") or student.id
    qr = await _qr(db, school_id, branding, v.REPORT_CARD, record, st=student.id, y=academic_year, p=term)
    return data, qr


@router.get("/report-cards/{student_id}", tags=["Documents"])
async def report_card(
    student_id: int,
    academic_year: str = Query(..., max_length=20),
    term: int = Query(..., ge=1, le=6),
    inline: bool = Query(False),
    language: Optional[str] = Query(None, pattern="^(EN|FR)$"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    school_id = tenant["school_id"]
    await _authorize(db, school_id, current_user, ACADEMIC_READERS, student_id)
    student = await loaders.load_student(db, school_id, student_id)
    card = await db.scalar(
        select(ReportCard).where(
            ReportCard.school_id == school_id,
            ReportCard.student_id == student_id,
            ReportCard.academic_year == academic_year,
            ReportCard.term == term,
        )
    )
    family = _role(current_user) in FAMILY
    if family:
        if card is None or card.status not in PUBLISHED_CARDS:
            raise HTTPException(status_code=404, detail="Report card not found")
        if await _outstanding_fee(db, school_id, student_id):
            raise HTTPException(status_code=403, detail=OUTSTANDING_FEE)
    branding = await loaders.load_branding(db, school_id, _language(current_user, language))
    filename = f"report-card-{_slug(student.name)}-{academic_year}-{term}.pdf"
    key = f"{student_id}:{academic_year}:{term}"
    access = await _gate(db, school_id, current_user, "documents.report_card", key, filename, academic_year, term)
    data, qr = await _card_payload(db, school_id, student, academic_year, term, branding, card)
    body = render_report_card(branding, data, qr, f"RC-{student.id:06d}-{academic_year}-{term}")
    if family and card is not None and card.status == "PUBLISHED":
        card.status = "DOWNLOADED"
        await db.commit()
    return await _deliver(db, access=access, school_id=school_id, user=current_user,
                          resource="documents.report_card", key=key, filename=filename,
                          body=body, inline=inline, year=academic_year, term=term)


@router.get("/report-cards/class/{class_id}", tags=["Documents"])
async def class_report_cards(
    class_id: int,
    academic_year: str = Query(..., max_length=20),
    term: int = Query(..., ge=1, le=6),
    stream_id: Optional[int] = Query(None),
    inline: bool = Query(False),
    language: Optional[str] = Query(None, pattern="^(EN|FR)$"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Every enrolled student's report card in one PDF, one card per page."""
    school_id = tenant["school_id"]
    if _role(current_user) not in ACADEMIC_READERS:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    klass = await db.get(Class, class_id)
    if klass is None or klass.school_id != school_id:
        raise HTTPException(status_code=404, detail="Class not found")
    stmt = (
        select(Student)
        .join(Enrollment, Enrollment.student_id == Student.id)
        .where(
            Enrollment.school_id == school_id,
            Enrollment.class_id == class_id,
            Enrollment.academic_year == academic_year,
            Enrollment.status == "ACTIVE",
        )
        .order_by(Student.name)
    )
    if stream_id is not None:
        stmt = stmt.where(Enrollment.stream_id == stream_id)
    students = list((await db.scalars(stmt)).all())
    if not students:
        raise HTTPException(status_code=404, detail="No students enrolled in this class for that year")
    if len(students) > 150:
        raise HTTPException(status_code=413, detail="Too many students for one file; filter by stream")

    branding = await loaders.load_branding(db, school_id, _language(current_user, language))
    filename = f"report-cards-{_slug(klass.name)}-{academic_year}-{term}.pdf"
    key = f"class:{class_id}:{stream_id or ''}:{academic_year}:{term}"
    access = await _gate(db, school_id, current_user, "documents.report_card", key, filename, academic_year, term)
    cards = []
    for student in students:
        data, qr = await _card_payload(db, school_id, student, academic_year, term, branding)
        cards.append((data, qr, ""))
    body = render_report_cards(branding, cards)
    return await _deliver(db, access=access, school_id=school_id, user=current_user,
                          resource="documents.report_card", key=key, filename=filename,
                          body=body, inline=inline, year=academic_year, term=term)


# --- Transcripts -------------------------------------------------------------------------


@router.get("/transcripts/{student_id}", tags=["Documents"])
async def transcript(
    student_id: int,
    inline: bool = Query(False),
    language: Optional[str] = Query(None, pattern="^(EN|FR)$"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    school_id = tenant["school_id"]
    await _authorize(db, school_id, current_user, ACADEMIC_READERS, student_id)
    student = await loaders.load_student(db, school_id, student_id)
    branding = await loaders.load_branding(db, school_id, _language(current_user, language))
    filename = f"transcript-{_slug(student.name)}.pdf"
    access = await _gate(db, school_id, current_user, "documents.transcript", str(student_id), filename, None, None)
    data = await loaders.transcript_data(db, school_id, student, branding)
    qr = await _qr(db, school_id, branding, v.TRANSCRIPT, student.id)
    body = render_transcript(branding, data, qr, f"TR-{student.id:06d}")
    return await _deliver(db, access=access, school_id=school_id, user=current_user,
                          resource="documents.transcript", key=str(student_id), filename=filename,
                          body=body, inline=inline)


# --- Invoices and receipts ----------------------------------------------------------------


@router.get("/invoices/{invoice_id}", tags=["Documents"])
async def invoice(
    invoice_id: int,
    inline: bool = Query(False),
    language: Optional[str] = Query(None, pattern="^(EN|FR)$"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    school_id = tenant["school_id"]
    record, data = await loaders.invoice_data(db, school_id, invoice_id)
    await _authorize(db, school_id, current_user, FINANCE_READERS, record.student_id)
    branding = await loaders.load_branding(db, school_id, _language(current_user, language))
    filename = f"invoice-{data['number']}.pdf"
    access = await _gate(db, school_id, current_user, "documents.invoice", str(invoice_id), filename,
                         record.academic_year, None)
    qr = await _qr(db, school_id, branding, v.INVOICE, record.id)
    body = render_invoice(branding, data, qr)
    return await _deliver(db, access=access, school_id=school_id, user=current_user,
                          resource="documents.invoice", key=str(invoice_id), filename=filename,
                          body=body, inline=inline, year=record.academic_year)


async def receipt_response(
    db: AsyncSession,
    school_id: int,
    current_user: dict,
    receipt_id: int,
    inline: bool = False,
    language: Optional[str] = None,
) -> Response:
    """Shared with the legacy /fees/receipts/{id}/download route."""
    record, data = await loaders.receipt_data(db, school_id, receipt_id)
    await _authorize(db, school_id, current_user, FINANCE_READERS, record.student_id)
    branding = await loaders.load_branding(db, school_id, _language(current_user, language))
    filename = f"receipt-{data['number']}.pdf"
    access = await _gate(db, school_id, current_user, "documents.receipt", str(receipt_id), filename,
                         data.get("academic_year"), None)
    qr = await _qr(db, school_id, branding, v.RECEIPT, record.id)
    body = render_receipt(branding, data, qr)
    from datetime import datetime, timezone

    record.downloaded_at = datetime.now(timezone.utc)
    record.downloaded_by = int(current_user["user_id"])
    await db.commit()
    return await _deliver(db, access=access, school_id=school_id, user=current_user,
                          resource="documents.receipt", key=str(receipt_id), filename=filename,
                          body=body, inline=inline, year=data.get("academic_year"))


@router.get("/receipts/{receipt_id}", tags=["Documents"])
async def receipt(
    receipt_id: int,
    inline: bool = Query(False),
    language: Optional[str] = Query(None, pattern="^(EN|FR)$"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    return await receipt_response(db, tenant["school_id"], current_user, receipt_id, inline, language)


# --- Public verification ------------------------------------------------------------------


def _mask(name: Optional[str]) -> Optional[str]:
    """Show enough of a name to match the paper without publishing it in full."""
    if not name:
        return None
    parts = name.split()
    if len(parts) == 1:
        return parts[0]
    return " ".join([parts[0]] + [f"{p[0]}." for p in parts[1:]])


@public_router.get("/{tenant_code}/verify/{token}", tags=["Documents"])
async def verify_document(tenant_code: str, token: str, db: AsyncSession = Depends(get_db)):
    """Public: confirms a document was issued by this institution through the platform."""
    payload = v.read_token(token)
    school = await db.scalar(select(School).where(func.upper(School.code) == tenant_code.strip().upper()))
    if payload is None or school is None or payload.get("s") != school.id:
        return {"valid": False, "reason": "NOT_ISSUED_BY_INSTITUTION"}

    doc_type = payload["t"]
    record_id = payload.get("r")
    result: dict = {
        "valid": True,
        "document_type": v.TYPE_NAMES[doc_type],
        "issued_on": payload.get("d"),
        "institution": {
            "name": school.name,
            "code": school.code,
            "city": school.city,
            "logo_url": (await school_summary(db, school))["logo_url"],
        },
    }

    async def student_summary(student_id: Optional[int]) -> Optional[dict]:
        student = await db.get(Student, student_id) if student_id else None
        if student is None or student.school_id != school.id:
            return None
        return {"name": _mask(student.name), "status": student.status}

    if doc_type in (v.ADMISSION, v.CERTIFICATE, v.TRANSCRIPT):
        summary = await student_summary(record_id)
        if summary is None:
            return {"valid": False, "reason": "RECORD_NOT_FOUND"}
        result["student"] = summary
        if doc_type == v.CERTIFICATE:
            result["certificate"] = {"kind": payload.get("k"), "number": payload.get("n"), "academic_year": payload.get("y")}
    elif doc_type == v.REPORT_CARD:
        summary = await student_summary(payload.get("st"))
        if summary is None:
            return {"valid": False, "reason": "RECORD_NOT_FOUND"}
        result["student"] = summary
        card = await db.scalar(
            select(ReportCard).where(
                ReportCard.school_id == school.id,
                ReportCard.student_id == payload.get("st"),
                ReportCard.academic_year == payload.get("y"),
                ReportCard.term == payload.get("p"),
            )
        )
        result["report_card"] = {
            "academic_year": payload.get("y"),
            "term": payload.get("p"),
            "status": card.status if card else None,
            "average": card.average if card and card.status in PUBLISHED_CARDS else None,
        }
    elif doc_type == v.INVOICE:
        invoice = await db.get(Invoice, record_id)
        if invoice is None or invoice.school_id != school.id:
            return {"valid": False, "reason": "RECORD_NOT_FOUND"}
        result["student"] = await student_summary(invoice.student_id)
        result["invoice"] = {"academic_year": invoice.academic_year, "status": invoice.status,
                             "total": invoice.total_amount, "balance": invoice.balance}
    elif doc_type == v.RECEIPT:
        receipt_row = await db.get(Receipt, record_id)
        if receipt_row is None or receipt_row.school_id != school.id:
            return {"valid": False, "reason": "RECORD_NOT_FOUND"}
        payment = await db.get(Payment, receipt_row.payment_id)
        result["student"] = await student_summary(receipt_row.student_id)
        result["receipt"] = {
            "number": receipt_row.receipt_number,
            "amount": receipt_row.amount if receipt_row.amount is not None else (payment.amount if payment else None),
            "status": receipt_row.status or (payment.status if payment else None),
            "confirmed_at": receipt_row.confirmed_at,
        }
    return result
