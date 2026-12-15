"""Certificates: landscape A4, gold frame, corners, badge and ribbon.

Kinds: ACHIEVEMENT, ENROLLMENT, COMPLETION, CONDUCT. The decorative images
ship with this module (assets/) and are read, never written.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from typing import Optional

from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import Paragraph

from app.modules.branding.watermark import draw_watermark
from app.modules.documents.common import (
    GOLD,
    GOLD_DARK,
    INK,
    MUTED,
    Branding,
    draw_logo,
    draw_qr,
    esc,
    fmt_date,
    label,
)

WIDTH, HEIGHT = landscape(A4)
ASSETS = Path(__file__).resolve().parent.parent / "assets"

KINDS = ("ACHIEVEMENT", "ENROLLMENT", "COMPLETION", "CONDUCT")


@lru_cache(maxsize=8)
def _asset(name: str) -> Optional[ImageReader]:
    path = ASSETS / name
    if not path.is_file():
        return None
    return ImageReader(BytesIO(path.read_bytes()))


def default_wording(kind: str, lang: str, data: dict) -> dict:
    """Title, subtitle, ribbon and description for a kind, before any override."""
    school = data.get("institution") or ""
    klass = data.get("class_name") or ""
    year = data.get("academic_year") or ""
    fr = lang == "FR"
    if kind == "ENROLLMENT":
        return {
            "title": "CERTIFICAT" if fr else "CERTIFICATE",
            "subtitle": "DE SCOLARITÉ" if fr else "OF ENROLLMENT",
            "ribbon": "ATTESTATION" if fr else "THIS IS TO CERTIFY THAT",
            "text": (
                f"est régulièrement inscrit(e) à {school} en classe de {klass} pour l'année scolaire {year}."
                if fr
                else f"is duly enrolled at {school} in {klass} for the {year} academic year."
            ),
        }
    if kind == "COMPLETION":
        return {
            "title": "CERTIFICAT" if fr else "CERTIFICATE",
            "subtitle": "DE FIN D'ÉTUDES" if fr else "OF COMPLETION",
            "ribbon": "DÉCERNÉ À" if fr else "PROUDLY PRESENTED TO",
            "text": (
                f"pour avoir achevé avec succès le cycle d'études en {klass} à {school} ({year})."
                if fr
                else f"for successfully completing the course of study in {klass} at {school} ({year})."
            ),
        }
    if kind == "CONDUCT":
        return {
            "title": "CERTIFICAT" if fr else "CERTIFICATE",
            "subtitle": "DE BONNE CONDUITE" if fr else "OF GOOD CONDUCT",
            "ribbon": "DÉCERNÉ À" if fr else "PROUDLY PRESENTED TO",
            "text": (
                f"en reconnaissance de sa conduite exemplaire, de sa discipline et de son respect à {school} "
                f"durant l'année scolaire {year}."
                if fr
                else f"in recognition of exemplary conduct, discipline and respect at {school} "
                f"during the {year} academic year."
            ),
        }
    return {
        "title": "CERTIFICAT" if fr else "CERTIFICATE",
        "subtitle": "D'EXCELLENCE" if fr else "OF ACHIEVEMENT",
        "ribbon": "DÉCERNÉ À" if fr else "PROUDLY PRESENTED TO",
        "text": (
            f"en reconnaissance de ses résultats remarquables en {klass} à {school} durant l'année scolaire {year}."
            if fr
            else f"in recognition of outstanding academic performance in {klass} at {school} "
            f"during the {year} academic year."
        ),
    }


def _fit_font(c, text: str, font: str, size: float, max_width: float, minimum: float = 14) -> float:
    while size > minimum and c.stringWidth(text, font, size) > max_width:
        size -= 1
    return size


def render_certificate(branding: Branding, data: dict, qr_value: Optional[str] = None) -> bytes:
    """data: kind, student_name, institution, class_name, academic_year, issued_on,
    number, title?, subtitle?, ribbon?, text?, signer_name?, signer_title?."""
    lang = branding.language
    kind = (data.get("kind") or "ACHIEVEMENT").upper()
    wording = default_wording(kind, lang, data)
    title = (data.get("title") or wording["title"]).upper()
    subtitle = (data.get("subtitle") or wording["subtitle"]).upper()
    ribbon_text = (data.get("ribbon") or wording["ribbon"]).upper()
    text = data.get("text") or wording["text"]

    buffer = BytesIO()
    c = pdf_canvas.Canvas(buffer, pagesize=(WIDTH, HEIGHT))
    c.setTitle(f"{title.title()} {subtitle.title()} - {data.get('student_name', '')}")
    c.setAuthor(branding.name)

    # Frame: gold outer border and a thin inner rule.
    c.setStrokeColor(GOLD)
    c.setLineWidth(2)
    c.rect(1 * mm, 1 * mm, WIDTH - 2 * mm, HEIGHT - 2 * mm)
    c.setLineWidth(0.8)
    c.rect(10 * mm, 10 * mm, WIDTH - 20 * mm, HEIGHT - 20 * mm)

    corner = 100 * mm
    left, right = _asset("corner_left.png"), _asset("corner_right.png")
    if left:
        c.drawImage(left, 0, 0, corner, corner, mask="auto", preserveAspectRatio=True)
    if right:
        c.drawImage(right, WIDTH - corner, HEIGHT - corner, corner, corner, mask="auto", preserveAspectRatio=True)

    draw_watermark(c, branding.logo, WIDTH, HEIGHT)  # washed-out school logo behind the text
    badge = _asset("badge.png")
    if badge:
        c.drawImage(badge, 20 * mm, HEIGHT - 60 * mm, 40 * mm, 40 * mm, mask="auto", preserveAspectRatio=True)
    # The school logo sits in the badge's seal; falls back to the badge alone.
    draw_logo(c, branding.logo, 30 * mm, HEIGHT - 50 * mm, 20 * mm)

    center = WIDTH / 2
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 14)
    name_line = branding.name.upper()
    c.setFont("Helvetica-Bold", _fit_font(c, name_line, "Helvetica-Bold", 14, 170 * mm, 9))
    c.drawCentredString(center, HEIGHT - 36 * mm, name_line)
    if branding.motto:
        c.setFont("Helvetica-Oblique", 9)
        c.setFillColor(MUTED)
        c.drawCentredString(center, HEIGHT - 41 * mm, branding.motto[:110])

    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 46)
    c.drawCentredString(center, HEIGHT - 60 * mm, title)
    c.setFillColor(GOLD_DARK)
    c.setFont("Helvetica-Bold", _fit_font(c, subtitle, "Helvetica-Bold", 20, 190 * mm))
    c.drawCentredString(center, HEIGHT - 70 * mm, subtitle)

    ribbon = _asset("ribbon.png")
    ribbon_w, ribbon_h = 180 * mm, 15 * mm
    ribbon_y = HEIGHT - 90 * mm
    if ribbon:
        c.drawImage(ribbon, center - ribbon_w / 2, ribbon_y, ribbon_w, ribbon_h, mask="auto")
    else:
        c.setFillColor(GOLD)
        c.rect(center - ribbon_w / 2, ribbon_y, ribbon_w, ribbon_h, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(center, ribbon_y + ribbon_h / 2 - 4, ribbon_text)

    recipient = data.get("student_name") or ""
    c.setFillColor(INK)
    size = _fit_font(c, recipient, "Times-BoldItalic", 40, 200 * mm, 20)
    c.setFont("Times-BoldItalic", size)
    c.drawCentredString(center, HEIGHT - 113 * mm, recipient)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1)
    c.line(center - 80 * mm, HEIGHT - 118 * mm, center + 80 * mm, HEIGHT - 118 * mm)

    description = ParagraphStyle(
        "description", fontName="Times-Roman", fontSize=13, leading=18, alignment=TA_CENTER, textColor=MUTED
    )
    paragraph = Paragraph(esc(text), description)
    box_w = WIDTH * 0.68
    _, box_h = paragraph.wrap(box_w, 30 * mm)
    paragraph.drawOn(c, center - box_w / 2, HEIGHT - 124 * mm - box_h)

    # Signatures: date on the left, signer on the right.
    line_y = 40 * mm
    c.setStrokeColor(INK)
    c.setLineWidth(0.6)
    for x in (center - 80 * mm, center + 30 * mm):
        c.line(x, line_y, x + 50 * mm, line_y)
    c.setFillColor(INK)
    c.setFont("Helvetica", 11)
    c.drawCentredString(center - 55 * mm, line_y + 2 * mm, fmt_date(data.get("issued_on") or date.today(), lang, long=True))
    c.setFont("Helvetica-Bold", 11)
    signer = data.get("signer_name") or branding.principal_name
    if signer:
        c.drawCentredString(center + 55 * mm, line_y + 2 * mm, signer[:40])
    c.setFont("Helvetica", 9)
    c.setFillColor(MUTED)
    c.drawCentredString(center - 55 * mm, line_y - 5 * mm, label("date", lang).upper())
    c.drawCentredString(
        center + 55 * mm, line_y - 5 * mm, (data.get("signer_title") or branding.principal_title or label("principal", lang)).upper()
    )

    # Reference and verification QR, bottom right inside the frame.
    number = data.get("number") or ""
    qr_size = 24 * mm
    if qr_value:
        draw_qr(c, qr_value, WIDTH - 14 * mm - qr_size, 16 * mm, qr_size)
        c.setFont("Helvetica", 6.5)
        c.drawCentredString(WIDTH - 14 * mm - qr_size / 2, 14 * mm, label("verify", lang))
    c.setFont("Helvetica", 8)
    c.setFillColor(MUTED)
    number_label = "N° de certificat" if lang == "FR" else "Certificate No."
    c.drawCentredString(center, 14 * mm, f"{number_label}: {number}")

    c.showPage()
    c.save()
    return buffer.getvalue()
