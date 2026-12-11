"""University course enrollment schemas __init__ (SRS v1.2)."""

from app.schemas.university.request import (
    UniversityCourseEnrollmentCreateRequest,
    UniversityCourseEnrollmentUpdateRequest,
    UniversityCourseEnrollmentDropRequest,
)
from app.schemas.university.response import UniversityCourseEnrollmentResponse

__all__ = [
    "UniversityCourseEnrollmentCreateRequest",
    "UniversityCourseEnrollmentUpdateRequest",
    "UniversityCourseEnrollmentDropRequest",
    "UniversityCourseEnrollmentResponse",
]
