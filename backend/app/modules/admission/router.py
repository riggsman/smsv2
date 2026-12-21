"""Admission module - students, enrollments, parent links, auto-invoice."""

import csv
import io
import re
import secrets
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, hash_password
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import Class, Stream
from app.db.models.admission import AdmissionDocument, StudentProfile
from app.db.models.enrollment import Enrollment
from app.db.models.fees import FeeStructure, Invoice
from app.db.models.identity import Parent, ParentLink, Student, User
from app.modules.family_portal.scope import family_student_ids
from app.modules.notifications.dispatch import notify_payload
from app.modules.numbering.service import generate_registration_number
from app.modules.subscriptions.guards import require_downloads_allowed
from app.schemas.admission import (
    AdmissionDocumentResponse,
    AdmissionWizardRequest,
    AdmissionWizardResponse,
    EnrollmentCreateRequest,
    EnrollmentResponse,
    EnrollmentUpdateRequest,
    ParentLinkCreateRequest,
    ParentLinkResponse,
    ParentLinkUpdateRequest,
    StudentCreateRequest,
    StudentProfileUpdateRequest,
    StudentResponse,
    StudentUpdateRequest,
)

router = APIRouter()

UPLOAD_ROOT = Path(__file__).resolve().parents[3] / "uploads" / "admission"

PROFILE_FIELDS = (
    "phone",
    "email",
    "birth_place",
    "address",
    "institution_type",
    "student_category",
    "previous_school",
    "guardian_name",
    "guardian_phone",
    "guardian_email",
    "guardian_relationship",
    "guardian_address",
    "emergency_name",
    "emergency_phone",
    "emergency_email",
    "emergency_relationship",
    "emergency_address",
)


def _parse_date(value):
    if not value or isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def _profile_values(payload) -> dict:
    return {field: getattr(payload, field, None) for field in PROFILE_FIELDS}


async def _create_student_user(
    db: AsyncSession,
    school_id: int,
    name: str,
    phone: Optional[str],
    email: Optional[str],
) -> tuple[int, str]:
    if email:
        existing = await db.execute(select(User.id).where(User.email == email))
        if existing.first():
            raise HTTPException(status_code=409, detail="A user with this email already exists")

    temporary_password = secrets.token_urlsafe(9)
    user = User(
        school_id=school_id,
        user_type="TENANT",
        role="STUDENT",
        name=name,
        phone=phone,
        email=email or None,
        password_hash=hash_password(temporary_password),
        status="ACTIVE",
    )
    db.add(user)
    await db.flush()
    return user.id, temporary_password


async def _create_profile(
    db: AsyncSession,
    school_id: int,
    student_id: int,
    values: dict,
    application_status: str = "SUBMITTED",
    submitted_at: Optional[datetime] = None,
    *,
    academic_year: Optional[str] = None,
    branch_id: Optional[int] = None,
    academic_unit_id: Optional[int] = None,
) -> StudentProfile:
    number, scope = await generate_registration_number(
        db,
        school_id,
        academic_year=academic_year,
        branch_id=branch_id,
        academic_unit_id=academic_unit_id,
    )
    profile = StudentProfile(
        school_id=school_id,
        student_id=student_id,
        registration_number=number,
        branch_id=scope.branch.id if scope.branch else None,
        academic_unit_id=scope.unit.id if scope.unit else None,
        application_status=application_status,
        submitted_at=submitted_at or datetime.utcnow(),
        **values,
    )
    db.add(profile)
    await db.flush()
    return profile


def _document_response(doc: AdmissionDocument) -> dict:
    return {
        "id": doc.id,
        "school_id": doc.school_id,
        "student_id": doc.student_id,
        "document_type": doc.document_type,
        "file_name": doc.file_name,
        "content_type": doc.content_type,
        "file_size": doc.file_size,
        "download_url": f"/api/v1/admission/documents/{doc.id}",
        "created_at": doc.created_at,
    }


