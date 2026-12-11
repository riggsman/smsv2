"""Reports response schemas."""

from pydantic import BaseModel
from typing import Optional


class ReportExportResponse(BaseModel):
    report_id: str
    download_url: str
    format: str
    expires_at: str


class KPIResponse(BaseModel):
    label: str
    value: int | float | str
