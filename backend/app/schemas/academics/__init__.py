"""Academics schemas __init__."""

from app.schemas.academics.request import (
    AssessmentCreateRequest,
    AssessmentUpdateRequest,
    GradeCreateRequest,
    GradeUpdateRequest,
    GradeSubmissionRequest,
    GradeDecisionRequest,
    RemarkRuleCreateRequest,
    RemarkRuleUpdateRequest,
    TermLockRequest,
    ReportCardGenerateRequest,
    ReportCardPublishRequest,
)
from app.schemas.academics.response import (
    AssessmentResponse,
    GradeResponse,
    GradeHistoryResponse,
    PendingGradeResponse,
    RemarkRuleResponse,
    ReportCardResponse,
)

__all__ = [
    "AssessmentCreateRequest",
    "AssessmentUpdateRequest",
    "GradeCreateRequest",
    "GradeUpdateRequest",
    "GradeSubmissionRequest",
    "GradeDecisionRequest",
    "RemarkRuleCreateRequest",
    "RemarkRuleUpdateRequest",
    "TermLockRequest",
    "ReportCardGenerateRequest",
    "ReportCardPublishRequest",
    "AssessmentResponse",
    "GradeResponse",
    "GradeHistoryResponse",
    "PendingGradeResponse",
    "RemarkRuleResponse",
    "ReportCardResponse",
]
