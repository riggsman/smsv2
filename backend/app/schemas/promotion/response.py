"""Promotion response schemas."""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class PromotionRuleResponse(BaseModel):
    id: int
    school_id: int
    academic_year: str
    level: str
    class_from: str
    min_average: float
    max_failed_subjects: int
    min_attendance: float
    fees_must_be_paid: bool
    exam_required: Optional[str]
    repeat_limit: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PromotionResultResponse(BaseModel):
    id: int
    school_id: int
    student_id: int
    year_from: str
    year_to: str
    class_from: str
    class_to: Optional[str]
    average: Optional[float]
    decision: str
    reason: Optional[str]
    approved_by: Optional[int]
    approved_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
