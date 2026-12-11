"""University course enrollment request schemas (SRS v1.2)."""

from pydantic import BaseModel, Field
from typing import Optional


class UniversityCourseEnrollmentCreateRequest(BaseModel):
    student_id: Optional[int] = None
    course_id: str = Field(..., min_length=1, description="Course code/name")
    academic_year: str
    term: int = Field(..., ge=1, le=3, description="Term 1, 2, or 3")
    status: str = Field(default="ACTIVE", description="ACTIVE | DROPPED | COMPLETED")


class UniversityCourseEnrollmentUpdateRequest(BaseModel):
    course_id: Optional[str] = None
    term: Optional[int] = Field(default=None, ge=1, le=3)
    status: Optional[str] = Field(default=None, description="ACTIVE | DROPPED | COMPLETED")


class UniversityCourseEnrollmentDropRequest(BaseModel):
    reason: Optional[str] = None
