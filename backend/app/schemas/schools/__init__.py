"""Schools schemas __init__."""

from app.schemas.schools.request import SchoolCreateRequest, SchoolUpdateRequest
from app.schemas.schools.response import SchoolResponse, SchoolListResponse

__all__ = [
    "SchoolCreateRequest",
    "SchoolUpdateRequest",
    "SchoolResponse",
    "SchoolListResponse",
]
