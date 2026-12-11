"""Schools request schemas."""

from pydantic import BaseModel, Field
from typing import Optional


class SchoolCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, description="School name")
    section: str = Field(default="FR", description="FR | EN | BILINGUAL")
    city: Optional[str] = None
    phone: Optional[str] = None
    logo: Optional[str] = None
    institution_type_id: Optional[int] = None
    code: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    motto: Optional[str] = None
    language: str = "FR"
    timezone: str = "Africa/Douala"


class SchoolUpdateRequest(BaseModel):
    name: Optional[str] = None
    section: Optional[str] = None
    city: Optional[str] = None
    phone: Optional[str] = None
    logo: Optional[str] = None
    status: Optional[str] = None
    institution_type_id: Optional[int] = None
    code: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    motto: Optional[str] = None
    language: Optional[str] = None
    timezone: Optional[str] = None
