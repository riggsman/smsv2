"""Fee invoice and payment receipt."""

from __future__ import annotations

from typing import Optional

from reportlab.lib.pagesizes import A4, A5
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from app.modules.documents.common import (
    GREEN,
    HEADER_FILL,
    LINE,
    NAVY,
    Branding,
    esc,
    fmt_date,
    fmt_money,
    label,
    pick,
    styles,
)
from app.modules.documents.renderers.base import build_pdf, content_width, footer_painter, grid_table, school_header

MARGIN = 12 * mm

METHODS = {
    "CASH": ("Cash", "Espèces"),
    "BANK": ("Bank transfer", "Virement bancaire"),
    "MOMO": ("MTN Mobile Money", "MTN Mobile Money"),
    "ORANGE": ("Orange Money", "Orange Money"),
}


def _method(value: Optional[str], lang: str) -> str:
    names = METHODS.get((value or "").upper())
    return (names[1] if lang == "FR" else names[0]) if names else (value or "—")


def _party(data: dict, lang: str, st: dict, width: float, title: str) -> Table:
    s = data.get("student") or {}
    lines = [Paragraph(f"<b>{esc(title)}</b>", st["small"])]
    for key, value in (
        (label("name", lang), s.get("name")),
        (label("registration", lang), s.get("registration_number")),
        (label("class", lang), " ".join(p for p in (s.get("class_name"), s.get("stream_name")) if p)),
        (label("academic_year", lang), data.get("academic_year")),
    ):
        lines.append(Paragraph(f"<b>{esc(key)}:</b> {esc(value or '—')}", st["small"]))
    table = Table([[lines]], colWidths=[width])
    table.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 5)]))
    return table


def _amounts(rows: list[tuple[str, str]], st: dict, width: float) -> Table:
    cells = [[Paragraph(esc(k), st["cell_bold"]), Paragraph(esc(v), st["right"])] for k, v in rows]
    return grid_table(cells, [width * 0.6, width * 0.4], accent=LINE, header_rows=0,
                      extra=[("BACKGROUND", (0, -1), (-1, -1), HEADER_FILL)])


def render_invoice(branding: Branding, data: dict, qr_value: Optional[str] = None) -> bytes:
    lang = branding.language
    st = styles()
    width = content_width(A4, MARGIN)
    status = (data.get("status") or "").upper()
    story: list = [
        school_header(branding, st, width, accent=NAVY, qr_value=qr_value),
        Spacer(1, 4 * mm),
        Paragraph(f'<font color="{NAVY.hexval()}">{pick(lang, "FEE INVOICE", "FACTURE DE SCOLARITÉ")}</font>', st["title"]),
        Paragraph(f"<b>N°</b> {esc(data['number'])} · {label('date', lang)}: {fmt_date(data.get('issued_on'), lang)} · "
                  f"{pick(lang, 'Status', 'Statut')}: <b>{esc(status)}</b>", st["center"]),
        Spacer(1, 4 * mm),
        _party(data, lang, st, width, pick(lang, "BILLED TO", "FACTURÉ À")),
        Spacer(1, 4 * mm),
    ]
    period = ""
    if data.get("period_start") or data.get("period_end"):
        period = f" ({fmt_date(data.get('period_start'), lang)} – {fmt_date(data.get('period_end'), lang)})"
    adjustments = data.get("adjustments") or []
    kinds = {
        "DISCOUNT": pick(lang, "Discount", "Remise"),
        "SCHOLARSHIP": pick(lang, "Scholarship", "Bourse"),
        "WAIVER": pick(lang, "Waiver", "Dispense"),
        "EXEMPTION": pick(lang, "Exemption", "Exonération"),
        "LIBRARY_FINE": pick(lang, "Library fine", "Amende de bibliothèque"),
    }
    lines = []
    if adjustments:
        lines.append((pick(lang, "School fees", "Frais de scolarité") + period, fmt_money(data.get("gross"))))
        for item in adjustments:
            what = kinds.get(item["kind"], item["kind"].title())
            if item.get("percent") is not None:
                what += f" {item['percent']:g}%"
            if item.get("fee_type"):
                what += f" ({item['fee_type'].title()})"
            what += f": {item['label']}"
            lines.append((what, fmt_money(item["amount"])))
        lines.append((pick(lang, "Total due", "Total à payer"), fmt_money(data.get("total"))))
    else:
        lines.append((pick(lang, "School fees", "Frais de scolarité") + period, fmt_money(data.get("total"))))
    lines += [
        (pick(lang, "Amount paid", "Montant payé"), fmt_money(data.get("paid"))),
        (pick(lang, "Balance due", "Reste à payer"), fmt_money(data.get("balance"))),
    ]
    story.append(_amounts(lines, st, width))

    payments = data.get("payments") or []
    if payments:
        story += [Spacer(1, 5 * mm), Paragraph(f"<b>{pick(lang, 'Payment history', 'Historique des paiements')}</b>", st["base"]), Spacer(1, 1.5 * mm)]
        head = [label("date", lang), pick(lang, "Method", "Mode"), pick(lang, "Reference", "Référence"),
                pick(lang, "Status", "Statut"), pick(lang, "Amount", "Montant")]
        rows = [[Paragraph(esc(h), st["head_cell"]) for h in head]]
        for p in payments:
            rows.append([
                Paragraph(fmt_date(p.get("date"), lang), st["cell_center"]),
                Paragraph(esc(_method(p.get("method"), lang)), st["cell"]),
                Paragraph(esc(p.get("reference") or "—"), st["cell"]),
                Paragraph(esc(p.get("status") or ""), st["cell_center"]),
                Paragraph(fmt_money(p.get("amount")), st["right"]),
            ])
        story.append(grid_table(rows, [width * f for f in (0.16, 0.22, 0.28, 0.14, 0.20)], accent=LINE, header_fill=HEADER_FILL))

    story += [
        Spacer(1, 8 * mm),
        Paragraph(pick(lang, "Please quote the invoice number with every payment.",
                       "Veuillez indiquer le numéro de facture lors de chaque paiement."), st["small"]),
    ]
    return build_pdf(story, title=pick(lang, "Invoice", "Facture") + f" {data['number']}", author=branding.name,
                     margins=MARGIN, on_page=footer_painter(branding, data["number"]))


