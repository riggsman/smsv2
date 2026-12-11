"""Academics response schemas."""

from pydantic import BaseModel
from datetime import date, datetime
from typing import Optional


class AssessmentResponse(BaseModel):
    id: int
    school_id: int
    academic_year: str
    class_id: int
    stream_id: int
    subject_id: int
    term: int
    sequence: Optional[int]
    type: str
    date: datetime
    max_mark: float
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class GradeResponse(BaseModel):
    id: int
    school_id: int
    student_id: int
    assessment_id: int
    assessment_type: Optional[str] = None
    assessment_sequence: Optional[int] = None
    subject_id: int
    mark: float
    max_mark: float
    teacher_id: int
    approval_status: str = "APPROVED"
    submitted_at: Optional[datetime] = None
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    entered_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PendingGradeResponse(BaseModel):
    id: int
    student_id: int
    student_name: str
    assessment_id: int
    assessment_type: str
    assessment_sequence: Optional[int]
    subject_id: int
    subject_name: str
    academic_year: str
    term: int
    mark: float
    max_mark: float
    approval_status: str
    submitted_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None

    model_config = {"from_attributes": True}


class GradeHistoryResponse(BaseModel):
    id: int
    grade_id: int
    old_mark: Optional[float]
    new_mark: Optional[float]
    changed_by: int
    reason: Optional[str]
    at: datetime

    model_config = {"from_attributes": True}


class RemarkRuleResponse(BaseModel):
    id: int
    school_id: int
    level: str
    system: str
    min_mark: float
    max_mark: float
    grade: str
    grade_point: Optional[float] = None
    mention_fr: Optional[str]
    mention_en: Optional[str]
    remark_fr: Optional[str]
    remark_en: Optional[str]
    active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReportCardResponse(BaseModel):
    id: int
    school_id: int
    student_id: int
    academic_year: str
    term: int
    period_type: str
    period_start_date: Optional[date]
    period_end_date: Optional[date]
    average: Optional[float]
    rank: Optional[int]
    total_students: Optional[int]
    mention: Optional[str]
    overall_remark: Optional[str]
    pdf_url: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
