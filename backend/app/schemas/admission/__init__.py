"""Admission schemas __init__."""

from app.schemas.admission.request import (
    StudentCreateRequest,
    StudentUpdateRequest,
    StudentProfileUpdateRequest,
    EnrollmentCreateRequest,
    EnrollmentUpdateRequest,
    ParentLinkCreateRequest,
    ParentLinkUpdateRequest,
    AdmissionWizardRequest,
)
from app.schemas.admission.response import (
    StudentResponse,
    EnrollmentResponse,
    ParentLinkResponse,
    AdmissionWizardResponse,
    AdmissionDocumentResponse,
)

__all__ = [
    "StudentCreateRequest",
    "StudentUpdateRequest",
    "StudentProfileUpdateRequest",
    "EnrollmentCreateRequest",
    "EnrollmentUpdateRequest",
    "ParentLinkCreateRequest",
    "ParentLinkUpdateRequest",
    "AdmissionWizardRequest",
    "StudentResponse",
    "EnrollmentResponse",
    "ParentLinkResponse",
    "AdmissionWizardResponse",
    "AdmissionDocumentResponse",
]
