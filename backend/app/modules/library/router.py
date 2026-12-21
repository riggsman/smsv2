"""Library: catalogue, copies with barcodes, loans (with fines), reservations and printable
barcode labels. Mounted under /api/v1/library.

Decision 3 (17/12/2026): fines and barcode labels are in the first version. A student's fine
(overdue days x daily rate) is added to their fee invoice as an approved LIBRARY_FINE
adjustment, so it appears on the invoice, the balance and every finance figure.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from io import BytesIO
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.access import InstitutionSetting
from app.db.models.fees import FeeAdjustment, Invoice
from app.db.models.identity import School, Student, User
from app.db.models.library import LibraryCopy, LibraryLoan, LibraryReservation, LibraryTitle
from app.modules.access.service import require_feature
from app.modules.audit.service import record_academic_audit
from app.modules.family_portal.scope import family_student_ids
from app.modules.fees.adjustments import decide, recalculate_invoice

router = APIRouter()
LIBRARIANS = {"LIBRARIAN", "SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "INSTITUTION_ADMIN", "SUPER_ADMIN"}
SETTINGS_KEY = "library_settings"


class LibrarySettings(BaseModel):
    loan_days_student: int = Field(14, ge=1, le=365)
    loan_days_staff: int = Field(30, ge=1, le=365)
    max_loans_student: int = Field(2, ge=1, le=50)
    max_loans_staff: int = Field(5, ge=1, le=50)
    max_renewals: int = Field(1, ge=0, le=10)
    fine_per_day: int = Field(100, ge=0, le=100000)  # francs per overdue day; 0 = no fines
    reservation_hold_days: int = Field(3, ge=1, le=30)


class TitleBody(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    isbn: Optional[str] = Field(None, max_length=20)
    authors: Optional[str] = Field(None, max_length=255)
    publisher: Optional[str] = Field(None, max_length=150)
    year: Optional[int] = Field(None, ge=1400, le=2100)
    category: Optional[str] = Field(None, max_length=60)
    language: Optional[str] = Field(None, max_length=10)
    subject_id: Optional[int] = None
    description: Optional[str] = Field(None, max_length=2000)


class CopiesBody(BaseModel):
    count: int = Field(1, ge=1, le=200)
    shelf: Optional[str] = Field(None, max_length=40)


class CopyUpdate(BaseModel):
    status: Optional[str] = Field(None, pattern="^(AVAILABLE|LOST|WITHDRAWN)$")
    shelf: Optional[str] = Field(None, max_length=40)


class LoanBody(BaseModel):
    barcode: str = Field(..., min_length=1, max_length=40)
    student_id: Optional[int] = None
    staff_user_id: Optional[int] = None

    @model_validator(mode="after")
    def one_borrower(self):
        if bool(self.student_id) == bool(self.staff_user_id):
            raise ValueError("Give either a student or a staff member")
        return self


class ReturnBody(BaseModel):
    barcode: str = Field(..., min_length=1, max_length=40)


class ReservationBody(BaseModel):
    title_id: int
    student_id: Optional[int] = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _require_librarian(current_user: dict) -> None:
    if current_user.get("role") not in LIBRARIANS:
        raise HTTPException(status_code=403, detail="Library staff only")


async def read_settings(db: AsyncSession, school_id: int) -> LibrarySettings:
    raw = await db.scalar(select(InstitutionSetting.value).where(
        InstitutionSetting.school_id == school_id, InstitutionSetting.key == SETTINGS_KEY))
    try:
        return LibrarySettings(**json.loads(raw)) if raw else LibrarySettings()
    except (ValueError, TypeError):
        return LibrarySettings()


async def _copy_by_barcode(db: AsyncSession, school_id: int, barcode: str) -> LibraryCopy:
    copy = await db.scalar(select(LibraryCopy).where(
        LibraryCopy.school_id == school_id, func.upper(LibraryCopy.barcode) == barcode.strip().upper()))
    if copy is None:
        raise HTTPException(status_code=404, detail="No copy has this barcode")
    return copy


async def _next_barcodes(db: AsyncSession, school: School, count: int) -> list[str]:
    prefix = f"{(school.code or f'S{school.id}').upper()}-LIB-"
    existing = (await db.scalars(select(LibraryCopy.barcode).where(
        LibraryCopy.school_id == school.id, LibraryCopy.barcode.like(f"{prefix}%")))).all()
    highest = max((int(b[len(prefix):]) for b in existing if b[len(prefix):].isdigit()), default=0)
    return [f"{prefix}{highest + i:06d}" for i in range(1, count + 1)]


def _overdue_days(loan: LibraryLoan, until: Optional[datetime] = None) -> int:
    end = _aware(until or loan.returned_at or _now())
    days = (end.date() - _aware(loan.due_at).date()).days
    return max(0, days)


async def _title_payload(db: AsyncSession, title: LibraryTitle) -> dict:
    counts = dict((await db.execute(select(LibraryCopy.status, func.count()).where(
        LibraryCopy.title_id == title.id).group_by(LibraryCopy.status))).all())
    waiting = await db.scalar(select(func.count(LibraryReservation.id)).where(
        LibraryReservation.title_id == title.id, LibraryReservation.status == "WAITING")) or 0
    data = {c.name: getattr(title, c.name) for c in LibraryTitle.__table__.columns}
    data["created_at"] = title.created_at.isoformat() if title.created_at else None
    data["updated_at"] = title.updated_at.isoformat() if title.updated_at else None
    data["copies"] = sum(counts.values())
    data["available"] = counts.get("AVAILABLE", 0)
    data["on_loan"] = counts.get("ON_LOAN", 0)
    data["waiting"] = waiting
    return data


async def _loan_payload(db: AsyncSession, loan: LibraryLoan) -> dict:
    copy = await db.get(LibraryCopy, loan.copy_id)
    title = await db.get(LibraryTitle, copy.title_id) if copy else None
    borrower = None
    if loan.student_id:
        student = await db.get(Student, loan.student_id)
        borrower = student.name if student else None
    elif loan.staff_user_id:
        user = await db.get(User, loan.staff_user_id)
        borrower = user.name if user else None
    overdue = _overdue_days(loan) if loan.status == "ON_LOAN" else 0
    return {
        "id": loan.id, "barcode": copy.barcode if copy else None, "title": title.title if title else None,
        "title_id": title.id if title else None, "student_id": loan.student_id, "staff_user_id": loan.staff_user_id,
        "borrower": borrower, "issued_at": loan.issued_at.isoformat(), "due_at": loan.due_at.isoformat(),
        "returned_at": loan.returned_at.isoformat() if loan.returned_at else None, "renewals": loan.renewals,
        "status": loan.status, "overdue_days": overdue, "fine_amount": loan.fine_amount,
    }


async def _active_loans(db: AsyncSession, school_id: int, student_id: Optional[int], user_id: Optional[int]) -> list[LibraryLoan]:
    stmt = select(LibraryLoan).where(LibraryLoan.school_id == school_id, LibraryLoan.status == "ON_LOAN")
    stmt = stmt.where(LibraryLoan.student_id == student_id) if student_id else stmt.where(LibraryLoan.staff_user_id == user_id)
    return list((await db.scalars(stmt)).all())


async def _charge_fine(db: AsyncSession, loan: LibraryLoan, amount: int, actor: int, title: str) -> Optional[int]:
    """Put a student's fine on their invoice as an approved LIBRARY_FINE adjustment."""
    if amount <= 0 or not loan.student_id:
        return None
    invoice = await db.scalar(select(Invoice).where(
        Invoice.school_id == loan.school_id, Invoice.student_id == loan.student_id,
        Invoice.owner_type != "TENANT_SUBSCRIPTION",
    ).order_by(Invoice.academic_year.desc(), Invoice.id.desc()))
    if invoice is None:
        return None  # kept on the loan; no invoice to charge
    adjustment = FeeAdjustment(
        school_id=loan.school_id, student_id=loan.student_id, invoice_id=invoice.id, academic_year=invoice.academic_year,
        kind="LIBRARY_FINE", fee_type=None, mode="AMOUNT", value=amount, amount=amount,
        reason=f"Library fine: {title} returned {_overdue_days(loan)} day(s) late", reference=f"LOAN-{loan.id}",
        status="PENDING", requested_by=actor,
    )
    db.add(adjustment)
    await db.flush()
    decide(adjustment, "APPROVED", actor, "Charged by the library")
    await recalculate_invoice(db, invoice)
    return adjustment.id


