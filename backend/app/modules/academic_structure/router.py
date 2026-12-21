"""Academic structure module - CRUD for classes, streams, classrooms, subjects, stream assignments."""

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import (
    Class, ClassForm, ClassSection, Stream, Classroom, Subject, StreamAssignment
)
from app.db.models.identity import School
from app.modules.academic_calendar.service import get_institution_type_code
from app.schemas.academic_structure.request import (
    ClassFormCreateRequest,
    ClassFormUpdateRequest,
    ClassSectionCreateRequest,
    ClassSectionUpdateRequest,
)
from app.schemas.academic_structure.response import (
    ClassFormOption,
    ClassFormResponse,
    ClassSectionOption,
    ClassSectionResponse,
)
from app.schemas.academic_structure import (
    ClassCreateRequest, ClassUpdateRequest, ClassResponse,
    StreamCreateRequest, StreamUpdateRequest, StreamResponse,
    ClassroomCreateRequest, ClassroomUpdateRequest, ClassroomResponse,
    SubjectCreateRequest, SubjectUpdateRequest, SubjectResponse,
    StreamAssignmentCreateRequest, StreamAssignmentUpdateRequest, StreamAssignmentResponse,
)

router = APIRouter()


def class_level_for_institution(code: Optional[str]) -> Optional[str]:
    """Class level follows the institution type assigned by the platform."""
    normalized = (code or "").strip().upper().replace("-", "_").replace(" ", "_")
    if not normalized:
        return None
    if normalized in {"UNIVERSITY", "HIGHER_EDUCATION"}:
        return "UNIVERSITY"
    if normalized == "PRIMARY":
        return "PRIMARY"
    return "SECONDARY"


async def institution_class_level(db: AsyncSession, school_id: int) -> str:
    level = class_level_for_institution(await get_institution_type_code(db, school_id))
    if level is None:
        raise HTTPException(
            status_code=400,
            detail="The platform has not set this institution's level",
        )
    return level


def normalize_section_code(value: str) -> str:
    code = (value or "").strip().upper().replace("-", "_").replace(" ", "_")
    if not re.fullmatch(r"[A-Z0-9_]{2,20}", code):
        raise HTTPException(
            status_code=400,
            detail="Section code must be 2 to 20 letters, numbers, or underscores",
        )
    return code


async def require_active_class_section(db: AsyncSession, code: str) -> str:
    normalized = (code or "").strip().upper()
    section = await db.scalar(
        select(ClassSection).where(
            ClassSection.code == normalized,
            ClassSection.status == "ACTIVE",
        )
    )
    if section is None:
        raise HTTPException(
            status_code=400,
            detail="Select a section configured by the platform",
        )
    return section.code


async def require_active_class_form(db: AsyncSession, cycle: Optional[str], name: Optional[str]) -> ClassForm:
    cycle_value = (cycle or "").strip()
    name_value = (name or "").strip()
    if not cycle_value or not name_value:
        raise HTTPException(
            status_code=400,
            detail="Select a cycle and a form configured by the platform",
        )
    row = await db.scalar(
        select(ClassForm).where(
            ClassForm.status == "ACTIVE",
            func.lower(ClassForm.cycle) == cycle_value.lower(),
            func.lower(ClassForm.name) == name_value.lower(),
        )
    )
    if row is None:
        raise HTTPException(
            status_code=400,
            detail="Select a form configured by the platform for this cycle",
        )
    return row


def require_platform_admin(current_user: dict[str, Any]) -> None:
    if current_user.get("user_type") != "PLATFORM" or current_user.get("role") not in (
        "SUPER_ADMIN",
        "PLATFORM_ADMIN",
    ):
        raise HTTPException(status_code=403, detail="Platform administrator access required")


platform_router = APIRouter()
class_forms_platform_router = APIRouter()


