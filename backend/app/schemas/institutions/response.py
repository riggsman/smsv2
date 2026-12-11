"""Institution and membership response schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class InstitutionTypeResponse(BaseModel):
    id: int
    code: str
    name: str
    description: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InstitutionResponse(BaseModel):
    id: int
    name: str
    section: str
    city: Optional[str]
    phone: Optional[str]
    logo: Optional[str]
    status: str
    institution_type_id: Optional[int]
    institution_type_code: Optional[str] = None
    institution_type_name: Optional[str] = None
    code: Optional[str]
    email: Optional[str]
    address: Optional[str]
    motto: Optional[str]
    language: str
    timezone: str
    membership_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InstitutionListResponse(BaseModel):
    id: int
    name: str
    section: str
    city: Optional[str]
    status: str
    institution_type_id: Optional[int]
    institution_type_code: Optional[str] = None
    institution_type_name: Optional[str] = None
    code: Optional[str]
    membership_count: int = 0


class MembershipResponse(BaseModel):
    id: int
    school_id: int
    user_id: int
    user_name: str
    user_email: Optional[str]
    user_phone: Optional[str]
    user_role: str
    status: str
    is_primary: bool
    created_at: datetime
    updated_at: datetime


class MembershipSummary(BaseModel):
    id: int
    school_id: int
    school_name: str
    institution_type_code: Optional[str] = None
    status: str
    is_primary: bool
