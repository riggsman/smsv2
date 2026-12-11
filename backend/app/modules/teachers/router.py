"""Teachers module - CRUD, assignments, form masters."""

import secrets

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_current_user, hash_password, require_roles
from app.core.tenant import get_tenant_context
from app.db.models.access import Role, UserRole
from app.db.models.identity import InstitutionMembership, User, Teacher
from app.db.models.teachers import TeacherAssignment, FormMaster
from app.db.models.academic_structure import Class, Stream, Subject
from app.schemas.teachers import (
    TeacherCreateRequest,
    TeacherUpdateRequest,
    TeacherAssignmentCreateRequest,
    TeacherAssignmentUpdateRequest,
    FormMasterCreateRequest,
    FormMasterUpdateRequest,
    TeacherResponse,
    TeacherAssignmentResponse,
    FormMasterResponse,
)

router = APIRouter()


# ============================================================
# TEACHERS
# ============================================================

def _teacher_response(teacher: Teacher, user: User, temporary_password: Optional[str] = None) -> TeacherResponse:
    return TeacherResponse(
        id=teacher.id,
        school_id=teacher.school_id,
        user_id=teacher.user_id,
        specialty=teacher.specialty,
        status=teacher.status,
        created_at=teacher.created_at,
        updated_at=teacher.updated_at,
        name=user.name,
        email=user.email or teacher.email,
        phone=user.phone or teacher.phone,
        contract_number=teacher.contract_number,
        address=teacher.address,
        role=user.role,
        temporary_password=temporary_password,
    )


