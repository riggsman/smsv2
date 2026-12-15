"""Published report card PDF for a student or parent."""

from io import BytesIO
from typing import Any, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from app.modules.branding.watermark import watermark_page


def _esc(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _mark(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def render_report_card_pdf(card: dict, logo: Optional[bytes] = None) -> bytes:
    buffer = BytesIO()
    period = "Semester" if card.get("period_type") == "SEMESTER" else "Term"
    title = f"Report card {card.get('academic_year')} {period} {card.get('term')}"
    doc = SimpleDocTemplate(buffer, pagesize=A4, title=title)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(_esc(card.get("school_name") or "School"), styles["Title"]),
        Paragraph("Report card", styles["Heading2"]),
        Paragraph(f"<b>{_esc(card.get('student_name'))}</b>", styles["Normal"]),
        Paragraph(
            f"{_esc(card.get('class_name') or '—')}"
            f"{(' ' + _esc(card['stream_name'])) if card.get('stream_name') else ''}"
            f" · {_esc(card.get('academic_year'))} · {period} {card.get('term')}",
            styles["Normal"],
        ),
        Spacer(1, 0.4 * cm),
    ]
    rows = [["Subject", "Marks", "Average /20", "Grade"]]
    for subject in card.get("subjects") or []:
        marks = " · ".join(
            f"{item['label']} {_mark(item['mark'])}/{_mark(item['max_mark'])}"
            for item in subject.get("components") or []
        ) or "—"
        rows.append([
            subject.get("name") or "—",
            marks,
            _mark(subject.get("average_20")),
            subject.get("grade") or "—",
        ])
    if len(rows) == 1:
        rows.append(["—", "—", "—", "—"])
    table = Table(rows, colWidths=[6 * cm, 6.5 * cm, 3 * cm, 2.5 * cm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#9ca3af")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(table)
    story.append(Spacer(1, 0.4 * cm))
    rank = card.get("rank")
    rank_text = "—" if rank is None else str(rank)
    if card.get("total_students"):
        rank_text = f"{rank_text} / {card['total_students']}"
    story.append(Paragraph(f"<b>Average:</b> {_mark(card.get('average'))} / 20", styles["Normal"]))
    story.append(Paragraph(f"<b>Rank:</b> {_esc(rank_text)}", styles["Normal"]))
    story.append(Paragraph(f"<b>Grade:</b> {_esc(card.get('mention') or '—')}", styles["Normal"]))
    if card.get("overall_remark"):
        story.append(Paragraph(f"<b>Remark:</b> {_esc(card['overall_remark'])}", styles["Normal"]))
    doc.build(story, onFirstPage=watermark_page(logo), onLaterPages=watermark_page(logo))
    return buffer.getvalue()
