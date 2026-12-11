"""Teachers response schemas."""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class TeacherResponse(BaseModel):
    id: int
    school_id: int
    user_id: int
    specialty: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    contract_number: Optional[str] = None
    address: Optional[str] = None
    role: Optional[str] = None
    temporary_password: Optional[str] = None

    model_config = {"from_attributes": True}


class TeacherAssignmentResponse(BaseModel):
    id: int
    school_id: int
    academic_year: str
    teacher_id: int
    subject_id: int
    class_id: int
    stream_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FormMasterResponse(BaseModel):
    id: int
    school_id: int
    academic_year: str
    class_id: int
    stream_id: int
    teacher_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