@router.post("", response_model=TeacherResponse, status_code=201, tags=["Teachers"])
async def create_teacher(
    payload: TeacherCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create a staff user and teacher profile. The user id is assigned here."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    name = payload.name.strip()
    phone = payload.phone.strip()
    email = (payload.email or "").strip() or None
    address = (payload.address or "").strip() or None
    specialty = payload.specialty.strip()

    role = await db.get(Role, payload.role_id)
    if (
        role is None
        or role.status != "ACTIVE"
        or (role.school_id is not None and role.school_id != school_id)
        or role.code in {"STUDENT", "PARENT", "SUPER_ADMIN"}
    ):
        raise HTTPException(status_code=400, detail="Choose an active staff role configured for this school")
    if len(role.code) > 30:
        raise HTTPException(status_code=400, detail="This role code is too long to assign to a user")

    subject = await db.scalar(
        select(Subject).where(Subject.school_id == school_id, Subject.name == specialty)
    )
    if subject is None:
        raise HTTPException(status_code=400, detail="Choose a specialty configured for this school")

    if email:
        existing_email = await db.scalar(select(User.id).where(User.email == email))
        if existing_email is not None:
            raise HTTPException(status_code=409, detail="A user with this email already exists")
    existing_phone = await db.scalar(
        select(User.id).where(User.school_id == school_id, User.phone == phone)
    )
    if existing_phone is not None:
        raise HTTPException(status_code=409, detail="A user with this phone number already exists")

    temporary_password = secrets.token_urlsafe(9)
    user = User(
        school_id=school_id,
        user_type="TENANT",
        role=role.code,
        name=name,
        phone=phone,
        email=email,
        password_hash=hash_password(temporary_password),
        status="ACTIVE",
    )
    db.add(user)
    await db.flush()

    membership = InstitutionMembership(
        school_id=school_id,
        user_id=user.id,
        status="ACTIVE",
        is_primary=True,
    )
    db.add(membership)
    await db.flush()
    db.add(UserRole(membership_id=membership.id, role_id=role.id))

    teacher = Teacher(
        school_id=school_id,
        user_id=user.id,
        specialty=specialty,
        status=payload.status,
        phone=phone,
        email=email,
        address=address,
        contract_number=(payload.contract_number or "").strip() or None,
    )
    db.add(teacher)
    await db.commit()
    await db.refresh(teacher)
    await db.refresh(user)
    return _teacher_response(teacher, user, temporary_password)


@router.get("", response_model=List[TeacherResponse], tags=["Teachers"])
async def list_teachers(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    status_filter: Optional[str] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List teachers for the current school, including the linked user name."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "INSTITUTION_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "PROPRIETOR", "TEACHER"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    school_id = tenant["school_id"]
    stmt = (
        select(Teacher, User)
        .join(User, User.id == Teacher.user_id)
        .where(Teacher.school_id == school_id)
    )
    if status_filter:
        stmt = stmt.where(Teacher.status == status_filter)
    stmt = stmt.order_by(User.name).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return [_teacher_response(teacher, user) for teacher, user in result.all()]


# ============================================================
# MY ASSIGNMENTS (Teacher-scoped view - FR-3.5)
# Declared before "/{teacher_id}" so "my-assignments" is not parsed as an int.
# ============================================================

@router.get("/my-assignments", response_model=List[TeacherAssignmentResponse], tags=["Teachers"])
async def get_my_assignments(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
):
    """Get assignments for the current authenticated teacher. Role: TEACHER."""
    if current_user["role"] != "TEACHER":
        raise HTTPException(status_code=403, detail="Only teachers can access this endpoint")

    school_id = tenant["school_id"]
    user_id = current_user["user_id"]

    teacher = await db.execute(select(Teacher).where(and_(
        Teacher.user_id == user_id,
        Teacher.school_id == school_id,
    )))
    teacher_obj = teacher.scalar_one_or_none()
    if not teacher_obj:
        raise HTTPException(status_code=404, detail="Teacher profile not found")

    stmt = select(TeacherAssignment).where(and_(
        TeacherAssignment.school_id == school_id,
        TeacherAssignment.teacher_id == teacher_obj.id,
    ))
    if academic_year:
        stmt = stmt.where(TeacherAssignment.academic_year == academic_year)
    result = await db.execute(stmt)
    return result.scalars().all()


# Declared before "/{teacher_id}" so "assignments" is not parsed as an int.
# ============================================================
# TEACHER ASSIGNMENTS (Secondary: Subject + Classes/Streams)
# ============================================================

@router.post("/assignments", response_model=TeacherAssignmentResponse, status_code=201, tags=["Teachers"])
async def create_teacher_assignment(
    payload: TeacherAssignmentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Assign a teacher to a subject + class + stream. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    # Verify teacher belongs to school
    teacher = await db.get(Teacher, payload.teacher_id)
    if not teacher or teacher.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher not found in your school")

    # Verify subject, class, stream belong to school
    for model, obj_id, name in [
        (Subject, payload.subject_id, "subject"),
        (Class, payload.class_id, "class"),
        (Stream, payload.stream_id, "stream"),
    ]:
        obj = await db.get(model, obj_id)
        if not obj or obj.school_id != school_id:
            raise HTTPException(status_code=404, detail=f"{name} not found or not in your school")

    # Check duplicate assignment (FR-3.2, FR-3.6)
    existing = await db.execute(
        select(TeacherAssignment).where(
            and_(
                TeacherAssignment.school_id == school_id,
                TeacherAssignment.academic_year == payload.academic_year,
                TeacherAssignment.teacher_id == payload.teacher_id,
                TeacherAssignment.subject_id == payload.subject_id,
                TeacherAssignment.class_id == payload.class_id,
                TeacherAssignment.stream_id == payload.stream_id,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="Teacher already assigned to this subject + class + stream for this year",
        )

    obj = TeacherAssignment(
        school_id=school_id,
        academic_year=payload.academic_year,
        teacher_id=payload.teacher_id,
        subject_id=payload.subject_id,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/assignments", response_model=List[TeacherAssignmentResponse], tags=["Teachers"])
async def list_teacher_assignments(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    teacher_id: Optional[int] = Query(None),
    subject_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List teacher assignments for the current school."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "PROPRIETOR"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    school_id = tenant["school_id"]
    stmt = select(TeacherAssignment).where(TeacherAssignment.school_id == school_id)
    if academic_year:
        stmt = stmt.where(TeacherAssignment.academic_year == academic_year)
    if teacher_id:
        stmt = stmt.where(TeacherAssignment.teacher_id == teacher_id)
    if subject_id:
        stmt = stmt.where(TeacherAssignment.subject_id == subject_id)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/assignments/{assignment_id}", response_model=TeacherAssignmentResponse, tags=["Teachers"])
async def get_teacher_assignment(
    assignment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a teacher assignment by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(TeacherAssignment, assignment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher assignment not found")
    return obj


@router.patch("/assignments/{assignment_id}", response_model=TeacherAssignmentResponse, tags=["Teachers"])
async def update_teacher_assignment(
    assignment_id: int,
    payload: TeacherAssignmentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a teacher assignment. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(TeacherAssignment, assignment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher assignment not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/assignments/{assignment_id}", status_code=204, tags=["Teachers"])
async def delete_teacher_assignment(
    assignment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Delete a teacher assignment. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(TeacherAssignment, assignment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher assignment not found")

    await db.delete(obj)
    await db.commit()
    return None



# ============================================================
# FORM MASTERS
# ============================================================

@router.post("/form-masters", response_model=FormMasterResponse, status_code=201, tags=["Teachers"])
async def create_form_master(
    payload: FormMasterCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Assign a form master to a class + stream. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    # Verify teacher, class, stream belong to school
    teacher = await db.get(Teacher, payload.teacher_id)
    if not teacher or teacher.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher not found in your school")

    for model, obj_id, name in [
        (Class, payload.class_id, "class"),
        (Stream, payload.stream_id, "stream"),
    ]:
        obj = await db.get(model, obj_id)
        if not obj or obj.school_id != school_id:
            raise HTTPException(status_code=404, detail=f"{name} not found or not in your school")

    # Check duplicate form master for this class+stream+year
    existing = await db.execute(
        select(FormMaster).where(
            and_(
                FormMaster.school_id == school_id,
                FormMaster.academic_year == payload.academic_year,
                FormMaster.class_id == payload.class_id,
                FormMaster.stream_id == payload.stream_id,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="A form master is already assigned to this class + stream for this year",
        )

    obj = FormMaster(
        school_id=school_id,
        academic_year=payload.academic_year,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        teacher_id=payload.teacher_id,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/form-masters", response_model=List[FormMasterResponse], tags=["Teachers"])
async def list_form_masters(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    class_id: Optional[int] = Query(None),
    stream_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List form masters for the current school."""
    school_id = tenant["school_id"]
    stmt = select(FormMaster).where(FormMaster.school_id == school_id)
    if academic_year:
        stmt = stmt.where(FormMaster.academic_year == academic_year)
    if class_id:
        stmt = stmt.where(FormMaster.class_id == class_id)
    if stream_id:
        stmt = stmt.where(FormMaster.stream_id == stream_id)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/form-masters/{form_master_id}", response_model=FormMasterResponse, tags=["Teachers"])
async def get_form_master(
    form_master_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a form master by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(FormMaster, form_master_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Form master not found")
    return obj


@router.patch("/form-masters/{form_master_id}", response_model=FormMasterResponse, tags=["Teachers"])
async def update_form_master(
    form_master_id: int,
    payload: FormMasterUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a form master. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(FormMaster, form_master_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Form master not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/form-masters/{form_master_id}", status_code=204, tags=["Teachers"])
async def delete_form_master(
    form_master_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Delete a form master assignment. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(FormMaster, form_master_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Form master not found")

    await db.delete(obj)
    await db.commit()
    return None


@router.get("/{teacher_id}", response_model=TeacherResponse, tags=["Teachers"])
async def get_teacher(
    teacher_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a teacher by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(Teacher, teacher_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher not found")
    return obj


@router.patch("/{teacher_id}", response_model=TeacherResponse, tags=["Teachers"])
async def update_teacher(
    teacher_id: int,
    payload: TeacherUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a teacher. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Teacher, teacher_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/{teacher_id}", status_code=204, tags=["Teachers"])
async def deactivate_teacher(
    teacher_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Deactivate a teacher (soft delete - status=INACTIVE). Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Teacher, teacher_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Teacher not found")

    obj.status = "INACTIVE"
    # Also deactivate the associated user
    user = await db.get(User, obj.user_id)
    if user:
        user.status = "INACTIVE"

    await db.commit()
    return None
