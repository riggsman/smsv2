"""Class list downloads. Each request builds the workbook and streams it."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.modules.class_list.service import generate_class_list
from app.modules.exports.downloads import attachment, gate_download, record_download, refuse_download

router = APIRouter()

READ_ROLES = {
    "SCHOOL_ADMIN",
    "INSTITUTION_ADMIN",
    "PRINCIPAL",
    "VICE_PRINCIPAL",
    "TEACHER",
    "PROPRIETOR",
    "SUPER_ADMIN",
}
RESOURCE = "class-list"


@router.get("")
async def download_class_list(
    class_id: int = Query(...),
    stream_id: int = Query(...),
    academic_year: Optional[str] = Query(None),
    user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Generate the selected class list from the current tenant records."""
    if user.get("role") not in READ_ROLES:
        raise HTTPException(status_code=403, detail="You cannot download a class list")
    school_id = tenant["school_id"]
    access, block = await gate_download(db, school_id)
    resource_key = f"{class_id}:{stream_id}:{academic_year or ''}"
    if block:
        await record_download(
            db,
            school_id=school_id,
            user_id=int(user["user_id"]),
            resource=RESOURCE,
            resource_key=resource_key,
            file_format="xlsx",
            file_name="class-list.xlsx",
            academic_year=academic_year,
            term=None,
            outcome="BLOCKED",
            access=access,
            block_code=block,
        )
        await refuse_download(db, access)

    content, filename, year = await generate_class_list(
        db,
        school_id,
        class_id,
        stream_id,
        academic_year,
    )
    await record_download(
        db,
        school_id=school_id,
        user_id=int(user["user_id"]),
        resource=RESOURCE,
        resource_key=f"{class_id}:{stream_id}:{year}",
        file_format="xlsx",
        file_name=filename,
        academic_year=year,
        term=None,
        outcome="DELIVERED",
        access=access,
    )
    return attachment(
        filename,
        content,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
