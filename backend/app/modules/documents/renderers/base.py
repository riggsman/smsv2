"""Page builder and the school header shared by the tabular documents."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from typing import Callable, Optional, Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.modules.branding.watermark import draw_watermark
from app.modules.documents.common import (
    INK,
    MUTED,
    Branding,
    QrFlowable,
    esc,
    fmt_date,
    image_reader,
    label,
)


def logo_flowable(branding: Branding, size: float):
    reader = image_reader(branding.logo)
    if reader is None:
        return Spacer(size, size)
    width, height = reader.getSize()
    scale = min(size / width, size / height)
    image = Image(BytesIO(branding.logo), width=width * scale, height=height * scale)
    image.hAlign = "CENTER"
    return image


def school_header(
    branding: Branding,
    st: dict,
    width: float,
    accent=INK,
    qr_value: Optional[str] = None,
    logo_size: float = 22 * mm,
) -> Table:
    """Logo | name, motto, address, contacts | verification QR."""
    name_style = ParagraphStyle(
        "school_name", parent=st["center"], fontName="Helvetica-Bold", fontSize=14, leading=17, textColor=accent
    )
    lines = [Paragraph(esc(branding.name.upper()), name_style)]
    if branding.motto:
        lines.append(Paragraph(f"<i>{esc(branding.motto)}</i>", st["center"]))
    english = branding.language == "EN"
    details = (
        ("Address" if english else "Adresse", branding.location),
        ("Telephone" if english else "Téléphone", branding.phone),
        ("Email" if english else "E-mail", branding.email),
        ("Code", branding.code),
    )
    for caption, value in details:
        if value:
            lines.append(Paragraph(f"{caption}: {esc(value)}", st["small_center"]))

    right = QrFlowable(qr_value, logo_size, label("verify", branding.language)) if qr_value else Spacer(logo_size, logo_size)
    table = Table(
        [[logo_flowable(branding, logo_size), lines, right]],
        colWidths=[logo_size + 4 * mm, width - 2 * (logo_size + 4 * mm), logo_size + 4 * mm],
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "LEFT"),
                ("ALIGN", (2, 0), (2, 0), "RIGHT"),
                ("LINEBELOW", (0, 0), (-1, 0), 1.2, accent),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def grid_table(
    rows: Sequence[Sequence],
    col_widths: Sequence[float],
    accent=INK,
    header_fill=None,
    header_rows: int = 1,
    extra: Optional[list] = None,
) -> Table:
    table = Table(list(rows), colWidths=list(col_widths), repeatRows=header_rows)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, accent),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    if header_rows and header_fill is not None:
        style.append(("BACKGROUND", (0, 0), (-1, header_rows - 1), header_fill))
    table.setStyle(TableStyle(style + (extra or [])))
    return table


def footer_painter(branding: Branding, reference: Optional[str]) -> Callable:
    lang = branding.language

    def paint(canvas, doc):
        # The school logo, washed out (see branding.watermark.WASH), behind every page.
        draw_watermark(canvas, branding.logo, *doc.pagesize)
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(MUTED)
        left = f"{label('printed', lang)} {fmt_date(date.today(), lang)}"
        if reference:
            left += f"  ·  {reference}"
        canvas.drawString(doc.leftMargin, 8 * mm, left)
        canvas.drawRightString(
            doc.pagesize[0] - doc.rightMargin, 8 * mm, f"{label('page', lang)} {canvas.getPageNumber()}"
        )
        canvas.restoreState()

    return paint


def build_pdf(
    story: list,
    *,
    title: str,
    author: str,
    pagesize=A4,
    margins: float = 12 * mm,
    on_page: Optional[Callable] = None,
) -> bytes:
    """Lay out the story into an in-memory PDF and return its bytes."""
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=pagesize,
        title=title,
        author=author,
        leftMargin=margins,
        rightMargin=margins,
        topMargin=margins,
        bottomMargin=margins + 4 * mm,
    )
    if on_page:
        document.build(story, onFirstPage=on_page, onLaterPages=on_page)
    else:
        document.build(story)
    return buffer.getvalue()


def content_width(pagesize=A4, margins: float = 12 * mm) -> float:
    return pagesize[0] - 2 * margins


WHITE = colors.white
