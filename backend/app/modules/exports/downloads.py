"""Stream a report and record the download. Nothing is written to disk."""

import csv
from io import BytesIO, StringIO
from typing import Optional, Sequence

from fastapi import HTTPException
from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from app.modules.branding.watermark import watermark_page
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.downloads import DownloadEvent
from app.modules.subscriptions.access import SubscriptionAccess, get_subscription_access, support_details

RESOURCE_PROPRIETOR_REPORT = "proprietor.report"


async def gate_download(db: AsyncSession, school_id: int) -> tuple[SubscriptionAccess, Optional[str]]:
    """Single place that allows or refuses a download.

    Paid quotas and plan entitlements belong here later. Callers only need the
    outcome: None when the file may be streamed, otherwise a block code.
    """
    access = await get_subscription_access(db, school_id)
    if access.allow_downloads:
        return access, None
    return access, "TENANT_DOWNLOADS_DISABLED"


async def record_download(
    db: AsyncSession,
    *,
    school_id: int,
    user_id: int,
    resource: str,
    resource_key: str,
    file_format: str,
    file_name: str,
    academic_year: Optional[str],
    term: Optional[int],
    outcome: str,
    access: SubscriptionAccess,
    block_code: Optional[str] = None,
) -> None:
    db.add(
        DownloadEvent(
            school_id=school_id,
            user_id=user_id,
            resource=resource,
            resource_key=resource_key,
            file_format=file_format,
            file_name=file_name,
            academic_year=academic_year,
            term=term,
            outcome=outcome,
            block_code=block_code,
            subscription_state=access.state,
            subscription_id=access.subscription_id,
        )
    )
    await db.commit()


def render_table(
    title: str, columns: Sequence[str], rows: Sequence[Sequence], file_format: str, logo: Optional[bytes] = None
) -> tuple[bytes, str]:
    """Build the file in memory. The bytes are the HTTP body and are not saved."""
    if file_format == "pdf":
        return _pdf(title, columns, rows, logo), "application/pdf"
    return _csv(columns, rows), "text/csv; charset=utf-8"


def attachment(filename: str, body: bytes, media_type: str) -> Response:
    return Response(
        content=body,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


async def refuse_download(db: AsyncSession, access: SubscriptionAccess) -> None:
    contacts = await support_details(db)
    raise HTTPException(
        status_code=403,
        detail={
            "code": "TENANT_DOWNLOADS_DISABLED",
            "message": "Downloads and exports are disabled until the subscription is renewed.",
            "details": {
                "subscription_state": access.state,
                "expires_at": access.expires_at,
                "hard_block_at": access.hard_block_at,
                "plan": access.plan,
                **contacts,
            },
        },
    )


def _csv(columns: Sequence[str], rows: Sequence[Sequence]) -> bytes:
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(list(columns))
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def _pdf(title: str, columns: Sequence[str], rows: Sequence[Sequence], logo: Optional[bytes] = None) -> bytes:
    buffer = BytesIO()
    wide = len(columns) > 6
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4) if wide else A4,
        title=title,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    data = [list(columns)]
    for row in rows:
        data.append(["" if value is None else str(value)[:120] for value in row])
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7ece8")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c5cec8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    document.build(
        [Paragraph(title, styles["Title"]), Spacer(1, 8), table],
        onFirstPage=watermark_page(logo),
        onLaterPages=watermark_page(logo),
    )
    return buffer.getvalue()
