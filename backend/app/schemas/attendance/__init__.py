"""Attendance & Timetable schemas __init__."""

from app.schemas.attendance.request import (
    StudentAttendanceCreateRequest,
    StudentAttendanceUpdateRequest,
    TeacherAttendanceCreateRequest,
    TeacherAttendanceUpdateRequest,
    TimetableSettingsCreateRequest,
    TimetableSettingsUpdateRequest,
    TimetableEntryCreateRequest,
    TimetableEntryUpdateRequest,
    TimetablePublishRequest,
    TimetableGenerateRequest,
)
from app.schemas.attendance.response import (
    StudentAttendanceResponse,
    TeacherAttendanceResponse,
    TimetableSettingsResponse,
    TimetableEntryResponse,
)

__all__ = [
    "StudentAttendanceCreateRequest",
    "StudentAttendanceUpdateRequest",
    "TeacherAttendanceCreateRequest",
    "TeacherAttendanceUpdateRequest",
    "TimetableSettingsCreateRequest",
    "TimetableSettingsUpdateRequest",
    "TimetableEntryCreateRequest",
    "TimetableEntryUpdateRequest",
    "TimetablePublishRequest",
    "TimetableGenerateRequest",
    "StudentAttendanceResponse",
    "TeacherAttendanceResponse",
    "TimetableSettingsResponse",
    "TimetableEntryResponse",
]
