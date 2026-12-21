"""Report card: green bordered tables, school header, coefficient-weighted results."""

from __future__ import annotations

from typing import Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, Spacer, Table, TableStyle

from app.modules.documents.common import (
    GREEN,
    GREEN_FILL,
    Branding,
    esc,
    fmt_date,
    fmt_number,
    label,
    ordinal,
    pick,
    styles,
)
from app.modules.documents.renderers.base import (
    build_pdf,
    content_width,
    footer_painter,
    grid_table,
    school_header,
)

MARGIN = 12 * mm


def _section(title: str, st: dict, width: float) -> Table:
    table = Table([[Paragraph(f'<font color="white"><b>{esc(title)}</b></font>', st["section"])]], colWidths=[width])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), GREEN),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _pairs(rows: list[tuple[str, str]], st: dict, width: float, columns: int = 2) -> Table:
    """Label/value pairs laid out in `columns` pairs per row."""
    cells: list[list] = []
    for start in range(0, len(rows), columns):
        line = []
        for key, value in rows[start:start + columns]:
            line += [Paragraph(f"<b>{esc(key)}</b>", st["cell"]), Paragraph(esc(value or "—"), st["cell"])]
        while len(line) < columns * 2:
            line += ["", ""]
        cells.append(line)
    label_w = width * 0.17
    value_w = width / columns - label_w
    return grid_table(
        cells,
        [label_w, value_w] * columns,
        accent=GREEN,
        header_rows=0,
        extra=[("BACKGROUND", (i, 0), (i, -1), GREEN_FILL) for i in range(0, columns * 2, 2)],
    )


def _student_block(data: dict, lang: str, st: dict, width: float) -> list:
    s = data["student"]
    period_word = label("semester", lang) if data.get("period_type") == "SEMESTER" else label("term", lang)
    rows = [
        (label("name", lang), s.get("name")),
        (label("registration", lang), s.get("registration_number")),
        (label("class", lang), " ".join(p for p in (s.get("class_name"), s.get("stream_name")) if p)),
        (label("academic_year", lang), data.get("academic_year")),
        (label("dob", lang), fmt_date(s.get("dob"), lang)),
        (period_word, str(data.get("term"))),
        (label("birth_place", lang), s.get("birth_place")),
        (label("sex", lang), s.get("gender")),
    ]
    return [_section(pick(lang, "STUDENT INFORMATION", "INFORMATIONS DE L'ÉLÈVE"), st, width), _pairs(rows, st, width)]


def _points(part: dict | None) -> str:
    return fmt_number(part["points"]) if part else "—"


def _results_table(data: dict, lang: str, st: dict, width: float) -> Table:
    university = data.get("university")
    if university:
        return _university_table(data, lang, st, width)
    sums = data.get("sums") or {}
    subjects = data["subjects"]
    numbers = list(data.get("sequence_numbers") or [])
    with_ca = any(s.get("ca") for s in subjects)
    parts = ["seq1", "seq2"] + (["ca"] if with_ca else []) + ["exam", "total"]

    def out_of(part: str) -> Optional[float]:
        values = {s[part]["out_of"] for s in subjects if s.get(part)}
        return values.pop() if len(values) == 1 else None

    def heading(part: str, name: str) -> str:
        value = out_of(part)
        return f"{name} /{value:g}" if value else name

    first = f"{pick(lang, 'Seq', 'Séq')} {numbers[0] if numbers else 1}"
    second = f"{pick(lang, 'Seq', 'Séq')} {numbers[1] if len(numbers) > 1 else (numbers[0] + 1 if numbers else 2)}"
    names = {"seq1": first, "seq2": second, "ca": pick(lang, "CA", "CC"),
             "exam": pick(lang, "Exam", "Examen"), "total": "Total"}
    head = [pick(lang, "Subject", "Matière"), pick(lang, "Code", "Code"), pick(lang, "Coef.", "Coef.")]
    head += [heading(p, names[p]) for p in parts]
    head += [pick(lang, "Grade", "Cote"), pick(lang, "Remark", "Appréciation")]
    if with_ca:
        widths = [0.19, 0.11, 0.05, 0.075, 0.075, 0.07, 0.08, 0.08, 0.06, 0.19]
    else:
        widths = [0.21, 0.12, 0.06, 0.08, 0.08, 0.09, 0.09, 0.07, 0.20]

    def cell(subject: dict, part: str) -> str:
        item = subject.get(part)
        if not item:
            return "—"
        text = fmt_number(item["points"])
        return text if out_of(part) else f"{text}/{item['out_of']:g}"

    rows = [[Paragraph(esc(h), st["head_cell"]) for h in head]]
    for subject in subjects:
        line = [
            Paragraph(esc(subject["name"]), st["cell"]),
            Paragraph(esc(subject.get("code") or "—"), st["cell_center"]),
            Paragraph(fmt_number(subject.get("coefficient"), 1).rstrip("0").rstrip("."), st["cell_center"]),
        ]
        for part in parts:
            value = cell(subject, part)
            line.append(Paragraph(f"<b>{value}</b>" if part == "total" else value, st["cell_center"]))
        line += [
            Paragraph(esc(subject.get("grade") or "—"), st["cell_center"]),
            Paragraph(esc(subject.get("remark") or ""), st["cell"]),
        ]
        rows.append(line)
    if not subjects:
        rows.append([Paragraph(pick(lang, "No published results.", "Aucun résultat publié."), st["cell"])] + [""] * (len(head) - 1))
    total = [
        Paragraph(f"<b>{pick(lang, 'TOTAL (marks × coef)', 'TOTAL (notes × coef)')}</b>", st["cell"]),
        "",
        Paragraph(f"<b>{fmt_number(data.get('coefficient_total'), 1).rstrip('0').rstrip('.')}</b>", st["cell_center"]),
    ]
    total += [
        Paragraph(f"<b>{fmt_number(sums.get(p)) if sums.get(p) is not None else '—'}</b>", st["cell_center"])
        for p in parts
    ]
    total += ["", Paragraph(f"<b>{esc(data.get('average_remark') or '')}</b>", st["cell"])]
    rows.append(total)
    extra = [("BACKGROUND", (0, -1), (-1, -1), GREEN_FILL), ("SPAN", (0, -1), (1, -1))]
    if not subjects:
        extra.append(("SPAN", (0, 1), (-1, 1)))
    return grid_table(rows, [w * width for w in widths], accent=GREEN, header_fill=GREEN_FILL, extra=extra)


