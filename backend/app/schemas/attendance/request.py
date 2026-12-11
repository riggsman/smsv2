"""Attendance & Timetable request schemas."""

from pydantic import BaseModel, Field
from typing import Optional, List


class StudentAttendanceCreateRequest(BaseModel):
    academic_year: str
    student_id: int
    class_id: int
    stream_id: int
    subject_id: int
    teacher_id: int
    date: str
    status: str = Field(..., description="PRESENT | ABSENT | LATE | EXCUSED")
    reason: Optional[str] = None


class StudentAttendanceUpdateRequest(BaseModel):
    status: Optional[str] = None
    reason: Optional[str] = None


class TeacherAttendanceCreateRequest(BaseModel):
    date: str
    teacher_id: int
    status: str = Field(..., description="PRESENT | ABSENT | LATE | ON_LEAVE")
    check_in: Optional[str] = None
    check_out: Optional[str] = None
    taught_periods: int = Field(default=0, ge=0)
    missed_periods: int = Field(default=0, ge=0)
    reason: Optional[str] = None


class TeacherAttendanceUpdateRequest(BaseModel):
    status: Optional[str] = None
    check_in: Optional[str] = None
    check_out: Optional[str] = None
    taught_periods: Optional[int] = None
    missed_periods: Optional[int] = None
    reason: Optional[str] = None


class TimetableSettingsCreateRequest(BaseModel):
    academic_year: str
    school_days: List[int] = Field(default=[1, 2, 3, 4, 5], description="1=Mon .. 5=Fri")
    periods_per_day: int = Field(default=7, ge=1)
    start_time: str = Field(default="08:00")
    end_time: str = Field(default="15:30")
    break_time: Optional[str] = None
    lunch_time: Optional[str] = None


class TimetableSettingsUpdateRequest(BaseModel):
    school_days: Optional[List[int]] = None
    periods_per_day: Optional[int] = Field(default=None, ge=1)
    start_time: Optional[str] = None
    end_time: Optional[str] = None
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


class TimetableGenerateRequest(BaseModel):
    academic_year: str
