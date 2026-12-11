"""Reports schemas __init__."""

from app.schemas.reports.request import (
    ReportCardGenerateRequest,
    ReportCardPublishRequest,
    FeeReportRequest,
    AttendanceReportRequest,
    GradeReportRequest,
    PromotionReportRequest,
)
from app.schemas.reports.response import ReportExportResponse, KPIResponse

__all__ = [
    "ReportCardGenerateRequest",
    "ReportCardPublishRequest",
    "FeeReportRequest",
    "AttendanceReportRequest",
    "GradeReportRequest",
    "PromotionReportRequest",
    "ReportExportResponse",
    "KPIResponse",
]