def _university_table(data: dict, lang: str, st: dict, width: float) -> Table:
    university = True
    head = [
        pick(lang, "Subject", "Matière"),
        pick(lang, "Code", "Code"),
        pick(lang, "Coef.", "Coef."),
        pick(lang, "Avg /20", "Moy. /20"),
        pick(lang, "Avg × Coef", "Moy. × Coef"),
        pick(lang, "Grade", "Cote"),
        pick(lang, "Remark", "Appréciation"),
    ]
    head.insert(3, pick(lang, "Credits", "Crédits"))
    widths = [0.23, 0.13, 0.07, 0.08, 0.10, 0.11, 0.08, 0.20]
    rows = [[Paragraph(esc(h), st["head_cell"]) for h in head]]
    for subject in data["subjects"]:
        line = [
            Paragraph(esc(subject["name"]), st["cell"]),
            Paragraph(esc(subject.get("code") or "—"), st["cell_center"]),
            Paragraph(fmt_number(subject.get("coefficient"), 1).rstrip("0").rstrip("."), st["cell_center"]),
            Paragraph(fmt_number(subject.get("average")), st["cell_center"]),
            Paragraph(fmt_number(subject.get("weighted")), st["cell_center"]),
            Paragraph(esc(subject.get("grade") or "—"), st["cell_center"]),
            Paragraph(esc(subject.get("remark") or ""), st["cell"]),
        ]
        line.insert(3, Paragraph(str(subject.get("credits") or 0), st["cell_center"]))
        rows.append(line)
    if not data["subjects"]:
        rows.append([Paragraph(pick(lang, "No published results.", "Aucun résultat publié."), st["cell"])] + [""] * (len(head) - 1))

    total = [
        Paragraph(f"<b>{pick(lang, 'TOTAL', 'TOTAL')}</b>", st["cell"]),
        "",
        Paragraph(f"<b>{fmt_number(data.get('coefficient_total'), 1).rstrip('0').rstrip('.')}</b>", st["cell_center"]),
        Paragraph(f"<b>{fmt_number(data.get('average'))}</b>", st["cell_center"]),
        Paragraph(f"<b>{fmt_number(data.get('weighted_total'))}</b>", st["cell_center"]),
        "",
        Paragraph(f"<b>{esc(data.get('average_remark') or '')}</b>", st["cell"]),
    ]
    if university:
        total.insert(3, Paragraph(f"<b>{data.get('credits_earned') or 0}/{data.get('credits_registered') or 0}</b>", st["cell_center"]))
    rows.append(total)
    extra = [("BACKGROUND", (0, -1), (-1, -1), GREEN_FILL)]
    if not data["subjects"]:
        extra.append(("SPAN", (0, 1), (-1, 1)))
    return grid_table(rows, [w * width for w in widths], accent=GREEN, header_fill=GREEN_FILL, extra=extra)


