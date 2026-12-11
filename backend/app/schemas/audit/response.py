"""Audit response schemas."""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Any


class AuditLogResponse(BaseModel):
    id: int
    school_id: int
    user_id: Optional[int]
    action: str
    entity: str
    entity_id: Optional[str]
    academic_year: Optional[str] = None
    old_value: Optional[Any]
    new_value: Optional[Any]
    ip: Optional[str]
    at: datetime

    model_config = {"from_attributes": True}


class AuditLogListResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
    page: int
    limit: int
