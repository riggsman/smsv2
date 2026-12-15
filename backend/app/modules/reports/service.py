import csv
import uuid
from datetime import datetime, timedelta, timezone
from io import BytesIO, StringIO
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

from fastapi import HTTPException
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from app.modules.branding.watermark import watermark_page
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.reports import ReportExport

REPORT_ROOT = Path(__file__).resolve().parents[3] / "uploads" / "reports"

REPORT_ROLE_MAP = {
    "fee": ("SCHOOL_ADMIN", "PRINCIPAL", "BURSAR"),
    "attendance": ("SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "TEACHER"),
    "grade": ("SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "TEACHER"),
    "promotion": ("SCHOOL_ADMIN", "PRINCIPAL"),
}

CONTENT_TYPES = {
    "CSV": "text/csv; charset=utf-8",
    "PDF": "application/pdf",
}


def _csv_bytes(columns: Sequence[str], rows: Iterable[Sequence[Any]]) -> bytes:
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(columns)
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])
    return buffer.getvalue().encode("utf-8-sig")


def _pdf_bytes(title: str, columns: Sequence[str], rows: Iterable[Sequence[Any]], logo: Optional[bytes] = None) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, title=title)
    styles = getSampleStyleSheet()
    data = [list(columns)]
    for row in rows:
        data.append(["" if value is None else str(value) for value in row])
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#9ca3af")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    document.build(
        [Paragraph(title.replace("_", " ").title(), styles["Title"]), Spacer(1, 12), table],
        onFirstPage=watermark_page(logo),
        onLaterPages=watermark_page(logo),
    )
    return buffer.getvalue()


async def create_report_export(
    db: AsyncSession,
    *,
    school_id: int,
    created_by: int,
    report_type: str,
    file_format: str,
    columns: Sequence[str],
    rows: Iterable[Sequence[Any]],
) -> ReportExport:
    export_format = "CSV"

    report_id = uuid.uuid4().hex
    extension = export_format.lower()
    file_name = f"{report_type}_{report_id[:12]}.{extension}"
    storage_path = f"{school_id}/{file_name}"
    destination = (REPORT_ROOT / storage_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)

    if export_format == "CSV":
        content = _csv_bytes(columns, rows)
    else:
        from app.modules.branding.watermark import school_logo

        content = _pdf_bytes(report_type, columns, rows, await school_logo(db, school_id))
    destination.write_bytes(content)

    export = ReportExport(
        report_id=report_id,
        school_id=school_id,
        created_by=created_by,
        report_type=report_type,
        format=export_format,
        file_name=file_name,
        storage_path=storage_path,
        content_type=CONTENT_TYPES[export_format],
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(export)
    await db.flush()
    return export
