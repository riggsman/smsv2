"""Users request schemas."""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional


class UserCreateRequest(BaseModel):
    school_id: int = Field(..., description="School ID")
    role: str = Field(..., description="SUPER_ADMIN | SCHOOL_ADMIN | PRINCIPAL | BURSAR | TEACHER | STUDENT | PARENT")
    name: str = Field(..., min_length=2, description="Full name")
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    password: str = Field(..., min_length=8, description="Password")
    language: str = Field(default="FR", description="FR | EN")


class UserUpdateRequest(BaseModel):
    role: Optional[str] = None
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    password: Optional[str] = None
    language: Optional[str] = None
    status: Optional[str] = None
