"""Audit log endpoints (M11)."""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.promotion import AuditLog
from app.schemas.audit.response import AuditLogResponse

router = APIRouter()

AUDIT_ROLES = ("SUPER_ADMIN", "SCHOOL_ADMIN", "PRINCIPAL", "PROPRIETOR")


@router.get("/logs", response_model=List[AuditLogResponse], tags=["Audit"])
async def list_audit_logs(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    entity: Optional[str] = Query(None),
    entity_id: Optional[str] = Query(None),
    user_id: Optional[int] = Query(None),
    action: Optional[str] = Query(None),
    academic_year: Optional[str] = Query(None, min_length=9, max_length=20),
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
):
    """List the audit trail for the current school (FR-8.16). Filter by academic_year for academic actions."""
    if current_user["role"] not in AUDIT_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    stmt = select(AuditLog).where(AuditLog.school_id == school_id)

    if academic_year:
        stmt = stmt.where(AuditLog.academic_year == academic_year)
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if user_id is not None:
        stmt = stmt.where(AuditLog.user_id == user_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if from_date:
        stmt = stmt.where(AuditLog.at >= from_date)
    if to_date:
        stmt = stmt.where(AuditLog.at <= to_date)

    stmt = stmt.order_by(AuditLog.at.desc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()
