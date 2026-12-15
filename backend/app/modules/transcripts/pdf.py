"""PDF rendering for result slips and transcripts (reportlab)."""

from io import BytesIO
from typing import Any, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from app.modules.branding.watermark import watermark_page

HEADER_STYLE = [
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#9ca3af")),
    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
]


def _fmt(value: Any) -> str:
    return "-" if value is None else (f"{value:.2f}" if isinstance(value, float) else str(value))


def _fmt_date(value: Any) -> str:
    return value.strftime("%d/%m/%Y") if hasattr(value, "strftime") else "-"


def _subject_table(subjects: list[dict]) -> Table:
    data = [["Subject / Matière", "Average /20", "Assessments"]]
    for subject in subjects:
        data.append([subject["subject_name"], _fmt(subject["average"]), str(subject["assessments_count"])])
    table = Table(data, colWidths=[9 * cm, 3.5 * cm, 3.5 * cm])
    table.setStyle(TableStyle(HEADER_STYLE))
    return table


def render_result_slip_pdf(slip: dict, logo: Optional[bytes] = None) -> bytes:
    """``logo``: the school logo, drawn washed out behind every page."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title=f"Result slip {slip['student_name']}")
    styles = getSampleStyleSheet()
    period_label = "Semester" if slip["period_type"] == "SEMESTER" else "Term"
    story = [
        Paragraph("Result slip / Fiche de résultats", styles["Title"]),
        Paragraph(f"<b>{slip['student_name']}</b> (ID {slip['student_id']})", styles["Normal"]),
        Paragraph(
            f"{slip['academic_year']} - {period_label} {slip['term']} "
            f"({_fmt_date(slip['period_start_date'])} to {_fmt_date(slip['period_end_date'])})",
            styles["Normal"],
        ),
        Spacer(1, 0.4 * cm),
        _subject_table(slip["subjects"]),
        Spacer(1, 0.4 * cm),
        Paragraph(f"<b>Average / Moyenne:</b> {_fmt(slip['average'])} / 20", styles["Normal"]),
    ]
    if slip.get("class_rank") is not None:
        story.append(Paragraph(
            f"<b>Rank / Rang:</b> {slip['class_rank']} / {slip['total_students']}", styles["Normal"]
        ))
    remark = slip.get("remark")
    if remark:
        story.append(Paragraph(
            f"<b>Mention:</b> {remark.get('mention_en') or ''} / {remark.get('mention_fr') or ''}",
            styles["Normal"],
        ))
        story.append(Paragraph(
            f"<b>Remark / Appréciation:</b> {remark.get('remark_en') or ''} / {remark.get('remark_fr') or ''}",
            styles["Normal"],
        ))
    doc.build(story, onFirstPage=watermark_page(logo), onLaterPages=watermark_page(logo))
    return buffer.getvalue()


def render_transcript_pdf(transcript: dict, logo: Optional[bytes] = None) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title=f"Transcript {transcript['student_name']}")
    styles = getSampleStyleSheet()
    story = [
        Paragraph("Transcript / Relevé de notes", styles["Title"]),
        Paragraph(f"<b>{transcript['student_name']}</b> (ID {transcript['student_id']})", styles["Normal"]),
        Spacer(1, 0.4 * cm),
    ]
    if not transcript["years"]:
        story.append(Paragraph("No marks recorded / Aucune note enregistrée.", styles["Normal"]))
    for year in transcript["years"]:
        story.append(Paragraph(
            f"<b>{year['academic_year']}</b> - Annual average / Moyenne annuelle: {_fmt(year['average'])} / 20",
            styles["Heading3"],
        ))
        for period in year["periods"]:
            label = "Semester" if period["period_type"] == "SEMESTER" else "Term"
            story.append(Paragraph(
                f"{label} {period['term']} - average {_fmt(period['average'])} / 20 "
                f"({_fmt_date(period['period_start_date'])} to {_fmt_date(period['period_end_date'])})",
                styles["Normal"],
            ))
            story.append(_subject_table(period["subjects"]))
            story.append(Spacer(1, 0.3 * cm))
    doc.build(story, onFirstPage=watermark_page(logo), onLaterPages=watermark_page(logo))
    return buffer.getvalue()
