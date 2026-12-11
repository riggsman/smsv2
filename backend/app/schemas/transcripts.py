"""Transcript and result slip response schemas."""

from datetime import date
from typing import List, Optional

from pydantic import BaseModel


class SubjectAverage(BaseModel):
    subject_id: int
    subject_name: str
    average: Optional[float]
    assessments_count: int


class PeriodSummary(BaseModel):
    term: int
    period_type: str
    period_start_date: Optional[date]
    period_end_date: Optional[date]
    average: Optional[float]
    subjects: List[SubjectAverage]


class TranscriptYear(BaseModel):
    academic_year: str
    average: Optional[float]
    calendar_source: str
    periods: List[PeriodSummary]


class TranscriptResponse(BaseModel):
    student_id: int
    student_name: str
    years: List[TranscriptYear]


class RemarkSummary(BaseModel):
    grade: str
    mention_fr: Optional[str]
    mention_en: Optional[str]
    remark_fr: Optional[str]
    remark_en: Optional[str]


class ResultSlipResponse(BaseModel):
    student_id: int
    student_name: str
    academic_year: str
    period_type: str
    term: int
    period_start_date: Optional[date]
    period_end_date: Optional[date]
    average: Optional[float]
    class_rank: Optional[int]
    total_students: Optional[int]
    remark: Optional[RemarkSummary]
    subjects: List[SubjectAverage]
