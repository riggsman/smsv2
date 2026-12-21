"""Academic structure response schemas."""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class ClassSectionResponse(BaseModel):
    id: int
    code: str
    name: str
    description: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ClassFormResponse(BaseModel):
    id: int
    cycle: str
    name: str
    description: Optional[str]
    sort_order: int
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ClassFormOption(BaseModel):
    cycle: str
    name: str
    sort_order: int

    model_config = {"from_attributes": True}


class ClassSectionOption(BaseModel):
    code: str
    name: str

    model_config = {"from_attributes": True}


class ClassResponse(BaseModel):
    id: int
    school_id: int
    section: str
    level: str
    name: str
    cycle: Optional[str]
    branch_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class StreamResponse(BaseModel):
    id: int
    school_id: int
    name: str
    capacity: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ClassroomResponse(BaseModel):
    id: int
    school_id: int
    name: str
    capacity: int
    block: Optional[str]
    branch_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SubjectResponse(BaseModel):
    id: int
    school_id: int
    name: str
    code: Optional[str]
    cycle: Optional[str]
    credits: int
    coefficient: float = 1
    department: Optional[str] = None
    level: Optional[str] = None
    semester: Optional[str] = None
    course_type: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class StreamAssignmentResponse(BaseModel):
    id: int
    school_id: int
    academic_year: str
    class_id: int
    stream_id: int
    classroom_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
