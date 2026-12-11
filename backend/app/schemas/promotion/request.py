"""Promotion request schemas."""

from pydantic import BaseModel, Field
from typing import Optional


class PromotionRuleCreateRequest(BaseModel):
    academic_year: str
    level: str
    class_from: str
    min_average: float = Field(..., ge=0, le=20)
    max_failed_subjects: int = Field(..., ge=0)
    min_attendance: float = Field(..., ge=0, le=100)
    fees_must_be_paid: bool = Field(default=False)
    exam_required: Optional[str] = Field(default=None, description="CEP | BEPC | Probatoire | Bac | GCE O-Level | GCE A-Level | None")
    repeat_limit: int = Field(default=2, ge=0)


class PromotionRuleUpdateRequest(BaseModel):
    min_average: Optional[float] = Field(default=None, ge=0, le=20)
    max_failed_subjects: Optional[int] = Field(default=None, ge=0)
    min_attendance: Optional[float] = Field(default=None, ge=0, le=100)
    fees_must_be_paid: Optional[bool] = None
    exam_required: Optional[str] = None
    repeat_limit: Optional[int] = Field(default=None, ge=0)


class PromotionRunRequest(BaseModel):
    year_from: str
    year_to: str


class PromotionResultAdjustRequest(BaseModel):
    decision: str = Field(..., description="PROMOTED | REPEAT | COUNCIL | BLOCKED | GRADUATED")
    reason: Optional[str] = None


class TrackChoiceRequest(BaseModel):
    student_id: int
    year_from: str
    year_to: str
    track: str
    series: Optional[str] = None
