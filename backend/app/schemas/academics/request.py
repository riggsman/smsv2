"""Academics request schemas."""

from pydantic import BaseModel, Field
from typing import Optional


class AssessmentCreateRequest(BaseModel):
    academic_year: str
    class_id: int
    stream_id: int
    subject_id: int
    term: int = Field(..., ge=1, le=3, description="Term 1, 2, or 3")
    sequence: Optional[int] = Field(default=None, ge=1, le=6, description="Sequence 1-6")
    type: str = Field(..., description="SEQUENCE | EXAM | CA")
    date: str
    max_mark: float = Field(..., gt=0)


class AssessmentUpdateRequest(BaseModel):
    term: Optional[int] = Field(default=None, ge=1, le=3)
    sequence: Optional[int] = Field(default=None, ge=1, le=6)
    type: Optional[str] = None
    date: Optional[str] = None
    max_mark: Optional[float] = Field(default=None, gt=0)


class GradeCreateRequest(BaseModel):
    assessment_id: int
    student_id: int
    mark: float = Field(..., ge=0)
    max_mark: float = Field(..., gt=0)


class GradeUpdateRequest(BaseModel):
    mark: Optional[float] = Field(default=None, ge=0)
    max_mark: Optional[float] = Field(default=None, gt=0)


class GradeSubmissionRequest(BaseModel):
    academic_year: str
    term: int = Field(..., ge=1, le=3)
    class_id: int
    stream_id: int
    subject_id: int
    student_id: Optional[int] = None


class GradeDecisionRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class RemarkRuleCreateRequest(BaseModel):
    level: str
    system: str = Field(..., description="/20 | /100 | GPA")
    min_mark: float
    max_mark: float
    grade: str
    grade_point: Optional[float] = Field(default=None, ge=0, le=4.5, description="GPA points (system GPA only)")
    mention_fr: Optional[str] = None
    mention_en: Optional[str] = None
    remark_fr: Optional[str] = None
    remark_en: Optional[str] = None


class RemarkRuleUpdateRequest(BaseModel):
    min_mark: Optional[float] = None
    max_mark: Optional[float] = None
    grade: Optional[str] = None
    grade_point: Optional[float] = Field(default=None, ge=0, le=4.5)
    mention_fr: Optional[str] = None
    mention_en: Optional[str] = None
    remark_fr: Optional[str] = None
    remark_en: Optional[str] = None
    active: Optional[bool] = None


class TermLockRequest(BaseModel):
    term: int = Field(..., ge=1, le=3)
    academic_year: str
    class_id: int
    stream_id: int
    subject_id: int


class ReportCardGenerateRequest(BaseModel):
    academic_year: str
    term: int = Field(..., ge=1, le=3)
    class_id: Optional[int] = None
    stream_id: Optional[int] = None
    # Recompute report cards that already exist (after marks were corrected); their
    # status (draft / published) and written remarks are kept.
    regenerate: bool = False


class ReportCardPublishRequest(BaseModel):
    report_card_id: int
