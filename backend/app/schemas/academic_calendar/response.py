"""Academic calendar response schemas."""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel


class AcademicCalendarResponse(BaseModel):
    id: Optional[int] = None
    school_id: Optional[int] = None
    academic_year: str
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
    created_by: Optional[int] = None
    updated_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class EffectiveAcademicCalendarResponse(BaseModel):
    academic_year: str
    source: Literal["INSTITUTION", "PLATFORM", "NONE"]
    has_override: bool
    period_type: Literal["TERM", "SEMESTER"]
    effective: Optional[AcademicCalendarResponse] = None
    platform: Optional[AcademicCalendarResponse] = None
    override: Optional[AcademicCalendarResponse] = None


class InstitutionAcademicCalendarListResponse(BaseModel):
    institution_type_code: Optional[str] = None
    period_type: Literal["TERM", "SEMESTER"]
    items: list[EffectiveAcademicCalendarResponse]
