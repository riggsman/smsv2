from io import BytesIO
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.identity import School
from app.modules.curriculum.excel import (
    build_gce_template,
    build_university_template,
    parse_gce_workbook,
    parse_university_workbook,
)
from app.modules.curriculum.schemas import (
    CurriculumOverviewResponse,
    CurriculumUploadResponse,
    GceCatalogResponse,
    GceImportRequest,
    GceImportResponse,
    GceUploadResponse,
)
from app.modules.curriculum.service import (
    apply_gce_upload,
    apply_university_upload,
    get_curriculum_mode,
    get_curriculum_overview,
    get_gce_catalog,
    get_gce_template_data,
    import_gce_curriculum,
)
from app.modules.subscriptions.guards import require_downloads_allowed

router = APIRouter()


async def _resolve_school_id(
    school_id: Optional[int],
    current_user: dict,
    tenant: dict,
    db: AsyncSession,
) -> int:
    role = current_user.get("role")
    resolved = school_id or tenant.get("school_id")
    if not resolved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="school_id is required",
        )
    if school_id and role not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    if school_id and role == "SCHOOL_ADMIN" and school_id != tenant.get("school_id"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    school = (await db.execute(select(School).where(School.id == resolved))).scalar_one_or_none()
    if not school:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="School not found")
    return resolved


@router.get("/gce/catalog", response_model=GceCatalogResponse, tags=["Curriculum"])
async def read_gce_catalog(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return await get_gce_catalog(db)


@router.get("/gce/overview", response_model=CurriculumOverviewResponse, tags=["Curriculum"])
async def read_curriculum_overview(
    school_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    resolved = await _resolve_school_id(school_id, current_user, tenant, db)
    return await get_curriculum_overview(db, resolved)


@router.post("/gce/import", response_model=GceImportResponse, tags=["Curriculum"])
async def import_gce_courses(
    payload: GceImportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    if current_user.get("role") not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    resolved = await _resolve_school_id(payload.school_id, current_user, tenant, db)
    try:
        return await import_gce_curriculum(db, resolved, payload.activate_series)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))


@router.get("/template", tags=["Curriculum"])
async def download_course_template(
    school_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _download_access: dict = Depends(require_downloads_allowed),
):
    resolved = await _resolve_school_id(school_id, current_user, tenant, db)
    mode = await get_curriculum_mode(db, resolved)
    if mode == "UNIVERSITY":
        content = build_university_template()
        filename = "university_course_template.xlsx"
    else:
        data = await get_gce_template_data(db)
        content = build_gce_template(data["courses"], data["series"], data["relationships"])
        filename = "gce_course_import_template.xlsx"
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/upload", response_model=CurriculumUploadResponse, tags=["Curriculum"])
async def upload_course_workbook(
    file: UploadFile = File(...),
    school_id: Optional[int] = Query(default=None),
    activate_series: bool = Query(default=True),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    if current_user.get("role") not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    resolved = await _resolve_school_id(school_id, current_user, tenant, db)
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Upload an .xlsx workbook")
    content = await file.read()
    mode = await get_curriculum_mode(db, resolved)
    try:
        if mode == "UNIVERSITY":
            parsed = parse_university_workbook(content)
            return await apply_university_upload(db, parsed, resolved)
        parsed = parse_gce_workbook(content)
        return await apply_gce_upload(db, parsed, resolved, activate_series)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/gce/template", tags=["Curriculum"])
async def download_gce_template(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    _download_access: dict = Depends(require_downloads_allowed),
):
    data = await get_gce_template_data(db)
    content = build_gce_template(data["courses"], data["series"], data["relationships"])
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="gce_course_import_template.xlsx"'},
    )


@router.post("/gce/upload", response_model=GceUploadResponse, tags=["Curriculum"])
async def upload_gce_workbook(
    file: UploadFile = File(...),
    import_to_school: bool = Query(default=True),
    activate_series: bool = Query(default=True),
    school_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    if current_user.get("role") not in ("SUPER_ADMIN", "SCHOOL_ADMIN"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Upload an .xlsx workbook")
    content = await file.read()
    try:
        parsed = parse_gce_workbook(content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    resolved_school_id = None
    if import_to_school:
        resolved_school_id = await _resolve_school_id(school_id, current_user, tenant, db)

    try:
        return await apply_gce_upload(db, parsed, resolved_school_id, activate_series)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
