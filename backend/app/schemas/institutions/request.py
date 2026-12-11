"""Institution and membership request schemas."""

from typing import Optional

from pydantic import BaseModel, Field


class InstitutionTypeCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = None
    status: str = Field(default="ACTIVE", pattern="^(ACTIVE|INACTIVE)$")


class InstitutionTypeUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE)$")


class InstitutionUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    section: Optional[str] = Field(default=None, pattern="^(FR|EN|BILINGUAL)$")
    city: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=50)
    logo: Optional[str] = Field(default=None, max_length=500)
    institution_type_id: Optional[int] = None
    code: Optional[str] = Field(default=None, max_length=50)
    email: Optional[str] = Field(default=None, max_length=255)
    address: Optional[str] = None
    motto: Optional[str] = Field(default=None, max_length=255)
    language: Optional[str] = Field(default=None, pattern="^(FR|EN)$")
    timezone: Optional[str] = Field(default=None, max_length=64)
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE|SUSPENDED|CLOSED)$")


class MembershipCreateRequest(BaseModel):
    user_id: Optional[int] = None
    identifier: Optional[str] = Field(
        default=None,
        description="Existing user email or phone when user_id is not supplied",
    )
    is_primary: bool = False


class MembershipUpdateRequest(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE|SUSPENDED)$")
    is_primary: Optional[bool] = None
