"""Timetable request schemas."""

from pydantic import BaseModel, Field
from typing import Optional, List


class TimetableSettingsCreateRequest(BaseModel):
    academic_year: str
    school_days: List[int] = Field(default=[1, 2, 3, 4, 5], description="1=Mon .. 5=Fri")
    periods_per_day: int = Field(default=7, ge=1)
    start_time: str = Field(default="08:00")
    end_time: str = Field(default="15:30")
    break_time: Optional[str] = None
    lunch_time: Optional[str] = None


class TimetableEntryCreateRequest(BaseModel):
    academic_year: str
    day: int = Field(..., ge=1, le=5)
    period: int = Field(..., ge=1)
    start: str
    end: str
    class_id: int
    stream_id: int
    subject_id: int
    teacher_id: int
    classroom_id: int


class TimetableEntryUpdateRequest(BaseModel):
    day: Optional[int] = Field(default=None, ge=1, le=5)
    period: Optional[int] = Field(default=None, ge=1)
    start: Optional[str] = None
    end: Optional[str] = None
    subject_id: Optional[int] = None
    teacher_id: Optional[int] = None
    classroom_id: Optional[int] = None


class TimetablePublishRequest(BaseModel):
    academic_year: str
