"""Academic structure request schemas."""

from pydantic import BaseModel, Field
from typing import Optional


class ClassSectionCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=20)
    name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = None
    status: str = Field(default="ACTIVE", pattern="^(ACTIVE|INACTIVE)$")


class ClassFormCreateRequest(BaseModel):
    cycle: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=1, max_length=50)
    description: Optional[str] = None
    sort_order: int = Field(default=0, ge=0, le=1000)
    status: str = Field(default="ACTIVE", pattern="^(ACTIVE|INACTIVE)$")


class ClassFormUpdateRequest(BaseModel):
    cycle: Optional[str] = Field(default=None, min_length=2, max_length=50)
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    description: Optional[str] = None
    sort_order: Optional[int] = Field(default=None, ge=0, le=1000)
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE)$")


class ClassSectionUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE)$")


class ClassCreateRequest(BaseModel):
    section: str = Field(..., min_length=1, max_length=20, description="Platform class section code")
    level: str = Field(..., description="PRIMARY | SECONDARY | UNIVERSITY")
    name: str = Field(..., min_length=1, description="Platform class form name")
    cycle: str = Field(..., min_length=1, max_length=50, description="Platform class form cycle")
    branch_id: Optional[int] = Field(default=None, description="Campus (school branch); empty = main campus")


class ClassUpdateRequest(BaseModel):
    section: Optional[str] = None
    level: Optional[str] = None
    name: Optional[str] = None
    cycle: Optional[str] = None


class StreamCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, description="Stream name (e.g., A, B, C)")
    capacity: int = Field(default=45, ge=1, description="Stream capacity")


class StreamUpdateRequest(BaseModel):
    name: Optional[str] = None
    capacity: Optional[int] = Field(default=None, ge=1)


class ClassroomCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, description="Classroom name (e.g., Room 4)")
    capacity: int = Field(..., ge=1, description="Classroom capacity")
    block: Optional[str] = None
    branch_id: Optional[int] = Field(default=None, description="Campus (school branch); empty = main campus")


class ClassroomUpdateRequest(BaseModel):
    name: Optional[str] = None
    capacity: Optional[int] = Field(default=None, ge=1)
    block: Optional[str] = None


class SubjectCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, description="Subject name")
    code: Optional[str] = None
    cycle: Optional[str] = None
    credits: int = Field(default=1, ge=0, le=12, description="Credit weight for university GPA")
    coefficient: float = Field(default=1, gt=0, le=20, description="Weight of the subject in a school average")
    department: Optional[str] = None
    level: Optional[str] = None
    semester: Optional[str] = None
    course_type: Optional[str] = None


class SubjectUpdateRequest(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    cycle: Optional[str] = None
    credits: Optional[int] = Field(default=None, ge=0, le=12)
    coefficient: Optional[float] = Field(default=None, gt=0, le=20)
    department: Optional[str] = None
    level: Optional[str] = None
    semester: Optional[str] = None
    course_type: Optional[str] = None


class StreamAssignmentCreateRequest(BaseModel):
    academic_year: str = Field(..., description="Academic year (e.g., 2026-2027)")
    class_id: int
    stream_id: int
    classroom_id: int


class StreamAssignmentUpdateRequest(BaseModel):
    classroom_id: Optional[int] = None
