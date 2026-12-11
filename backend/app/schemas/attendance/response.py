"""Attendance & Timetable response schemas."""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class StudentAttendanceResponse(BaseModel):
    id: int
    school_id: int
    academic_year: str
    student_id: int
    class_id: int
    stream_id: int
    subject_id: int
    teacher_id: int
    date: datetime
    status: str
    reason: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TeacherAttendanceResponse(BaseModel):
    id: int
    school_id: int
    date: datetime
    teacher_id: int
    status: str
    check_in: Optional[datetime]
    check_out: Optional[datetime]
    taught_periods: int
    missed_periods: int
    reason: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TimetableSettingsResponse(BaseModel):
    id: int
    school_id: int
    academic_year: str
    school_days: List[int]
    periods_per_day: int
    start_time: str
    end_time: str
    break_time: Optional[str]
    lunch_time: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TimetableEntryResponse(BaseModel):
    id: int
    school_id: int
    academic_year: str
    day: int
    period: int
    start: datetime
    end: datetime
    class_id: int
    stream_id: int
    subject_id: int
    teacher_id: int
    classroom_id: Optional[int] = None
    swapped: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
