"""Timetable schemas __init__."""

from app.schemas.timetable.request import (
    TimetableSettingsCreateRequest,
    TimetableEntryCreateRequest,
    TimetableEntryUpdateRequest,
    TimetablePublishRequest,
)
from app.schemas.timetable.response import (
    TimetableSettingsResponse,
    TimetableEntryResponse,
)

__all__ = [
    "TimetableSettingsCreateRequest",
    "TimetableEntryCreateRequest",
    "TimetableEntryUpdateRequest",
    "TimetablePublishRequest",
    "TimetableSettingsResponse",
    "TimetableEntryResponse",
]