@router.get("/sections", response_model=list[ClassSectionOption], tags=["Academic Structure"])
async def list_class_sections(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Active class sections configured by the platform."""
    result = await db.execute(
        select(ClassSection)
        .where(ClassSection.status == "ACTIVE")
        .order_by(ClassSection.name)
    )
    return result.scalars().all()


@router.get("/class-forms", response_model=list[ClassFormOption], tags=["Academic Structure"])
async def list_class_forms(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    cycle: Optional[str] = Query(None),
):
    """Active forms for each cycle, configured by the platform."""
    stmt = select(ClassForm).where(ClassForm.status == "ACTIVE")
    if cycle and cycle.strip():
        stmt = stmt.where(func.lower(ClassForm.cycle) == cycle.strip().lower())
    stmt = stmt.order_by(ClassForm.cycle, ClassForm.sort_order, ClassForm.name)
    result = await db.execute(stmt)
    return result.scalars().all()


@class_forms_platform_router.get("", response_model=list[ClassFormResponse], tags=["Platform Class Forms"])
async def list_platform_class_forms(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    result = await db.execute(select(ClassForm).order_by(ClassForm.cycle, ClassForm.sort_order, ClassForm.name))
    return result.scalars().all()


@class_forms_platform_router.post("", response_model=ClassFormResponse, status_code=201, tags=["Platform Class Forms"])
async def create_platform_class_form(
    payload: ClassFormCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    cycle = payload.cycle.strip()
    name = payload.name.strip()
    existing = await db.scalar(
        select(ClassForm).where(
            func.lower(ClassForm.cycle) == cycle.lower(),
            func.lower(ClassForm.name) == name.lower(),
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="A form with this name already exists for this cycle")
    obj = ClassForm(
        cycle=cycle,
        name=name,
        description=payload.description.strip() if payload.description else None,
        sort_order=payload.sort_order,
        status=payload.status,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@class_forms_platform_router.patch("/{form_id}", response_model=ClassFormResponse, tags=["Platform Class Forms"])
async def update_platform_class_form(
    form_id: int,
    payload: ClassFormUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    obj = await db.get(ClassForm, form_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Form not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        if isinstance(value, str):
            value = value.strip()
        setattr(obj, field, value)
    duplicate = await db.scalar(
        select(ClassForm).where(
            ClassForm.id != obj.id,
            func.lower(ClassForm.cycle) == obj.cycle.lower(),
            func.lower(ClassForm.name) == obj.name.lower(),
        )
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="A form with this name already exists for this cycle")
    await db.commit()
    await db.refresh(obj)
    return obj


@platform_router.get("", response_model=list[ClassSectionResponse], tags=["Platform Class Sections"])
async def list_platform_class_sections(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    result = await db.execute(select(ClassSection).order_by(ClassSection.name))
    return result.scalars().all()


@platform_router.post("", response_model=ClassSectionResponse, status_code=201, tags=["Platform Class Sections"])
async def create_platform_class_section(
    payload: ClassSectionCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    code = normalize_section_code(payload.code)
    existing = await db.scalar(select(ClassSection).where(ClassSection.code == code))
    if existing:
        raise HTTPException(status_code=409, detail="A section with this code already exists")
    obj = ClassSection(
        code=code,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        status=payload.status,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@platform_router.patch("/{section_id}", response_model=ClassSectionResponse, tags=["Platform Class Sections"])
async def update_platform_class_section(
    section_id: int,
    payload: ClassSectionUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    require_platform_admin(current_user)
    obj = await db.get(ClassSection, section_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Section not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        if isinstance(value, str):
            value = value.strip()
        setattr(obj, field, value)
    await db.commit()
    await db.refresh(obj)
    return obj


async def resolve_branch(db: AsyncSession, tenant: dict, branch_id: Optional[int]) -> Optional[int]:
    """The campus for a new class or classroom. A branch administrator creates in their own
    branch (the only one, or one of theirs); others choose any branch of the school or none."""
    from app.db.models.numbering import SchoolBranch

    scope = tenant.get("branch_ids") if tenant.get("branch_restricted") else None
    if scope:
        allowed = [b for b in scope if b]
        if branch_id is None:
            if len(allowed) != 1:
                raise HTTPException(status_code=422, detail="Choose one of your branches")
            return allowed[0]
        if branch_id not in allowed:
            raise HTTPException(status_code=403, detail="You can only create records in your own branches")
        return branch_id
    if branch_id is None:
        return None
    branch = await db.get(SchoolBranch, branch_id)
    if branch is None or branch.school_id != tenant["school_id"]:
        raise HTTPException(status_code=422, detail="Choose a branch of this school")
    return branch_id


# ============================================================
# CLASSES
# ============================================================

@router.post("/classes", response_model=ClassResponse, status_code=201, tags=["Academic Structure"])
async def create_class(
    payload: ClassCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create a new class. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    level = await institution_class_level(db, school_id)
    section = await require_active_class_section(db, payload.section)
    class_form = await require_active_class_form(db, payload.cycle, payload.name)

    branch_id = await resolve_branch(db, tenant, payload.branch_id)
    # A class name and level are unique per campus (branch). Checked without the branch
    # filter so a branch administrator cannot duplicate another campus's class silently.
    existing = await db.execute(
        select(Class).where(
            and_(
                Class.school_id == school_id,
                Class.name == class_form.name,
                Class.level == level,
                Class.branch_id.is_(None) if branch_id is None else Class.branch_id == branch_id,
            )
        ).execution_options(skip_branch_scope=True)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Class with this name and level already exists at this campus")

    obj = Class(
        school_id=school_id,
        section=section,
        level=level,
        name=class_form.name,
        cycle=class_form.cycle,
        branch_id=branch_id,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/classes", response_model=List[ClassResponse], tags=["Academic Structure"])
async def list_classes(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    level: Optional[str] = Query(None),
    section: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List classes for the current school."""
    school_id = tenant["school_id"]
    stmt = select(Class).where(Class.school_id == school_id)
    if level:
        stmt = stmt.where(Class.level == level)
    if section:
        stmt = stmt.where(Class.section == section)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/classes/{class_id}", response_model=ClassResponse, tags=["Academic Structure"])
async def get_class(
    class_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a class by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(Class, class_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Class not found")
    return obj


@router.patch("/classes/{class_id}", response_model=ClassResponse, tags=["Academic Structure"])
async def update_class(
    class_id: int,
    payload: ClassUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a class. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Class, class_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Class not found")

    update_data = payload.model_dump(exclude_unset=True)
    update_data.pop("level", None)
    update_data["level"] = await institution_class_level(db, school_id)
    if "section" in update_data:
        update_data["section"] = await require_active_class_section(db, update_data.get("section") or "")
    if "name" in update_data or "cycle" in update_data:
        class_form = await require_active_class_form(
            db,
            update_data.get("cycle", obj.cycle),
            update_data.get("name", obj.name),
        )
        update_data["name"] = class_form.name
        update_data["cycle"] = class_form.cycle
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/classes/{class_id}", status_code=204, tags=["Academic Structure"])
async def delete_class(
    class_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Delete a class. Role: SCHOOL_ADMIN. RESTRICT if enrollments exist."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Class, class_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Class not found")

    # Check if enrollments exist
    from app.db.models.enrollment import Enrollment
    has_enrollments = await db.execute(
        select(Enrollment).where(Enrollment.class_id == class_id).limit(1)
    )
    if has_enrollments.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="Cannot delete class: enrollments exist for this class",
        )

    await db.delete(obj)
    await db.commit()
    return None


# ============================================================
# STREAMS
# ============================================================

@router.post("/streams", response_model=StreamResponse, status_code=201, tags=["Academic Structure"])
async def create_stream(
    payload: StreamCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create a new stream. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    existing = await db.execute(
        select(Stream).where(
            and_(
                Stream.school_id == school_id,
                Stream.name == payload.name,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Stream with this name already exists")

    obj = Stream(
        school_id=school_id,
        name=payload.name,
        capacity=payload.capacity,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/streams", response_model=List[StreamResponse], tags=["Academic Structure"])
async def list_streams(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List streams for the current school."""
    school_id = tenant["school_id"]
    stmt = select(Stream).where(Stream.school_id == school_id).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/streams/{stream_id}", response_model=StreamResponse, tags=["Academic Structure"])
async def get_stream(
    stream_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a stream by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(Stream, stream_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Stream not found")
    return obj


@router.patch("/streams/{stream_id}", response_model=StreamResponse, tags=["Academic Structure"])
async def update_stream(
    stream_id: int,
    payload: StreamUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a stream. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Stream, stream_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Stream not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/streams/{stream_id}", status_code=204, tags=["Academic Structure"])
async def delete_stream(
    stream_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Delete a stream. Role: SCHOOL_ADMIN. RESTRICT if enrollments exist."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Stream, stream_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Stream not found")

    from app.db.models.enrollment import Enrollment
    has_enrollments = await db.execute(
        select(Enrollment).where(Enrollment.stream_id == stream_id).limit(1)
    )
    if has_enrollments.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="Cannot delete stream: enrollments exist for this stream",
        )

    await db.delete(obj)
    await db.commit()
    return None


# ============================================================
# CLASSROOMS
# ============================================================

@router.post("/classrooms", response_model=ClassroomResponse, status_code=201, tags=["Academic Structure"])
async def create_classroom(
    payload: ClassroomCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create a new classroom. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = Classroom(
        school_id=school_id,
        name=payload.name,
        capacity=payload.capacity,
        block=payload.block,
        branch_id=await resolve_branch(db, tenant, payload.branch_id),
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/classrooms", response_model=List[ClassroomResponse], tags=["Academic Structure"])
async def list_classrooms(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List classrooms for the current school."""
    school_id = tenant["school_id"]
    stmt = select(Classroom).where(Classroom.school_id == school_id).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/classrooms/{classroom_id}", response_model=ClassroomResponse, tags=["Academic Structure"])
async def get_classroom(
    classroom_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a classroom by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(Classroom, classroom_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Classroom not found")
    return obj


@router.patch("/classrooms/{classroom_id}", response_model=ClassroomResponse, tags=["Academic Structure"])
async def update_classroom(
    classroom_id: int,
    payload: ClassroomUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a classroom. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Classroom, classroom_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Classroom not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/classrooms/{classroom_id}", status_code=204, tags=["Academic Structure"])
async def delete_classroom(
    classroom_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Delete a classroom. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Classroom, classroom_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Classroom not found")

    await db.delete(obj)
    await db.commit()
    return None


# ============================================================
# SUBJECTS
# ============================================================

@router.post("/subjects", response_model=SubjectResponse, status_code=201, tags=["Academic Structure"])
async def create_subject(
    payload: SubjectCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create a new subject. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    existing = await db.execute(
        select(Subject).where(
            and_(
                Subject.school_id == school_id,
                Subject.code == payload.code,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Subject with this code already exists")

    obj = Subject(
        school_id=school_id,
        name=payload.name,
        code=payload.code,
        cycle=payload.cycle,
        credits=payload.credits,
        coefficient=payload.coefficient,
        department=payload.department,
        level=payload.level,
        semester=payload.semester,
        course_type=payload.course_type,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/subjects", response_model=List[SubjectResponse], tags=["Academic Structure"])
async def list_subjects(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    cycle: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List subjects for the current school."""
    school_id = tenant["school_id"]
    stmt = select(Subject).where(Subject.school_id == school_id)
    if cycle:
        stmt = stmt.where(Subject.cycle == cycle)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/subjects/{subject_id}", response_model=SubjectResponse, tags=["Academic Structure"])
async def get_subject(
    subject_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a subject by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(Subject, subject_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Subject not found")
    return obj


@router.patch("/subjects/{subject_id}", response_model=SubjectResponse, tags=["Academic Structure"])
async def update_subject(
    subject_id: int,
    payload: SubjectUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a subject. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Subject, subject_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Subject not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/subjects/{subject_id}", status_code=204, tags=["Academic Structure"])
async def delete_subject(
    subject_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Delete a subject. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(Subject, subject_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Subject not found")

    await db.delete(obj)
    await db.commit()
    return None


# ============================================================
# STREAM ASSIGNMENTS
# ============================================================

@router.post("/stream-assignments", response_model=StreamAssignmentResponse, status_code=201, tags=["Academic Structure"])
async def create_stream_assignment(
    payload: StreamAssignmentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Create a stream assignment (Class + Stream + Classroom for a year). Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]

    # Verify class, stream, classroom belong to school
    for model, obj_id, name in [
        (Class, payload.class_id, "class"),
        (Stream, payload.stream_id, "stream"),
        (Classroom, payload.classroom_id, "classroom"),
    ]:
        obj = await db.get(model, obj_id)
        if not obj or obj.school_id != school_id:
            raise HTTPException(status_code=404, detail=f"{name} not found or not in your school")

    # Check duplicate
    existing = await db.execute(
        select(StreamAssignment).where(
            and_(
                StreamAssignment.school_id == school_id,
                StreamAssignment.academic_year == payload.academic_year,
                StreamAssignment.class_id == payload.class_id,
                StreamAssignment.stream_id == payload.stream_id,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="Stream assignment for this Class+Stream+Year already exists",
        )

    obj = StreamAssignment(
        school_id=school_id,
        academic_year=payload.academic_year,
        class_id=payload.class_id,
        stream_id=payload.stream_id,
        classroom_id=payload.classroom_id,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/stream-assignments", response_model=List[StreamAssignmentResponse], tags=["Academic Structure"])
async def list_stream_assignments(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    academic_year: Optional[str] = Query(None),
    class_id: Optional[int] = Query(None),
    stream_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """List stream assignments for the current school."""
    school_id = tenant["school_id"]
    stmt = select(StreamAssignment).where(StreamAssignment.school_id == school_id)
    if academic_year:
        stmt = stmt.where(StreamAssignment.academic_year == academic_year)
    if class_id:
        stmt = stmt.where(StreamAssignment.class_id == class_id)
    if stream_id:
        stmt = stmt.where(StreamAssignment.stream_id == stream_id)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/stream-assignments/{assignment_id}", response_model=StreamAssignmentResponse, tags=["Academic Structure"])
async def get_stream_assignment(
    assignment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Get a stream assignment by ID."""
    school_id = tenant["school_id"]
    obj = await db.get(StreamAssignment, assignment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Stream assignment not found")
    return obj


@router.patch("/stream-assignments/{assignment_id}", response_model=StreamAssignmentResponse, tags=["Academic Structure"])
async def update_stream_assignment(
    assignment_id: int,
    payload: StreamAssignmentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Update a stream assignment. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(StreamAssignment, assignment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Stream assignment not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(obj, field, value)

    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/stream-assignments/{assignment_id}", status_code=204, tags=["Academic Structure"])
async def delete_stream_assignment(
    assignment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Delete a stream assignment. Role: SCHOOL_ADMIN."""
    if current_user["role"] not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    obj = await db.get(StreamAssignment, assignment_id)
    if not obj or obj.school_id != school_id:
        raise HTTPException(status_code=404, detail="Stream assignment not found")

    await db.delete(obj)
    await db.commit()
    return None