def _summary(data: dict, lang: str, st: dict, width: float) -> list:
    attendance = data.get("attendance") or {}
    rank = data.get("rank")
    total = data.get("total_students")
    rank_text = f"{ordinal(rank, lang)} / {total}" if rank and total else (ordinal(rank, lang) if rank else "—")
    rows = [
        (pick(lang, "Average /20", "Moyenne /20"), fmt_number(data.get("average"))),
        (
            pick(lang, "Total marks × coef", "Total notes × coef"),
            f"{fmt_number((data.get('sums') or {}).get('total'))} / {fmt_number((data.get('coefficient_total') or 0) * 100, 0)}",
        ),
        (pick(lang, "Class average /20", "Moyenne de la classe /20"), fmt_number(data.get("class_average"))),
        (label("rank", lang), rank_text),
        (pick(lang, "Mention", "Mention"), data.get("average_remark")),
        (pick(lang, "School days", "Jours de classe"), str(attendance.get("school_days") or attendance.get("total", 0))),
        (pick(lang, "Days present", "Jours de présence"), str(attendance.get("present", 0))),
        (pick(lang, "Days absent", "Jours d'absence"), str(attendance.get("absent", 0))),
        (pick(lang, "Late / Excused", "Retards / Excusés"), f"{attendance.get('late', 0)} / {attendance.get('excused', 0)}"),
    ]
    if data.get("university"):
        rows.append(("GPA", fmt_number(data.get("gpa"))))
        rows.append((pick(lang, "Credits earned", "Crédits acquis"), f"{data.get('credits_earned') or 0}/{data.get('credits_registered') or 0}"))
    if data.get("period_start") or data.get("period_end"):
        rows.append(
            (
                pick(lang, "Period", "Période"),
                f"{fmt_date(data.get('period_start'), lang)} – {fmt_date(data.get('period_end'), lang)}",
            )
        )
    return [_section(pick(lang, "SUMMARY", "RÉSUMÉ"), st, width), _pairs(rows, st, width, columns=3 if len(rows) > 6 else 2)]


def _keys(data: dict, lang: str, st: dict, width: float) -> list:
    keys = data.get("grading_keys") or []
    if not keys:
        return []
    head = [pick(lang, "Range /20", "Intervalle /20"), pick(lang, "Grade", "Cote"), label("remark", lang)]
    rows = [[Paragraph(esc(h), st["head_cell"]) for h in head]]
    for key in keys:
        rows.append(
            [
                Paragraph(esc(key["range"]), st["cell_center"]),
                Paragraph(esc(key.get("grade") or "—"), st["cell_center"]),
                Paragraph(esc(key.get("remark") or ""), st["cell"]),
            ]
        )
    return [
        _section(pick(lang, "KEYS TO RATING", "BARÈME D'APPRÉCIATION"), st, width),
        grid_table(rows, [width * 0.25, width * 0.15, width * 0.60], accent=GREEN, header_fill=GREEN_FILL),
    ]


def _signatures(branding: Branding, data: dict, lang: str, st: dict, width: float) -> Table:
    remark = data.get("overall_remark") or ""
    cells = [
        [
            Paragraph(f"<b>{pick(lang, 'Class master', 'Professeur principal')}</b>", st["cell"]),
            Paragraph(f"<b>{pick(lang, 'Parent / Guardian', 'Parent / Tuteur')}</b>", st["cell"]),
            Paragraph(f"<b>{esc(branding.principal_title or label('principal', lang))}</b>", st["cell"]),
        ],
        [
            Paragraph(esc(remark), st["cell"]),
            "",
            Paragraph(esc(branding.principal_name or ""), st["cell"]),
        ],
    ]
    table = Table(cells, colWidths=[width / 3] * 3, rowHeights=[None, 24 * mm])
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, GREEN),
                ("BACKGROUND", (0, 0), (-1, 0), GREEN_FILL),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


def report_card_story(branding: Branding, data: dict, qr_value: Optional[str]) -> list:
    lang = branding.language
    st = styles()
    width = content_width(A4, MARGIN)
    title = pick(lang, "ACADEMIC REPORT CARD", "BULLETIN SCOLAIRE")
    story: list = [
        school_header(branding, st, width, accent=GREEN, qr_value=qr_value),
        Spacer(1, 3 * mm),
        Paragraph(f'<font color="{GREEN.hexval()}">{title}</font>', st["title"]),
        Spacer(1, 3 * mm),
    ]
    story += _student_block(data, lang, st, width)
    story += [Spacer(1, 3 * mm), _section(pick(lang, "ACADEMIC PERFORMANCE", "RÉSULTATS SCOLAIRES"), st, width)]
    story.append(_results_table(data, lang, st, width))
    story += [Spacer(1, 3 * mm), KeepTogether(_summary(data, lang, st, width))]
    keys = _keys(data, lang, st, width)
    if keys:
        story += [Spacer(1, 3 * mm), KeepTogether(keys)]
    story += [
        Spacer(1, 3 * mm),
        KeepTogether([_section(pick(lang, "COMMENTS AND SIGNATURES", "OBSERVATIONS ET SIGNATURES"), st, width),
                      _signatures(branding, data, lang, st, width)]),
    ]
    return story


def render_report_card(branding: Branding, data: dict, qr_value: Optional[str] = None, reference: str = "") -> bytes:
    return render_report_cards(branding, [(data, qr_value, reference)])


def render_report_cards(branding: Branding, cards: list[tuple[dict, Optional[str], str]]) -> bytes:
    """One PDF; each card starts on a new page (bulk class printing)."""
    story: list = []
    for index, (data, qr_value, _reference) in enumerate(cards):
        if index:
            story.append(PageBreak())
        story += report_card_story(branding, data, qr_value)
    reference = cards[0][2] if len(cards) == 1 else ""
    title = pick(branding.language, "Report card", "Bulletin de notes")
    return build_pdf(
        story,
        title=title,
        author=branding.name,
        margins=MARGIN,
        on_page=footer_painter(branding, reference),
    )
