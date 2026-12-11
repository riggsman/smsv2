"""Teachers request schemas."""

from pydantic import BaseModel, Field
from typing import Optional


class TeacherCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    phone: str = Field(..., min_length=8, max_length=50)
    email: Optional[str] = Field(default=None, max_length=255)
    address: Optional[str] = Field(default=None, max_length=500)
    role_id: int = Field(..., description="Institution role configured by the school")
    specialty: str = Field(..., min_length=1, max_length=100, description="Subject specialty configured for the school")
    contract_number: Optional[str] = Field(default=None, max_length=50)
    status: str = Field(default="ACTIVE", description="ACTIVE | INACTIVE")


class TeacherUpdateRequest(BaseModel):
    specialty: Optional[str] = None
    status: Optional[str] = None


class TeacherAssignmentCreateRequest(BaseModel):
    academic_year: str
    teacher_id: int
    subject_id: int
    class_id: int
    stream_id: int


class TeacherAssignmentUpdateRequest(BaseModel):
    subject_id: Optional[int] = None
    class_id: Optional[int] = None
    stream_id: Optional[int] = None


class FormMasterCreateRequest(BaseModel):
    academic_year: str
    class_id: int
    stream_id: int
    teacher_id: int


class FormMasterUpdateRequest(BaseModel):
    teacher_id: Optional[int] = None
