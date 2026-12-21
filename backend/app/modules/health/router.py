"""School health thresholds, stored per institution (role_and_access.md: thresholds are
configurable per school). The owner workspace computes the five health dimensions and the
alerts from the school's records with these limits. Mounted under /api/v1/institution."""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.access import InstitutionSetting
from app.modules.access.service import record_authorization_audit

router = APIRouter()
KEY = "health_thresholds"
READERS = {"PROPRIETOR", "SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "INSTITUTION_ADMIN", "BURSAR"}
EDITORS = {"PROPRIETOR", "SCHOOL_ADMIN", "PRINCIPAL", "INSTITUTION_ADMIN"}


class Thresholds(BaseModel):
    passGood: float = Field(70, ge=0, le=100, description="Pass rate (%) at or above which results are good")
    passWatch: float = Field(50, ge=0, le=100, description="Pass rate (%) at or above which results are monitored")
    collectionGood: float = Field(80, ge=0, le=100, description="Fee collection (%) that is good")
    collectionWatch: float = Field(60, ge=0, le=100, description="Fee collection (%) to monitor")
    capacityAlert: float = Field(90, ge=1, le=200, description="Class fill (%) that raises an alert")
    subjectAlert: float = Field(60, ge=0, le=100, description="Subject pass rate (%) under which an alert is raised")
    subjectSample: int = Field(5, ge=1, le=1000, description="Minimum scores before a subject is judged")
    studentsPerTeacherGood: float = Field(40, ge=1, le=500, description="Students per teacher that is good")
    studentsPerTeacherWatch: float = Field(60, ge=1, le=500, description="Students per teacher to monitor")
    spendIncreaseAlert: float = Field(25, ge=1, le=1000, description="Monthly spend rise (%) that raises an alert")

    @model_validator(mode="after")
    def ordered(self):
        if self.passWatch > self.passGood:
            raise ValueError("The 'monitor' pass rate must not be above the 'good' pass rate")
        if self.collectionWatch > self.collectionGood:
            raise ValueError("The 'monitor' collection rate must not be above the 'good' rate")
        if self.studentsPerTeacherGood > self.studentsPerTeacherWatch:
            raise ValueError("The 'good' students-per-teacher limit must not be above the 'monitor' limit")
        return self


async def read_thresholds(db: AsyncSession, school_id: int) -> tuple[Thresholds, bool]:
    raw = await db.scalar(select(InstitutionSetting.value).where(
        InstitutionSetting.school_id == school_id, InstitutionSetting.key == KEY))
    if not raw:
        return Thresholds(), False
    try:
        return Thresholds(**{**Thresholds().model_dump(), **json.loads(raw)}), True
    except (ValueError, TypeError):
        return Thresholds(), False


@router.get("/health/thresholds", tags=["Institution Configuration"])
async def get_thresholds(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    if current_user.get("role") not in READERS:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    values, custom = await read_thresholds(db, tenant["school_id"])
    return {"thresholds": values.model_dump(), "defaults": Thresholds().model_dump(), "customised": custom,
            "can_edit": current_user.get("role") in EDITORS}


@router.put("/health/thresholds", tags=["Institution Configuration"])
async def put_thresholds(
    payload: Thresholds,
    reset: Optional[bool] = False,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Save this school's thresholds (reset=true goes back to the defaults)."""
    if current_user.get("role") not in EDITORS:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    school_id = tenant["school_id"]
    previous, _ = await read_thresholds(db, school_id)
    row = await db.scalar(select(InstitutionSetting).where(
        InstitutionSetting.school_id == school_id, InstitutionSetting.key == KEY))
    values = Thresholds() if reset else payload
    if reset:
        if row is not None:
            await db.delete(row)
    elif row is None:
        db.add(InstitutionSetting(school_id=school_id, key=KEY, value=json.dumps(values.model_dump()),
                                  updated_by=current_user.get("id") or current_user.get("user_id")))
    else:
        row.value = json.dumps(values.model_dump())
        row.updated_by = current_user.get("id") or current_user.get("user_id")
    await record_authorization_audit(
        db, actor_id=current_user.get("id") or current_user.get("user_id"), action="institution.health_thresholds.update",
        entity_type="institution_settings", entity_id=str(school_id), school_id=school_id,
        previous_value=previous.model_dump(), new_value=values.model_dump(),
    )
    await db.commit()
    return {"thresholds": values.model_dump(), "defaults": Thresholds().model_dump(), "customised": not reset, "can_edit": True}
