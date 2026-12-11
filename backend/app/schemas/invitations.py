"""Invitation and platform notification schemas."""

from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class RegistrationRequestCreate(BaseModel):
    school_name: str = Field(..., min_length=2, max_length=255)
    institution_type_code: Optional[str] = Field(default="SECONDARY", max_length=50)
    section: str = Field(default="FR", pattern="^(FR|EN|BILINGUAL)$")
    city: Optional[str] = Field(default=None, max_length=100)
    admin_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    whatsapp: str = Field(..., min_length=8, max_length=50)
    message: Optional[str] = Field(default=None, max_length=2000)


class InvitationCreate(BaseModel):
    school_name: str = Field(..., min_length=2, max_length=255)
    institution_type_code: Optional[str] = Field(default="SECONDARY", max_length=50)
    section: str = Field(default="FR", pattern="^(FR|EN|BILINGUAL)$")
    city: Optional[str] = Field(default=None, max_length=100)
    admin_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    whatsapp: str = Field(..., min_length=8, max_length=50)


class InvitationFromRequest(BaseModel):
    section: Optional[str] = Field(default=None, pattern="^(FR|EN|BILINGUAL)$")
    institution_type_code: Optional[str] = Field(default=None, max_length=50)


class RegistrationRequestDecision(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=2000)
