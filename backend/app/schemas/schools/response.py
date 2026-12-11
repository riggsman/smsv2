"""Schools response schemas."""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class SchoolResponse(BaseModel):
    id: int
    name: str
    section: str
    city: Optional[str]
    phone: Optional[str]
    logo: Optional[str]
    status: str
    institution_type_id: Optional[int] = None
    code: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    motto: Optional[str] = None
    language: str = "FR"
    timezone: str = "Africa/Douala"
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SchoolListResponse(BaseModel):
    id: int
    name: str
    section: str
    status: str
    institution_type_id: Optional[int] = None
    code: Optional[str] = None

    model_config = {"from_attributes": True}