def render_receipt(branding: Branding, data: dict, qr_value: Optional[str] = None) -> bytes:
    lang = branding.language
    st = styles()
    margin = 10 * mm
    width = content_width(A5, margin)
    story: list = [
        school_header(branding, st, width, accent=GREEN, qr_value=qr_value, logo_size=18 * mm),
        Spacer(1, 3 * mm),
        Paragraph(f'<font color="{GREEN.hexval()}">{pick(lang, "PAYMENT RECEIPT", "REÇU DE PAIEMENT")}</font>', st["title"]),
        Paragraph(f"<b>N°</b> {esc(data['number'])} · {label('date', lang)}: {fmt_date(data.get('paid_on'), lang)}", st["center"]),
        Spacer(1, 3 * mm),
        _party(data, lang, st, width, pick(lang, "RECEIVED FROM", "REÇU DE")),
        Spacer(1, 3 * mm),
    ]
    rows = [
        (pick(lang, "Purpose", "Objet"), (data.get("purpose") or "").title()),
        (pick(lang, "Payment method", "Mode de paiement"), _method(data.get("method"), lang)),
    ]
    if data.get("reference"):
        rows.append((pick(lang, "Transaction reference", "Référence de transaction"), data["reference"]))
    if data.get("invoice_total") is not None:
        rows += [
            (pick(lang, "Invoice total", "Total facturé"), fmt_money(data.get("invoice_total"))),
            (pick(lang, "Total paid to date", "Total payé à ce jour"), fmt_money(data.get("invoice_paid"))),
            (pick(lang, "Balance remaining", "Reste à payer"), fmt_money(data.get("invoice_balance"))),
        ]
    rows.append((pick(lang, "AMOUNT RECEIVED", "MONTANT REÇU"), fmt_money(data.get("amount"))))
    story.append(_amounts(rows, st, width))
    if data.get("notes"):
        story += [Spacer(1, 2 * mm), Paragraph(esc(data["notes"]), st["small"])]
    story += [
        Spacer(1, 10 * mm),
        Paragraph(pick(lang, "Bursar's signature and stamp", "Signature et cachet de l'économe"), st["right"]),
    ]
    return build_pdf(story, title=pick(lang, "Receipt", "Reçu") + f" {data['number']}", author=branding.name,
                     pagesize=A5, margins=margin, on_page=footer_painter(branding, data["number"]))