async def _serve_reservation(db: AsyncSession, copy: LibraryCopy, settings: LibrarySettings) -> Optional[int]:
    """Hold the returned copy for the oldest waiting reservation of its title."""
    waiting = await db.scalar(select(LibraryReservation).where(
        LibraryReservation.title_id == copy.title_id, LibraryReservation.status == "WAITING",
    ).order_by(LibraryReservation.created_at, LibraryReservation.id))
    if waiting is None:
        copy.status = "AVAILABLE"
        copy.reserved_for = None
        return None
    waiting.status = "READY"
    waiting.ready_at = _now()
    copy.status = "RESERVED"
    copy.reserved_for = waiting.id
    return waiting.id


# ------------------------------------------------------------------ settings

@router.get("/settings", tags=["Library"])
async def get_settings(db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                       tenant: dict = Depends(get_tenant_context), _f: dict = Depends(require_feature("library"))):
    _require_librarian(current_user)
    return (await read_settings(db, tenant["school_id"])).model_dump()


@router.put("/settings", tags=["Library"])
async def put_settings(body: LibrarySettings, db: AsyncSession = Depends(get_db),
                       current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                       _f: dict = Depends(require_feature("library"))):
    if current_user.get("role") not in {"LIBRARIAN", "SCHOOL_ADMIN", "PRINCIPAL", "INSTITUTION_ADMIN"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    school_id = tenant["school_id"]
    row = await db.scalar(select(InstitutionSetting).where(
        InstitutionSetting.school_id == school_id, InstitutionSetting.key == SETTINGS_KEY))
    if row is None:
        db.add(InstitutionSetting(school_id=school_id, key=SETTINGS_KEY, value=json.dumps(body.model_dump())))
    else:
        row.value = json.dumps(body.model_dump())
    await db.commit()
    return body.model_dump()


# ------------------------------------------------------------------ catalogue

@router.get("/titles", tags=["Library"])
async def list_titles(q: Optional[str] = None, db: AsyncSession = Depends(get_db),
                      current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                      _f: dict = Depends(require_feature("library"))):
    """The catalogue with copy counts. Everyone in the school may search it."""
    stmt = select(LibraryTitle).where(LibraryTitle.school_id == tenant["school_id"])
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(LibraryTitle.title.ilike(like), LibraryTitle.authors.ilike(like), LibraryTitle.isbn.ilike(like)))
    rows = (await db.scalars(stmt.order_by(LibraryTitle.title))).all()
    return [await _title_payload(db, row) for row in rows]


