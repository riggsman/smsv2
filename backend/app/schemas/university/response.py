"""University course enrollment response schemas (SRS v1.2)."""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class UniversityCourseEnrollmentResponse(BaseModel):
    id: int
    school_id: int
    student_id: int
    course_id: str
    academic_year: str
    term: int
    enrolled_at: datetime
    status: str

    model_config = {"from_attributes": True}
