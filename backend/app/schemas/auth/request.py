"""Auth request schemas."""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Any


class RegisterRequest(BaseModel):
    school_name: str = Field(..., min_length=2, description="School name")
    section: str = Field(default="FR", description="FR | EN | BILINGUAL")
    city: Optional[str] = None
    institution_type_code: str = Field(
        default="SECONDARY",
        description="Institution type code such as PRIMARY, SECONDARY or HIGHER_EDUCATION",
    )
    admin_name: str = Field(..., min_length=2, description="Admin full name")
    admin_phone: str = Field(..., description="Admin phone number")
    admin_email: Optional[EmailStr] = None
    password: str = Field(..., min_length=8, description="Password (min 8 chars)")
    language: str = Field(default="FR", description="FR | EN")
    invitation_token: Optional[str] = Field(
        default=None, description="Token from a platform-issued school invitation"
    )
    logo: Optional[str] = Field(
        default=None,
        max_length=1_400_000,
        description="Optional school logo as a data URI (PNG, JPEG or WebP, 1 MB max)",
    )

class LoginRequest(BaseModel):
    identifier: str = Field(..., description="Phone number or email address")
    password: str = Field(..., description="User password")
    language: str = Field(default="FR", description="FR | EN")


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., description="Valid refresh token")


class UpdateLanguageRequest(BaseModel):
    language: str = Field(..., pattern="^(FR|EN)$", description="Preferred language (FR | EN)")


class PasswordResetRequest(BaseModel):
    identifier: str = Field(..., description="Phone number or email address")


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(..., description="Password reset token")
    new_password: str = Field(..., min_length=8, description="New password")