@router.post("/titles", status_code=201, tags=["Library"])
async def create_title(body: TitleBody, db: AsyncSession = Depends(get_db),
                       current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                       _f: dict = Depends(require_feature("library"))):
    _require_librarian(current_user)
    school_id = tenant["school_id"]
    if body.isbn and await db.scalar(select(LibraryTitle.id).where(
            LibraryTitle.school_id == school_id, LibraryTitle.isbn == body.isbn.strip())):
        raise HTTPException(status_code=409, detail="A title with this ISBN is already in the catalogue")
    title = LibraryTitle(school_id=school_id, **{**body.model_dump(), "isbn": body.isbn.strip() if body.isbn else None})
    db.add(title)
    await db.commit()
    await db.refresh(title)
    return await _title_payload(db, title)


@router.patch("/titles/{title_id}", tags=["Library"])
async def update_title(title_id: int, body: TitleBody, db: AsyncSession = Depends(get_db),
                       current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                       _f: dict = Depends(require_feature("library"))):
    _require_librarian(current_user)
    title = await db.get(LibraryTitle, title_id)
    if title is None or title.school_id != tenant["school_id"]:
        raise HTTPException(status_code=404, detail="Title not found")
    for key, value in body.model_dump().items():
        setattr(title, key, value)
    await db.commit()
    await db.refresh(title)
    return await _title_payload(db, title)


@router.post("/titles/{title_id}/copies", status_code=201, tags=["Library"])
async def add_copies(title_id: int, body: CopiesBody, db: AsyncSession = Depends(get_db),
                     current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                     _f: dict = Depends(require_feature("library"))):
    """Add copies; each gets the next barcode, e.g. TS-0005-LIB-000001."""
    _require_librarian(current_user)
    school = await db.get(School, tenant["school_id"])
    title = await db.get(LibraryTitle, title_id)
    if title is None or title.school_id != school.id:
        raise HTTPException(status_code=404, detail="Title not found")
    codes = await _next_barcodes(db, school, body.count)
    for code in codes:
        db.add(LibraryCopy(school_id=school.id, title_id=title.id, barcode=code, shelf=body.shelf, status="AVAILABLE"))
    await db.commit()
    return {"barcodes": codes}


