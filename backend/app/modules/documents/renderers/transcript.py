"""Academic transcript: cyan title bar, student and school boxes, one table per period.

Column widths are fixed fractions of the page and every cell is a wrapping
Paragraph, so long course titles never overflow narrow columns.
"""

from __future__ import annotations

from typing import Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, Spacer, Table, TableStyle

from app.modules.documents.common import (
    HEADER_FILL,
    LINE,
    SKY,
    Branding,
    esc,
    fmt_date,
    fmt_number,
    label,
    pick,
    styles,
)
from app.modules.documents.renderers.base import build_pdf, content_width, footer_painter, grid_table, school_header

MARGIN = 12 * mm


def _bar(text: str, st: dict, width: float) -> Table:
    table = Table([[Paragraph(f'<font color="white" size="13"><b>{esc(text)}</b></font>', st["center"])]], colWidths=[width])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SKY), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return table


def _info_boxes(branding: Branding, data: dict, lang: str, st: dict, width: float) -> Table:
    s = data["student"]

    def box(title: str, rows: list[tuple[str, Optional[str]]]) -> list:
        lines = [Paragraph(f"<b>{esc(title)}</b>", st["small"])]
        for key, value in rows:
            lines.append(Paragraph(f"<b>{esc(key)}:</b> {esc(value or '—')}", st["small"]))
        return lines

    left = box(
        pick(lang, "STUDENT", "ÉTUDIANT"),
        [
            (label("name", lang), s.get("name")),
            (label("registration", lang), s.get("registration_number")),
            (label("dob", lang), fmt_date(s.get("dob"), lang)),
            (label("birth_place", lang), s.get("birth_place")),
            (label("sex", lang), s.get("gender")),
        ],
    )
    right = box(
        pick(lang, "INSTITUTION", "ÉTABLISSEMENT"),
        [
            (label("name", lang), branding.name),
            ("Code", branding.code),
            (label("class", lang), " ".join(p for p in (s.get("class_name"), s.get("stream_name")) if p)),
            (pick(lang, "Status", "Statut"), s.get("status")),
            (pick(lang, "Address", "Adresse"), branding.location),
        ],
    )
    table = Table([[left, right]], colWidths=[width / 2 - 2 * mm, width / 2 - 2 * mm], hAlign="CENTER")
    table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (0, 0), 0.6, LINE),
                ("BOX", (1, 0), (1, 0), 0.6, LINE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _period_table(period: dict, year: str, university: bool, lang: str, st: dict, width: float) -> list:
    word = pick(lang, "Semester", "Semestre") if period.get("period_type") == "SEMESTER" else pick(lang, "Term", "Trimestre")
    caption = Paragraph(f"<b>{esc(year)} · {word} {period['term']}</b>", st["base"])
    if university:
        head = ["SN", "Code", pick(lang, "Course title", "Intitulé du cours"), pick(lang, "Credit", "Crédit"),
                pick(lang, "Score /20", "Note /20"), pick(lang, "Grade", "Cote"), pick(lang, "Grade point", "Points"),
                pick(lang, "Earned", "Acquis"), pick(lang, "Weighted", "Pondéré")]
        fractions = [0.05, 0.10, 0.33, 0.07, 0.09, 0.07, 0.09, 0.08, 0.12]
    else:
        head = ["SN", "Code", pick(lang, "Subject", "Matière"), "Coef.", pick(lang, "Average /20", "Moyenne /20"),
                pick(lang, "Avg × Coef", "Moy. × Coef"), pick(lang, "Assessments", "Évaluations")]
        fractions = [0.06, 0.12, 0.38, 0.08, 0.12, 0.12, 0.12]
    rows = [[Paragraph(esc(h), st["head_cell"]) for h in head]]

    total_credits = total_earned = 0
    total_weighted = 0.0
    total_coef = 0.0
    total_coef_points = 0.0
    for index, subject in enumerate(period["subjects"], start=1):
        average = subject.get("average")
        code = Paragraph(esc(subject.get("subject_code") or "—"), st["cell_center"])
        name = Paragraph(esc(subject.get("subject_name")), st["cell"])
        if university:
            credits = int(subject.get("credits") or 0)
            point = subject.get("grade_point")
            earned = credits if point and point > 0 else 0
            weighted = round(point * credits, 2) if point is not None else None
            total_credits += credits
            total_earned += earned
            total_weighted += weighted or 0
            rows.append([
                Paragraph(str(index), st["cell_center"]), code, name,
                Paragraph(str(credits), st["cell_center"]),
                Paragraph(fmt_number(average), st["cell_center"]),
                Paragraph(esc(subject.get("grade") or "—"), st["cell_center"]),
                Paragraph(fmt_number(point), st["cell_center"]),
                Paragraph(str(earned), st["cell_center"]),
                Paragraph(fmt_number(weighted), st["cell_center"]),
            ])
        else:
            coefficient = float(subject.get("coefficient") or 1)
            product = round(average * coefficient, 2) if average is not None else None
            if average is not None:
                total_coef += coefficient
                total_coef_points += product
            rows.append([
                Paragraph(str(index), st["cell_center"]), code, name,
                Paragraph(f"{coefficient:g}", st["cell_center"]),
                Paragraph(fmt_number(average), st["cell_center"]),
                Paragraph(fmt_number(product), st["cell_center"]),
                Paragraph(str(subject.get("assessments_count") or 0), st["cell_center"]),
            ])

    bold = st["cell_bold"]
    if university:
        gpa = period.get("gpa")
        rows.append([
            Paragraph(pick(lang, "TOTAL / GPA", "TOTAL / MPC"), bold), "", "",
            Paragraph(f"<b>{total_credits}</b>", st["cell_center"]),
            Paragraph(f"<b>{fmt_number(period.get('average'))}</b>", st["cell_center"]), "",
            Paragraph(f"<b>{fmt_number(gpa)}</b>", st["cell_center"]),
            Paragraph(f"<b>{total_earned}</b>", st["cell_center"]),
            Paragraph(f"<b>{fmt_number(total_weighted)}</b>", st["cell_center"]),
        ])
    else:
        rows.append([
            Paragraph(pick(lang, "TOTAL / AVERAGE", "TOTAL / MOYENNE"), bold), "", "",
            Paragraph(f"<b>{total_coef:g}</b>", st["cell_center"]),
            Paragraph(f"<b>{fmt_number(period.get('average'))}</b>", st["cell_center"]),
            Paragraph(f"<b>{fmt_number(total_coef_points)}</b>", st["cell_center"]), "",
        ])
    table = grid_table(
        rows,
        [f * width for f in fractions],
        accent=LINE,
        header_fill=HEADER_FILL,
        extra=[("SPAN", (0, -1), (2, -1)), ("BACKGROUND", (0, -1), (-1, -1), HEADER_FILL)],
    )
    return [caption, Spacer(1, 1.5 * mm), table, Spacer(1, 4 * mm)]


def render_transcript(branding: Branding, data: dict, qr_value: Optional[str] = None, reference: str = "") -> bytes:
    """data: student (facts), university (bool), years[{academic_year, average, periods[...]}]."""
    lang = branding.language
    st = styles()
    width = content_width(A4, MARGIN)
    university = bool(data.get("university"))
    story: list = [
        school_header(branding, st, width, accent=SKY, qr_value=qr_value),
        Spacer(1, 3 * mm),
        _bar(pick(lang, "ACADEMIC TRANSCRIPT", "RELEVÉ DE NOTES"), st, width),
        Spacer(1, 3 * mm),
        _info_boxes(branding, data, lang, st, width),
        Spacer(1, 5 * mm),
    ]
    if not data.get("years"):
        story.append(Paragraph(pick(lang, "No results on record.", "Aucun résultat enregistré."), st["base"]))
    for year in data.get("years", []):
        for period in year["periods"]:
            block = _period_table(period, year["academic_year"], university, lang, st, width)
            # Keep a short period together; long ones may split with a repeated header.
            story += [KeepTogether(block)] if len(period["subjects"]) <= 18 else block
        if year.get("average") is not None:
            story.append(
                Paragraph(
                    f"<b>{pick(lang, 'Annual average', 'Moyenne annuelle')} {esc(year['academic_year'])}:</b> "
                    f"{fmt_number(year['average'])} / 20",
                    st["base"],
                )
            )
            story.append(Spacer(1, 5 * mm))

    signer = branding.principal_name or ""
    signature = Table(
        [
            [Paragraph(f"<b>{esc(branding.principal_title or label('principal', lang))}</b>", st["base"])],
            [Spacer(1, 14 * mm)],
            [Paragraph(esc(signer), st["base"])],
        ],
        colWidths=[70 * mm],
        hAlign="RIGHT",
    )
    signature.setStyle(TableStyle([("LINEABOVE", (0, 2), (-1, 2), 0.6, LINE)]))
    story += [Spacer(1, 6 * mm), KeepTogether([signature])]
    return build_pdf(
        story,
        title=pick(lang, "Academic transcript", "Relevé de notes"),
        author=branding.name,
        margins=MARGIN,
        on_page=footer_painter(branding, reference),
    )
