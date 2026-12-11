"""Parent Portal response schemas."""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class ChildDashboardResponse(BaseModel):
    student_id: int
    name: str
    class_display: str
    grades: list[dict]
    attendance_percent: float
    fees_balance: int
    promotion_decision: Optional[str]


class ChildrenListResponse(BaseModel):
    children: list[ChildDashboardResponse]


class ReceiptDownloadResponse(BaseModel):
    receipt_number: str
    pdf_url: str