@router.get("/copies", tags=["Library"])
async def list_copies(title_id: Optional[int] = None, status: Optional[str] = None, db: AsyncSession = Depends(get_db),
                      current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                      _f: dict = Depends(require_feature("library"))):
    _require_librarian(current_user)
    stmt = select(LibraryCopy).where(LibraryCopy.school_id == tenant["school_id"])
    if title_id:
        stmt = stmt.where(LibraryCopy.title_id == title_id)
    if status:
        stmt = stmt.where(LibraryCopy.status == status.upper())
    rows = (await db.scalars(stmt.order_by(LibraryCopy.barcode))).all()
    return [{"id": r.id, "title_id": r.title_id, "barcode": r.barcode, "shelf": r.shelf, "status": r.status} for r in rows]


@router.patch("/copies/{copy_id}", tags=["Library"])
async def update_copy(copy_id: int, body: CopyUpdate, db: AsyncSession = Depends(get_db),
                      current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                      _f: dict = Depends(require_feature("library"))):
    """Mark a copy lost or withdrawn (or available again), or move it to another shelf."""
    _require_librarian(current_user)
    copy = await db.get(LibraryCopy, copy_id)
    if copy is None or copy.school_id != tenant["school_id"]:
        raise HTTPException(status_code=404, detail="Copy not found")
    if body.status:
        if copy.status == "ON_LOAN" and body.status != "LOST":
            raise HTTPException(status_code=409, detail="Return the copy first")
        if copy.status == "ON_LOAN" and body.status == "LOST":
            loan = await db.scalar(select(LibraryLoan).where(LibraryLoan.copy_id == copy.id, LibraryLoan.status == "ON_LOAN"))
            if loan:
                loan.status = "LOST"
        copy.status = body.status
    if body.shelf is not None:
        copy.shelf = body.shelf
    await db.commit()
    return {"id": copy.id, "barcode": copy.barcode, "status": copy.status, "shelf": copy.shelf}


# ------------------------------------------------------------------ circulation

@router.post("/loans", status_code=201, tags=["Library"])
async def issue(body: LoanBody, db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                tenant: dict = Depends(get_tenant_context), _f: dict = Depends(require_feature("library"))):
    """Lend a copy (by barcode) to a student or a staff member."""
    _require_librarian(current_user)
    school_id = tenant["school_id"]
    settings = await read_settings(db, school_id)
    copy = await _copy_by_barcode(db, school_id, body.barcode)
    if body.student_id:
        student = await db.get(Student, body.student_id)
        if student is None or student.school_id != school_id:
            raise HTTPException(status_code=404, detail="Student not found")
        limit, days = settings.max_loans_student, settings.loan_days_student
    else:
        user = await db.get(User, body.staff_user_id)
        if user is None or user.school_id != school_id or user.role in ("STUDENT", "PARENT"):
            raise HTTPException(status_code=404, detail="Staff member not found")
        limit, days = settings.max_loans_staff, settings.loan_days_staff
    reservation = None
    if copy.status == "RESERVED":
        reservation = await db.get(LibraryReservation, copy.reserved_for) if copy.reserved_for else None
        holder = (reservation.student_id, reservation.staff_user_id) if reservation else (None, None)
        if holder != (body.student_id, body.staff_user_id):
            raise HTTPException(status_code=409, detail="This copy is held for another reader")
    elif copy.status != "AVAILABLE":
        raise HTTPException(status_code=409, detail=f"This copy is {copy.status.lower().replace('_', ' ')}")
    current = await _active_loans(db, school_id, body.student_id, body.staff_user_id)
    if any(_overdue_days(loan) > 0 for loan in current):
        raise HTTPException(status_code=409, detail="The reader has an overdue book; return it first")
    if len(current) >= limit:
        raise HTTPException(status_code=409, detail=f"The reader already has {len(current)} book(s), the limit is {limit}")
    now = _now()
    loan = LibraryLoan(school_id=school_id, copy_id=copy.id, student_id=body.student_id, staff_user_id=body.staff_user_id,
                       issued_at=now, due_at=now + timedelta(days=days), status="ON_LOAN",
                       issued_by=int(current_user["user_id"]))
    db.add(loan)
    copy.status = "ON_LOAN"
    copy.reserved_for = None
    if reservation is not None:
        reservation.status = "FULFILLED"
    await db.flush()
    record_academic_audit(db, school_id=school_id, user_id=int(current_user["user_id"]), action="LIBRARY_ISSUE",
                          entity="library_loan", entity_id=str(loan.id), academic_year=None,
                          new_value={"barcode": copy.barcode, "student_id": body.student_id, "staff_user_id": body.staff_user_id})
    await db.commit()
    await db.refresh(loan)
    return await _loan_payload(db, loan)


