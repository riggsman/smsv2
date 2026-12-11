"""Academic calendar request schemas."""

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class AcademicCalendarPayload(BaseModel):
    academic_year_start_date: date
    academic_year_end_date: date
    term_1_start_date: Optional[date] = None
    term_1_end_date: Optional[date] = None
    term_2_start_date: Optional[date] = None
    term_2_end_date: Optional[date] = None
    term_3_start_date: Optional[date] = None
    term_3_end_date: Optional[date] = None
    semester_1_start_date: Optional[date] = None
    semester_1_end_date: Optional[date] = None
    semester_2_start_date: Optional[date] = None
    semester_2_end_date: Optional[date] = None


class AcademicCalendarYearRequest(BaseModel):
    academic_year: str = Field(..., min_length=9, max_length=20)
