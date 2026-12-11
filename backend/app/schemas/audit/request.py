"""Audit request schemas."""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class AuditLogFilterRequest(BaseModel):
    entity: Optional[str] = None
    entity_id: Optional[str] = None
    user_id: Optional[int] = None
    action: Optional[str] = None
    from_date: Optional[datetime] = None
    to_date: Optional[datetime] = None
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)