@router.post("/loans/return", tags=["Library"])
async def return_copy(body: ReturnBody, db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                      tenant: dict = Depends(get_tenant_context), _f: dict = Depends(require_feature("library"))):
    """Take a copy back. A late student return adds a fine to the student's invoice; a waiting
    reservation gets the copy held for it."""
    _require_librarian(current_user)
    school_id = tenant["school_id"]
    settings = await read_settings(db, school_id)
    copy = await _copy_by_barcode(db, school_id, body.barcode)
    loan = await db.scalar(select(LibraryLoan).where(LibraryLoan.copy_id == copy.id, LibraryLoan.status == "ON_LOAN"))
    if loan is None:
        raise HTTPException(status_code=409, detail="This copy is not on loan")
    now = _now()
    loan.returned_at = now
    loan.returned_to = int(current_user["user_id"])
    loan.status = "RETURNED"
    days = _overdue_days(loan, now)
    title = await db.get(LibraryTitle, copy.title_id)
    if days and settings.fine_per_day and loan.student_id:
        loan.fine_amount = days * settings.fine_per_day
        loan.fine_adjustment_id = await _charge_fine(db, loan, loan.fine_amount, int(current_user["user_id"]), title.title)
    held_for = await _serve_reservation(db, copy, settings)
    record_academic_audit(db, school_id=school_id, user_id=int(current_user["user_id"]), action="LIBRARY_RETURN",
                          entity="library_loan", entity_id=str(loan.id), academic_year=None,
                          new_value={"overdue_days": days, "fine": loan.fine_amount, "held_for_reservation": held_for})
    await db.commit()
    await db.refresh(loan)
    return {**await _loan_payload(db, loan), "held_for_reservation": held_for,
            "fine_on_invoice": loan.fine_adjustment_id is not None}


@router.post("/loans/{loan_id}/renew", tags=["Library"])
async def renew(loan_id: int, db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                tenant: dict = Depends(get_tenant_context), _f: dict = Depends(require_feature("library"))):
    _require_librarian(current_user)
    school_id = tenant["school_id"]
    settings = await read_settings(db, school_id)
    loan = await db.get(LibraryLoan, loan_id)
    if loan is None or loan.school_id != school_id or loan.status != "ON_LOAN":
        raise HTTPException(status_code=404, detail="Active loan not found")
    if _overdue_days(loan):
        raise HTTPException(status_code=409, detail="An overdue book cannot be renewed; return it")
    if loan.renewals >= settings.max_renewals:
        raise HTTPException(status_code=409, detail="No renewals left")
    copy = await db.get(LibraryCopy, loan.copy_id)
    if await db.scalar(select(func.count(LibraryReservation.id)).where(
            LibraryReservation.title_id == copy.title_id, LibraryReservation.status == "WAITING")):
        raise HTTPException(status_code=409, detail="Another reader is waiting for this title")
    days = settings.loan_days_student if loan.student_id else settings.loan_days_staff
    loan.due_at = _aware(loan.due_at) + timedelta(days=days)
    loan.renewals += 1
    await db.commit()
    await db.refresh(loan)
    return await _loan_payload(db, loan)


@router.get("/loans", tags=["Library"])
async def list_loans(status: Optional[str] = None, overdue: bool = False, student_id: Optional[int] = None,
                     db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                     tenant: dict = Depends(get_tenant_context), _f: dict = Depends(require_feature("library"))):
    _require_librarian(current_user)
    stmt = select(LibraryLoan).where(LibraryLoan.school_id == tenant["school_id"])
    if status:
        stmt = stmt.where(LibraryLoan.status == status.upper())
    if overdue:
        stmt = stmt.where(LibraryLoan.status == "ON_LOAN", LibraryLoan.due_at < _now())
    if student_id:
        stmt = stmt.where(LibraryLoan.student_id == student_id)
    rows = (await db.scalars(stmt.order_by(LibraryLoan.due_at))).all()
    return [await _loan_payload(db, row) for row in rows]


