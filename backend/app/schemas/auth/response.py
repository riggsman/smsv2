"""Auth response schemas."""

from pydantic import BaseModel, Field
from typing import Literal, Optional

from app.schemas.institutions.response import MembershipSummary


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    user: "UserResponse"


class UserResponse(BaseModel):
    id: int
    role: str
    school_id: Optional[int] = None
    user_type: Literal["PLATFORM", "TENANT"] = "TENANT"
    name: str
    language: str
    active_institution_id: Optional[int] = None
    institution_name: Optional[str] = None
    institution_type_code: Optional[str] = None
    memberships: list[MembershipSummary] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class MeResponse(BaseModel):
    user: UserResponse


class MessageResponse(BaseModel):
    message: str