def _row_to_student_response(row) -> StudentResponse:
    student, profile, class_obj, stream, enrollment = row
    data = {column.name: getattr(student, column.name) for column in student.__table__.columns}
    data.update({
        "registration_number": profile.registration_number if profile else None,
        "previous_registration_number": profile.previous_registration_number if profile else None,
        "branch_id": profile.branch_id if profile else None,
        "academic_unit_id": profile.academic_unit_id if profile else None,
        "application_status": profile.application_status if profile else None,
        "class_name": class_obj.name if class_obj else None,
        "stream_name": stream.name if stream else None,
        "academic_year": enrollment.academic_year if enrollment else None,
        "track": enrollment.track if enrollment else None,
        "series": enrollment.series if enrollment else None,
    })
    if profile:
        for field in PROFILE_FIELDS:
            data[field] = getattr(profile, field)
    return StudentResponse(**data)


async def _get_student_row(db: AsyncSession, school_id: int, student_id: int):
    result = await db.execute(
        select(Student, StudentProfile, Class, Stream, Enrollment)
        .outerjoin(StudentProfile, StudentProfile.student_id == Student.id)
        .outerjoin(
            Enrollment,
            and_(Enrollment.student_id == Student.id, Enrollment.status == "ACTIVE"),
        )
        .outerjoin(Class, Class.id == Enrollment.class_id)
        .outerjoin(Stream, Stream.id == Enrollment.stream_id)
        .where(and_(Student.id == student_id, Student.school_id == school_id))
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Student not found")
    return row


@router.post("/students", response_model=StudentResponse, status_code=201, tags=["Admission"])
async def create_student(
    payload: StudentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create a student. Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "REGISTRAR"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    user_id, _ = await _create_student_user(db, school_id, payload.name, payload.phone, payload.email)

    obj = Student(
        school_id=school_id,
        user_id=user_id,
        name=payload.name,
        dob=_parse_date(payload.dob),
        gender=payload.gender,
        status=payload.status,
    )
    db.add(obj)
    await db.flush()
    await _create_profile(
        db,
        school_id,
        obj.id,
        _profile_values(payload),
        application_status="ACTIVE",
        submitted_at=datetime.utcnow(),
        academic_year=payload.academic_year,
        branch_id=payload.branch_id,
        academic_unit_id=payload.academic_unit_id,
    )
    await db.commit()
    return _row_to_student_response(await _get_student_row(db, school_id, obj.id))


@router.get("/students", response_model=List[StudentResponse], tags=["Admission"])
async def list_students(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    class_id: Optional[int] = Query(None),
    stream_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    academic_year: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=1000),
):
    """List students for the current school."""
    school_id = tenant["school_id"]
    stmt = (
        select(Student, StudentProfile, Class, Stream, Enrollment)
        .outerjoin(StudentProfile, StudentProfile.student_id == Student.id)
        .outerjoin(
            Enrollment,
            and_(Enrollment.student_id == Student.id, Enrollment.status == "ACTIVE"),
        )
        .outerjoin(Class, Class.id == Enrollment.class_id)
        .outerjoin(Stream, Stream.id == Enrollment.stream_id)
        .where(Student.school_id == school_id)
    )
    allowed_ids = await family_student_ids(db, school_id, current_user)
    if allowed_ids is not None:
        stmt = stmt.where(Student.id.in_(allowed_ids or [-1]))
    if status:
        stmt = stmt.where(Student.status == status)
    if class_id:
        stmt = stmt.where(Enrollment.class_id == class_id)
    if stream_id:
        stmt = stmt.where(Enrollment.stream_id == stream_id)
    if academic_year:
        stmt = stmt.where(Enrollment.academic_year == academic_year)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            or_(
                Student.name.ilike(pattern),
                StudentProfile.registration_number.ilike(pattern),
                StudentProfile.previous_registration_number.ilike(pattern),
                StudentProfile.guardian_name.ilike(pattern),
                StudentProfile.phone.ilike(pattern),
            )
        )
    stmt = stmt.order_by(Student.id).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return [_row_to_student_response(row) for row in result.all()]


