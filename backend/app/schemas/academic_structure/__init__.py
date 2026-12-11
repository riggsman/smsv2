"""Academic structure schemas __init__."""

from app.schemas.academic_structure.request import (
    ClassSectionCreateRequest,
    ClassSectionUpdateRequest,
    ClassCreateRequest,
    ClassUpdateRequest,
    StreamCreateRequest,
    StreamUpdateRequest,
    ClassroomCreateRequest,
    ClassroomUpdateRequest,
    SubjectCreateRequest,
    SubjectUpdateRequest,
    StreamAssignmentCreateRequest,
    StreamAssignmentUpdateRequest,
)
from app.schemas.academic_structure.response import (
    ClassSectionResponse,
    ClassSectionOption,
    ClassResponse,
    StreamResponse,
    ClassroomResponse,
    SubjectResponse,
    StreamAssignmentResponse,
)

__all__ = [
    "ClassSectionCreateRequest",
    "ClassSectionUpdateRequest",
    "ClassSectionResponse",
    "ClassSectionOption",
    "ClassCreateRequest",
    "ClassUpdateRequest",
    "StreamCreateRequest",
    "StreamUpdateRequest",
    "ClassroomCreateRequest",
    "ClassroomUpdateRequest",
    "SubjectCreateRequest",
    "SubjectUpdateRequest",
    "StreamAssignmentCreateRequest",
    "StreamAssignmentUpdateRequest",
    "ClassResponse",
    "StreamResponse",
    "ClassroomResponse",
    "SubjectResponse",
    "StreamAssignmentResponse",
]
