"""Reports request schemas."""

from pydantic import BaseModel, Field
from typing import Literal, Optional


class ReportCardGenerateRequest(BaseModel):
    academic_year: str
    term: int = Field(..., ge=1, le=3)
    class_id: Optional[int] = None
    stream_id: Optional[int] = None


class ReportCardPublishRequest(BaseModel):
    report_card_id: int


class FeeReportRequest(BaseModel):
    from_date: str
    to_date: str
    class_id: Optional[int] = None
    format: Literal["CSV", "PDF"] = Field(default="CSV", description="CSV | PDF")


class AttendanceReportRequest(BaseModel):
    class_id: Optional[int] = None
    stream_id: Optional[int] = None
    term: Optional[int] = None
    format: Literal["CSV", "PDF"] = Field(default="CSV", description="CSV | PDF")


class GradeReportRequest(BaseModel):
    class_id: Optional[int] = None
    stream_id: Optional[int] = None
    subject_id: Optional[int] = None
    term: Optional[int] = None
    format: Literal["CSV", "PDF"] = Field(default="CSV", description="CSV | PDF")


class PromotionReportRequest(BaseModel):
    year_from: str
    year_to: str
    format: Literal["CSV", "PDF"] = Field(default="CSV", description="CSV | PDF")
