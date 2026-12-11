"""Academic calendar schemas."""

from app.schemas.academic_calendar.request import (
    AcademicCalendarPayload,
    AcademicCalendarYearRequest,
)
from app.schemas.academic_calendar.response import (
    AcademicCalendarResponse,
    EffectiveAcademicCalendarResponse,
    InstitutionAcademicCalendarListResponse,
)

__all__ = [
    "AcademicCalendarPayload",
    "AcademicCalendarYearRequest",
    "AcademicCalendarResponse",
    "EffectiveAcademicCalendarResponse",
    "InstitutionAcademicCalendarListResponse",
]
