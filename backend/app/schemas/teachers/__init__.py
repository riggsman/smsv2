"""Teachers schemas __init__."""

from app.schemas.teachers.request import (
    TeacherCreateRequest,
    TeacherUpdateRequest,
    TeacherAssignmentCreateRequest,
    TeacherAssignmentUpdateRequest,
    FormMasterCreateRequest,
    FormMasterUpdateRequest,
)
from app.schemas.teachers.response import (
    TeacherResponse,
    TeacherAssignmentResponse,
    FormMasterResponse,
)

__all__ = [
    "TeacherCreateRequest",
    "TeacherUpdateRequest",
    "TeacherAssignmentCreateRequest",
    "TeacherAssignmentUpdateRequest",
    "FormMasterCreateRequest",
    "FormMasterUpdateRequest",
    "TeacherResponse",
    "TeacherAssignmentResponse",
    "FormMasterResponse",
]
