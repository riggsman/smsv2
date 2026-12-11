"""Parent Portal schemas __init__."""

from app.schemas.parent_portal.request import AbsenceJustifyRequest, ParentMessageRequest
from app.schemas.parent_portal.response import (
    ChildDashboardResponse,
    ChildrenListResponse,
    ReceiptDownloadResponse,
)

__all__ = [
    "AbsenceJustifyRequest",
    "ParentMessageRequest",
    "ChildDashboardResponse",
    "ChildrenListResponse",
    "ReceiptDownloadResponse",
]
