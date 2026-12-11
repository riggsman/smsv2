"""Parent Portal request schemas."""

from pydantic import BaseModel, Field
from typing import Optional


class AbsenceJustifyRequest(BaseModel):
    student_attendance_id: int
    reason: str
    note_url: Optional[str] = None


class ParentMessageRequest(BaseModel):
    teacher_id: int
    subject: str
    message: str