# ------------------------------------------------------------------ reservations and the reader's own view

async def _reader(db: AsyncSession, school_id: int, current_user: dict, student_id: Optional[int]) -> tuple[Optional[int], Optional[int]]:
    """(student_id, staff_user_id) of the reader the caller acts for."""
    allowed = await family_student_ids(db, school_id, current_user)
    if allowed is None:
        if student_id and current_user.get("role") in LIBRARIANS:
            return student_id, None
        return None, int(current_user["user_id"])
    if student_id is None:
        if len(allowed) != 1:
            raise HTTPException(status_code=422, detail="Choose a child (student_id)")
        return allowed[0], None
    if student_id not in allowed:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    return student_id, None


@router.post("/reservations", status_code=201, tags=["Library"])
async def reserve(body: ReservationBody, db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                  tenant: dict = Depends(get_tenant_context), _f: dict = Depends(require_feature("library"))):
    """Reserve a title. Only when no copy is available; one active reservation per reader and title."""
    school_id = tenant["school_id"]
    if current_user.get("role") == "PARENT":
        raise HTTPException(status_code=403, detail="Students reserve books themselves")
    student_id, user_id = await _reader(db, school_id, current_user, body.student_id)
    title = await db.get(LibraryTitle, body.title_id)
    if title is None or title.school_id != school_id:
        raise HTTPException(status_code=404, detail="Title not found")
    if await db.scalar(select(func.count(LibraryCopy.id)).where(
            LibraryCopy.title_id == title.id, LibraryCopy.status == "AVAILABLE")):
        raise HTTPException(status_code=409, detail="A copy is on the shelf; ask the library to lend it")
    mine = select(func.count(LibraryReservation.id)).where(
        LibraryReservation.title_id == title.id, LibraryReservation.status.in_(("WAITING", "READY")))
    mine = mine.where(LibraryReservation.student_id == student_id) if student_id else mine.where(LibraryReservation.staff_user_id == user_id)
    if await db.scalar(mine):
        raise HTTPException(status_code=409, detail="You already reserved this title")
    reservation = LibraryReservation(school_id=school_id, title_id=title.id, student_id=student_id, staff_user_id=user_id)
    db.add(reservation)
    await db.commit()
    await db.refresh(reservation)
    position = await db.scalar(select(func.count(LibraryReservation.id)).where(
        LibraryReservation.title_id == title.id, LibraryReservation.status == "WAITING",
        LibraryReservation.id <= reservation.id))
    return {"id": reservation.id, "title": title.title, "status": reservation.status, "position": position}


@router.post("/reservations/{reservation_id}/cancel", tags=["Library"])
async def cancel_reservation(reservation_id: int, db: AsyncSession = Depends(get_db),
                             current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                             _f: dict = Depends(require_feature("library"))):
    school_id = tenant["school_id"]
    reservation = await db.get(LibraryReservation, reservation_id)
    if reservation is None or reservation.school_id != school_id or reservation.status not in ("WAITING", "READY"):
        raise HTTPException(status_code=404, detail="Active reservation not found")
    if current_user.get("role") not in LIBRARIANS:
        student_id, user_id = await _reader(db, school_id, current_user, reservation.student_id)
        if (reservation.student_id, reservation.staff_user_id) != (student_id, user_id):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
    was_ready = reservation.status == "READY"
    reservation.status = "CANCELLED"
    if was_ready:
        copy = await db.scalar(select(LibraryCopy).where(LibraryCopy.reserved_for == reservation.id))
        if copy is not None:
            await _serve_reservation(db, copy, await read_settings(db, school_id))
    await db.commit()
    return {"id": reservation.id, "status": "CANCELLED"}


@router.get("/reservations", tags=["Library"])
async def list_reservations(status: Optional[str] = None, db: AsyncSession = Depends(get_db),
                            current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                            _f: dict = Depends(require_feature("library"))):
    _require_librarian(current_user)
    stmt = select(LibraryReservation).where(LibraryReservation.school_id == tenant["school_id"])
    if status:
        stmt = stmt.where(LibraryReservation.status == status.upper())
    out = []
    for r in (await db.scalars(stmt.order_by(LibraryReservation.created_at))).all():
        title = await db.get(LibraryTitle, r.title_id)
        student = await db.get(Student, r.student_id) if r.student_id else None
        out.append({"id": r.id, "title": title.title if title else None, "student_id": r.student_id,
                    "reader": student.name if student else None, "status": r.status,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                    "ready_at": r.ready_at.isoformat() if r.ready_at else None})
    return out