_PENDING_APPLICATIONS = {"SUBMITTED", "PENDING", "AWAITING", "AWAITING_APPROVAL", "REVIEW"}
_REJECTED_APPLICATIONS = {"REJECTED", "DECLINED"}
_STUDENT_EXPORT_ROLES = {"PROPRIETOR", "SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "INSTITUTION_ADMIN"}
_STUDENT_EXPORT_COLUMNS = (
    "Name",
    "Registration number",
    "Gender",
    "Date of birth",
    "Phone",
    "Email",
    "Address",
    "Class",
    "Stream",
    "Academic year",
    "Status",
    "Application",
    "Guardian",
    "Guardian phone",
)


def _gender_bucket(value: Optional[str]) -> str:
    gender = (value or "").strip().upper()
    if gender in {"M", "MALE"}:
        return "male"
    if gender in {"F", "FEMALE"}:
        return "female"
    return "other"


def _matches_export_status(student: StudentResponse, status: Optional[str]) -> bool:
    requested = (status or "all").strip().lower()
    if requested in {"", "all"}:
        return True
    application = (student.application_status or "").upper()
    if requested == "enrolled":
        return student.status == "ACTIVE" and application not in _PENDING_APPLICATIONS and application not in _REJECTED_APPLICATIONS
    if requested == "pending":
        return application in _PENDING_APPLICATIONS
    if requested == "rejected":
        return application in _REJECTED_APPLICATIONS
    if requested in {"graduated", "transferred", "inactive"}:
        return student.status == requested.upper()
    return student.status == requested.upper()


def _student_export_row(student: StudentResponse) -> list[str]:
    dob = student.dob.date().isoformat() if student.dob else ""
    return [
        student.name or "",
        student.registration_number or "",
        student.gender or "",
        dob,
        student.phone or "",
        student.email or "",
        student.address or "",
        student.class_name or "Unassigned",
        student.stream_name or "",
        student.academic_year or "",
        student.status or "",
        student.application_status or "",
        student.guardian_name or "",
        student.guardian_phone or "",
    ]


@router.get("/students/export", tags=["Admission"])
async def export_students_csv(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
    academic_year: Optional[str] = Query(None),
    class_name: Optional[str] = Query(None),
    gender: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
):
    """CSV of this school's students for the filters on the proprietor directory."""
    if current_user.get("role") not in _STUDENT_EXPORT_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    stmt = (
        select(Student, StudentProfile, Class, Stream, Enrollment)
        .outerjoin(StudentProfile, StudentProfile.student_id == Student.id)
        .outerjoin(
            Enrollment,
            and_(Enrollment.student_id == Student.id, Enrollment.status == "ACTIVE"),
        )
        .outerjoin(Class, Class.id == Enrollment.class_id)
        .outerjoin(Stream, Stream.id == Enrollment.stream_id)
        .where(Student.school_id == school_id)
        .order_by(Student.name, Student.id)
    )
    year = (academic_year or "").strip()
    if year and year.lower() != "all":
        stmt = stmt.where(Enrollment.academic_year == year)
    result = await db.execute(stmt)
    students = [_row_to_student_response(row) for row in result.all()]

    requested_class = (class_name or "").strip()
    requested_gender = (gender or "all").strip().lower()
    needle = (search or "").strip().lower()
    filtered: list[StudentResponse] = []
    for student in students:
        if requested_class and requested_class.lower() != "all":
            if (student.class_name or "Unassigned") != requested_class:
                continue
        if requested_gender in {"male", "female"} and _gender_bucket(student.gender) != requested_gender:
            continue
        if not _matches_export_status(student, status):
            continue
        if needle:
            haystack = " ".join(
                part
                for part in (
                    student.name,
                    student.registration_number,
                    student.class_name,
                    student.phone,
                    student.email,
                )
                if part
            ).lower()
            if needle not in haystack:
                continue
        filtered.append(student)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(_STUDENT_EXPORT_COLUMNS)
    for student in filtered:
        writer.writerow(_student_export_row(student))
    filename = f"students-{year}.csv" if year and year.lower() != "all" else "students.csv"
    return Response(
        content="\ufeff" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/students/{student_id}", response_model=StudentResponse, tags=["Admission"])
async def get_student(
    student_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a student by ID."""
    school_id = tenant["school_id"]
    return _row_to_student_response(await _get_student_row(db, school_id, student_id))


@router.patch("/students/{student_id}", response_model=StudentResponse, tags=["Admission"])
async def update_student(
    student_id: int,
    payload: StudentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a student. Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Student, student_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")

    update_data = payload.model_dump(exclude_unset=True)
    if "dob" in update_data:
        update_data["dob"] = _parse_date(update_data["dob"])
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    return _row_to_student_response(await _get_student_row(db, school_id, student_id))


@router.patch("/students/{student_id}/profile", response_model=StudentResponse, tags=["Admission"])
async def update_student_profile(
    student_id: int,
    payload: StudentProfileUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    student = await db.get(Student, student_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")

    result = await db.execute(select(StudentProfile).where(StudentProfile.student_id == student_id))
    profile = result.scalar_one_or_none()
    if not profile:
        profile = await _create_profile(db, school_id, student_id, {}, application_status="ACTIVE")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)

    await db.commit()
    return _row_to_student_response(await _get_student_row(db, school_id, student_id))


@router.post(
    "/students/{student_id}/documents",
    response_model=AdmissionDocumentResponse,
    status_code=201,
    tags=["Admission"],
)
async def upload_student_document(
    student_id: int,
    document_type: str = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    student = await db.get(Student, student_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Document must be 10MB or smaller")

    safe_type = re.sub(r"[^A-Z0-9_-]", "_", document_type.upper())[:50]
    suffix = Path(file.filename or "").suffix[:10]
    stored_name = f"{student_id}_{safe_type}_{uuid.uuid4().hex}{suffix}"
    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    storage_path = UPLOAD_ROOT / stored_name
    storage_path.write_bytes(content)

    doc = AdmissionDocument(
        school_id=school_id,
        student_id=student_id,
        document_type=safe_type,
        file_name=file.filename or "document",
        content_type=file.content_type,
        file_size=len(content),
        storage_path=str(storage_path),
        uploaded_by=current_user["user_id"],
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return _document_response(doc)


@router.get("/students/{student_id}/documents", response_model=List[AdmissionDocumentResponse], tags=["Admission"])
async def list_student_documents(
    student_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    school_id = tenant["school_id"]
    student = await db.get(Student, student_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")

    result = await db.execute(
        select(AdmissionDocument).where(
            and_(
                AdmissionDocument.school_id == school_id,
                AdmissionDocument.student_id == student_id,
            )
        )
    )
    return [_document_response(doc) for doc in result.scalars().all()]


@router.get("/documents/{document_id}", tags=["Admission"])
async def download_student_document(
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _access: dict = Depends(require_downloads_allowed),
):
    school_id = tenant["school_id"]
    doc = await db.get(AdmissionDocument, document_id)
    if not doc or doc.school_id != school_id:
        raise HTTPException(status_code=404, detail="Document not found")

    path = Path(doc.storage_path).resolve()
    if path.parent != UPLOAD_ROOT.resolve() or not path.exists():
        raise HTTPException(status_code=404, detail="Document file not found")

    return FileResponse(path, filename=doc.file_name, media_type=doc.content_type or "application/octet-stream")


@router.post("/enrollments", response_model=EnrollmentResponse, status_code=201, tags=["Admission"])
async def create_enrollment(
    payload: EnrollmentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Enroll a student. One enrollment per student per year (FR-4.7). Auto-assign cycle (FR-4.2)."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    student = await db.get(Student, payload.student_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found in your school")

    class_obj = await db.get(Class, payload.class_id)
    if not class_obj or class_obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Class not found in your school")

    stream = await db.get(Stream, payload.stream_id)
    if not stream or stream.school_id != school_id:
        raise HTTPException(status_code=404, detail="Stream not found in your school")

    existing = await db.execute(
        select(Enrollment).where(
            and_(
                Enrollment.school_id == school_id,
                Enrollment.student_id == payload.student_id,
                Enrollment.academic_year == payload.academic_year,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Student already enrolled this academic year")

    enrollment_count = await db.execute(
        select(func.count(Enrollment.id)).where(
            and_(
                Enrollment.school_id == school_id,
                Enrollment.stream_id == payload.stream_id,
                Enrollment.academic_year == payload.academic_year,
                Enrollment.status == "ACTIVE",
            )
        )
    )
    count = enrollment_count.scalar() or 0
    if count >= stream.capacity:
        raise HTTPException(status_code=409, detail="Stream is full")

    cycle = payload.cycle or class_obj.cycle

    obj = Enrollment(
        school_id=school_id,
        academic_year=payload.academic_year,
        student_id=payload.student_id,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        cycle=cycle,
        track=payload.track,
        series=payload.series,
        status="ACTIVE",
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/enrollments", response_model=List[EnrollmentResponse], tags=["Admission"])
async def list_enrollments(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    class_id: Optional[int] = Query(None),
    stream_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List enrollments for the current school."""
    school_id = tenant["school_id"]
    stmt = select(Enrollment).where(Enrollment.school_id == school_id)
    allowed_ids = await family_student_ids(db, school_id, current_user)
    if allowed_ids is not None:
        stmt = stmt.where(Enrollment.student_id.in_(allowed_ids or [-1]))
    if academic_year:
        stmt = stmt.where(Enrollment.academic_year == academic_year)
    if class_id:
        stmt = stmt.where(Enrollment.class_id == class_id)
    if stream_id:
        stmt = stmt.where(Enrollment.stream_id == stream_id)
    if status:
        stmt = stmt.where(Enrollment.status == status)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/enrollments/{enrollment_id}", response_model=EnrollmentResponse, tags=["Admission"])
async def update_enrollment(
    enrollment_id: int,
    payload: EnrollmentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update enrollment (transfer with reason). Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Enrollment, enrollment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Enrollment not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


@router.post("/parent-links", response_model=ParentLinkResponse, status_code=201, tags=["Admission"])
async def create_parent_link(
    payload: ParentLinkCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Link a parent to a student. Role: SCHOOL_ADMIN | PRINCIPAL."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    parent = await db.get(Parent, payload.parent_id)
    if not parent or parent.school_id != school_id:
        raise HTTPException(status_code=404, detail="Parent not found in your school")

    student = await db.get(Student, payload.student_id)
    if not student or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found in your school")

    existing = await db.execute(
        select(ParentLink).where(
            and_(
                ParentLink.parent_id == payload.parent_id,
                ParentLink.student_id == payload.student_id,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Parent link already exists")

    obj = ParentLink(
        school_id=school_id,
        parent_id=payload.parent_id,
        student_id=payload.student_id,
        relationship_type=payload.relationship.upper(),
        verified=False,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/parent-links", response_model=List[ParentLinkResponse], tags=["Admission"])
async def list_parent_links(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    parent_id: Optional[int] = Query(None),
    student_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List parent links for the current school."""
    school_id = tenant["school_id"]
    stmt = select(ParentLink).where(ParentLink.school_id == school_id)
    if parent_id:
        stmt = stmt.where(ParentLink.parent_id == parent_id)
    if student_id:
        stmt = stmt.where(ParentLink.student_id == student_id)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/enroll", response_model=AdmissionWizardResponse, status_code=201, tags=["Admission"])
async def admission_wizard(
    payload: AdmissionWizardRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Admission wizard: create student + enrollment + auto-invoice in one transaction (FR-4.9)."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "REGISTRAR"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    class_obj = await db.get(Class, payload.class_id)
    if not class_obj or class_obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Class not found in your school")

    stream = await db.get(Stream, payload.stream_id)
    if not stream or stream.school_id != school_id:
        raise HTTPException(status_code=404, detail="Stream not found in your school")

    enrollment_count = await db.execute(
        select(func.count(Enrollment.id)).where(
            and_(
                Enrollment.school_id == school_id,
                Enrollment.stream_id == payload.stream_id,
                Enrollment.academic_year == payload.academic_year,
                Enrollment.status == "ACTIVE",
            )
        )
    )
    count = enrollment_count.scalar() or 0
    if count >= stream.capacity:
        raise HTTPException(status_code=409, detail="Stream is full")

    cycle = class_obj.cycle
    user_id, temporary_password = await _create_student_user(
        db,
        school_id,
        payload.student_name,
        payload.phone,
        payload.email,
    )

    student = Student(
        school_id=school_id,
        user_id=user_id,
        name=payload.student_name,
        dob=_parse_date(payload.dob),
        gender=payload.gender,
        status="ACTIVE",
    )
    db.add(student)
    await db.flush()

    profile = await _create_profile(
        db,
        school_id,
        student.id,
        _profile_values(payload),
        academic_year=payload.academic_year,
        branch_id=payload.branch_id,
        academic_unit_id=payload.academic_unit_id,
    )

    enrollment = Enrollment(
        school_id=school_id,
        academic_year=payload.academic_year,
        student_id=student.id,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        cycle=cycle,
        track=payload.track,
        series=payload.series,
        status="ACTIVE",
    )
    db.add(enrollment)
    await db.flush()

    fee_structs = await db.execute(
        select(FeeStructure).where(
            and_(
                FeeStructure.school_id == school_id,
                FeeStructure.academic_year == payload.academic_year,
                FeeStructure.class_id == payload.class_id,
            )
        )
    )
    fee_items = fee_structs.scalars().all()
    total_amount = sum(fs.amount for fs in fee_items)

    invoice = Invoice(
        school_id=school_id,
        student_id=student.id,
        academic_year=payload.academic_year,
        total_amount=total_amount,
        gross_amount=total_amount,
        adjustment_amount=0,
        paid_amount=0,
        balance=total_amount,
        status="UNPAID" if total_amount > 0 else "PAID",
    )
    db.add(invoice)
    await db.flush()

    if payload.parent_id and payload.relationship:
        parent = await db.get(Parent, payload.parent_id)
        if parent and parent.school_id == school_id:
            link = ParentLink(
                school_id=school_id,
                parent_id=payload.parent_id,
                student_id=student.id,
                relationship_type=payload.relationship.upper(),
                verified=False,
            )
            db.add(link)

    await db.commit()
    await db.refresh(student)
    await db.refresh(enrollment)
    await db.refresh(invoice)

    await notify_payload(db, school_id, {
        "event_type": "registration_approved",
        "recipients": [
            {"type": "parent", "id": payload.parent_id},
            {"type": "student", "id": student.id},
        ],
        "variables": {
            "studentName": payload.student_name,
            "academicYear": payload.academic_year,
        },
        "mode": "ordered_fallback",
    })

    return AdmissionWizardResponse(
        student_id=student.id,
        enrollment_id=enrollment.id,
        invoice_id=invoice.id,
        class_display=f"{class_obj.name}{stream.name}",
        total_amount=total_amount,
        status=invoice.status,
        registration_number=profile.registration_number,
        temporary_password=temporary_password,
        invoice_status=invoice.status,
    )


@router.get("/students/{student_id}/stream-capacity", tags=["Admission"])
async def get_stream_capacity(
    student_id: int,
    academic_year: str = Query(...),
    class_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get live stream capacity for a class (FR-4.5)."""
    school_id = tenant["school_id"]

    streams = await db.execute(select(Stream).where(Stream.school_id == school_id))
    stream_list = streams.scalars().all()

    result = []
    for s in stream_list:
        count = await db.execute(
            select(func.count(Enrollment.id)).where(
                and_(
                    Enrollment.school_id == school_id,
                    Enrollment.stream_id == s.id,
                    Enrollment.academic_year == academic_year,
                    Enrollment.class_id == class_id,
                    Enrollment.status == "ACTIVE",
                )
            )
        )
        c = count.scalar() or 0
        result.append({
            "stream_id": s.id,
            "stream_name": s.name,
            "capacity": s.capacity,
            "enrolled": c,
            "available": s.capacity - c,
            "status": "FULL" if c >= s.capacity else "Available",
        })

    return result