@router.get("/me", tags=["Library"])
async def my_library(student_id: Optional[int] = None, db: AsyncSession = Depends(get_db),
                     current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                     _f: dict = Depends(require_feature("library"))):
    """A reader's loans (with due dates, overdue days and fines) and reservations."""
    school_id = tenant["school_id"]
    sid, uid = await _reader(db, school_id, current_user, student_id)
    loans = select(LibraryLoan).where(LibraryLoan.school_id == school_id)
    loans = loans.where(LibraryLoan.student_id == sid) if sid else loans.where(LibraryLoan.staff_user_id == uid)
    reservations = select(LibraryReservation).where(LibraryReservation.school_id == school_id,
                                                    LibraryReservation.status.in_(("WAITING", "READY")))
    reservations = reservations.where(LibraryReservation.student_id == sid) if sid else reservations.where(LibraryReservation.staff_user_id == uid)
    out_res = []
    for r in (await db.scalars(reservations)).all():
        title = await db.get(LibraryTitle, r.title_id)
        out_res.append({"id": r.id, "title": title.title if title else None, "status": r.status,
                        "ready_at": r.ready_at.isoformat() if r.ready_at else None})
    return {
        "student_id": sid,
        "loans": [await _loan_payload(db, loan) for loan in (await db.scalars(loans.order_by(LibraryLoan.issued_at.desc()))).all()],
        "reservations": out_res,
        "settings": (await read_settings(db, school_id)).model_dump(),
    }


# ------------------------------------------------------------------ barcode labels

@router.get("/labels.pdf", tags=["Library"])
async def labels(title_id: Optional[int] = Query(None), db: AsyncSession = Depends(get_db),
                 current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                 _f: dict = Depends(require_feature("library"))):
    """Printable barcode labels (A4, 3 x 8) for one title's copies, or for every copy."""
    _require_librarian(current_user)
    from reportlab.graphics.barcode import code128
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as pdf_canvas

    from app.modules.branding.watermark import draw_watermark, school_logo

    school_id = tenant["school_id"]
    school = await db.get(School, school_id)
    stmt = select(LibraryCopy, LibraryTitle).join(LibraryTitle, LibraryTitle.id == LibraryCopy.title_id).where(
        LibraryCopy.school_id == school_id, LibraryCopy.status != "WITHDRAWN")
    if title_id:
        stmt = stmt.where(LibraryCopy.title_id == title_id)
    rows = (await db.execute(stmt.order_by(LibraryCopy.barcode))).all()
    if not rows:
        raise HTTPException(status_code=404, detail="No copies to label")
    logo = await school_logo(db, school_id)
    buffer = BytesIO()
    c = pdf_canvas.Canvas(buffer, pagesize=A4)
    c.setTitle(f"Library labels - {school.name}")
    width, height = A4
    cols, per_page = 3, 24
    cell_w, cell_h = (width - 20 * mm) / cols, (height - 20 * mm) / 8
    for index, (copy, title) in enumerate(rows):
        if index % per_page == 0:
            if index:
                c.showPage()
            draw_watermark(c, logo, width, height)
        slot = index % per_page
        x = 10 * mm + (slot % cols) * cell_w
        y = height - 10 * mm - (slot // cols + 1) * cell_h
        c.setStrokeGray(0.85)
        c.rect(x + 1.5 * mm, y + 1.5 * mm, cell_w - 3 * mm, cell_h - 3 * mm)
        c.setFont("Helvetica-Bold", 7)
        c.drawString(x + 4 * mm, y + cell_h - 7 * mm, (school.name or "")[:42])
        c.setFont("Helvetica", 7)
        c.drawString(x + 4 * mm, y + cell_h - 11 * mm, (title.title or "")[:48])
        barcode = code128.Code128(copy.barcode, barHeight=11 * mm, barWidth=0.32 * mm)
        barcode.drawOn(c, x + 4 * mm, y + 7 * mm)
        c.setFont("Helvetica", 7)
        c.drawString(x + 4 * mm, y + 3.5 * mm, f"{copy.barcode}   {copy.shelf or ''}")
    c.showPage()
    c.save()
    return Response(content=buffer.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="library-labels.pdf"'})
