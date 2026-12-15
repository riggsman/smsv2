"""Admission letter: blue diagonal header band, wording by level.

The wording follows the Primary, Secondary and University admission templates.
"""

from __future__ import annotations

from datetime import date
from io import BytesIO
from typing import Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import Frame, Paragraph, Spacer, Table, TableStyle

from app.modules.branding.watermark import draw_watermark
from app.modules.documents.common import (
    BLUE,
    INK,
    LINE,
    NAVY,
    SKY,
    Branding,
    draw_logo,
    draw_qr,
    esc,
    fmt_date,
    initials,
    label,
    styles,
)

WIDTH, HEIGHT = A4
MARGIN = 20 * mm


def _wording(level: str, lang: str, d: dict) -> tuple[str, list[str], list[str]]:
    """Title, body paragraphs and bullet points (all already escaped)."""
    school = f"<b>{esc(d['institution'])}</b>"
    session = f"<b>{esc(d.get('academic_year') or '—')}</b>"
    klass = f"<b>{esc(d.get('class_name') or '—')}</b>"
    number = f"<b>{esc(d.get('admission_number') or '—')}</b>"
    deadline = d.get("deadline")
    deadline_text = f"<b>{esc(fmt_date(deadline, lang, long=True))}</b>" if deadline else None
    bullets: list[str] = []

    if lang == "FR":
        if level == "UNIVERSITY":
            title = "OFFRE D'ADMISSION"
            program = _program_phrase_fr(d)
            body = [
                f"Nous avons le plaisir de vous offrir une admission à {school}{program} "
                f"pour l'année académique {session}.",
                f"Votre numéro matricule est : {number}",
            ]
            bullets = [
                "<b>Frais de scolarité :</b> consultez l'échéancier des frais ou le portail pour les dates de paiement.",
                "<b>Dossier médical :</b> un certificat d'aptitude médicale et le carnet de vaccination sont exigés.",
                "<b>Étudiants internationaux :</b> la demande de visa étudiant doit être faite dès l'acceptation.",
            ]
        elif level == "PRIMARY":
            title = "OFFRE D'ADMISSION"
            body = [
                f"Nous avons le plaisir de vous informer que vous êtes admis(e) à {school} "
                f"pour l'année scolaire {session}.",
                f"Votre numéro d'admission est : {number}",
                f"Classe : {klass}",
            ]
        else:
            title = "OFFRE D'ADMISSION"
            body = [
                f"Félicitations ! Vous êtes admis(e) à {school} en classe de {klass} pour l'année scolaire {session}.",
                f"Numéro d'admission / matricule : {number}",
                "Nous nous réjouissons de votre contribution à notre communauté scolaire.",
            ]
        if deadline_text:
            body.append(f"Veuillez confirmer votre acceptation avant le {deadline_text} et finaliser votre inscription.")
        else:
            body.append("Veuillez confirmer votre acceptation et finaliser votre inscription dans les délais indiqués.")
        body.append("Félicitations !")
        return title, body, bullets

    if level == "UNIVERSITY":
        title = "OFFER OF ADMISSION"
        program = _program_phrase_en(d)
        body = [
            f"We are delighted to offer you admission to {school}{program} during the {session} academic session.",
            f"Your Matriculation Number is: {number}",
        ]
        bullets = [
            "<b>Tuition and Fees:</b> please refer to the fee schedule or visit our portal for payment deadlines.",
            "<b>Medical Requirements:</b> all admitted students must submit a medical fitness certificate "
            "and vaccination records as per national health guidelines.",
            "<b>Visa/Immigration (international students):</b> apply for a student visa immediately upon acceptance.",
        ]
    elif level == "PRIMARY":
        title = "ADMISSION OFFER"
        body = [
            f"We are pleased to inform you that you have been offered admission into {school} "
            f"for the {session} academic year.",
            f"Your Admission Number is: {number}",
            f"Class: {klass}",
        ]
    else:
        title = "ADMISSION OFFER"
        body = [
            f"Congratulations! You have been admitted to {school} in {klass} for the {session} academic year.",
            f"Admission/Matricule Number: {number}",
            "We look forward to your contribution to our school community.",
        ]
    if deadline_text:
        body.append(f"Please accept this offer by {deadline_text} and complete the necessary registration procedures.")
    else:
        body.append("Please confirm your acceptance and complete the registration procedures by the specified deadline.")
    body.append("Congratulations!")
    return title, body, bullets


def _program_phrase_en(d: dict) -> str:
    parts = []
    if d.get("department"):
        parts.append(f" in the <b>{esc(d['department'])}</b> Department")
    if d.get("faculty"):
        parts.append(f", <b>{esc(d['faculty'])}</b>")
    if d.get("program"):
        parts.append(f" for the <b>{esc(d['program'])}</b> program")
    elif d.get("class_name"):
        parts.append(f" in <b>{esc(d['class_name'])}</b>")
    return "".join(parts)


def _program_phrase_fr(d: dict) -> str:
    parts = []
    if d.get("department"):
        parts.append(f", département <b>{esc(d['department'])}</b>")
    if d.get("faculty"):
        parts.append(f", <b>{esc(d['faculty'])}</b>")
    if d.get("program"):
        parts.append(f", programme <b>{esc(d['program'])}</b>")
    elif d.get("class_name"):
        parts.append(f", niveau <b>{esc(d['class_name'])}</b>")
    return "".join(parts)


def _header(c, branding: Branding) -> None:
    # Diagonal bands across the top of the page.
    c.setFillColor(NAVY)
    path = c.beginPath()
    path.moveTo(0, HEIGHT)
    path.lineTo(WIDTH, HEIGHT)
    path.lineTo(WIDTH, HEIGHT - 26 * mm)
    path.lineTo(0, HEIGHT - 44 * mm)
    path.close()
    c.drawPath(path, fill=1, stroke=0)
    c.setFillColor(SKY)
    path = c.beginPath()
    path.moveTo(0, HEIGHT - 44 * mm)
    path.lineTo(WIDTH, HEIGHT - 26 * mm)
    path.lineTo(WIDTH, HEIGHT - 29 * mm)
    path.lineTo(0, HEIGHT - 47 * mm)
    path.close()
    c.drawPath(path, fill=1, stroke=0)

    logo_size = 22 * mm
    logo_x, logo_y = MARGIN, HEIGHT - 8 * mm - logo_size
    c.setFillColorRGB(1, 1, 1)
    c.circle(logo_x + logo_size / 2, logo_y + logo_size / 2, logo_size / 2 + 1.5 * mm, fill=1, stroke=0)
    if not draw_logo(c, branding.logo, logo_x + 2 * mm, logo_y + 2 * mm, logo_size - 4 * mm):
        c.setFillColor(NAVY)
        c.setFont("Helvetica-Bold", 16)
        c.drawCentredString(logo_x + logo_size / 2, logo_y + logo_size / 2 - 5, initials(branding.name))

    text_x = logo_x + logo_size + 6 * mm
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(text_x, HEIGHT - 16 * mm, branding.name.upper()[:60])
    c.setFont("Helvetica", 8.5)
    y = HEIGHT - 21.5 * mm
    for line in (branding.motto, branding.location, branding.contact_line):
        if line:
            c.drawString(text_x, y, line[:95])
            y -= 4.2 * mm


def _footer(c, branding: Branding, qr_value: Optional[str], reference: str) -> None:
    c.setFillColor(NAVY)
    c.rect(0, 0, WIDTH, 9 * mm, fill=1, stroke=0)
    c.setFillColor(SKY)
    c.rect(0, 9 * mm, WIDTH, 1 * mm, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica", 7.5)
    c.drawString(MARGIN, 3.5 * mm, " · ".join(p for p in (branding.name, branding.contact_line) if p)[:120])
    c.drawRightString(WIDTH - MARGIN, 3.5 * mm, reference)
    if qr_value:
        size = 24 * mm
        draw_qr(c, qr_value, WIDTH - MARGIN - size, 14 * mm, size)
        c.setFillColor(INK)
        c.setFont("Helvetica", 6.5)
        c.drawCentredString(WIDTH - MARGIN - size / 2, 12.5 * mm, label("verify", branding.language))


def render_admission_letter(branding: Branding, data: dict, qr_value: Optional[str] = None) -> bytes:
    """data: student_name, institution, academic_year, admission_number, class_name,
    level (PRIMARY|SECONDARY|UNIVERSITY), issued_on, deadline?, department?, faculty?,
    program?, signer_name?, signer_title?, reference."""
    lang = branding.language
    level = data.get("level") or "SECONDARY"
    st = styles()
    title, body, bullets = _wording(level, lang, data)

    buffer = BytesIO()
    c = pdf_canvas.Canvas(buffer, pagesize=A4)
    c.setTitle(f"{title.title()} - {data['student_name']}")
    c.setAuthor(branding.name)
    draw_watermark(c, branding.logo, *A4)  # washed-out school logo behind the letter
    _header(c, branding)
    reference = data.get("reference") or ""
    _footer(c, branding, qr_value, reference)

    story: list = []
    meta = Table(
        [
            [
                Paragraph(f"<b>{'Réf.' if lang == 'FR' else 'Ref.'}</b> {esc(reference)}", st["base"]),
                Paragraph(
                    f"<b>{label('date', lang)}:</b> {esc(fmt_date(data.get('issued_on') or date.today(), lang, long=True))}",
                    st["right"],
                ),
            ]
        ],
        colWidths=[(WIDTH - 2 * MARGIN) / 2] * 2,
    )
    meta.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story += [meta, Spacer(1, 9 * mm)]
    story.append(Paragraph(f'<font color="{BLUE.hexval()}">{esc(title)}</font>', st["title"]))
    story.append(Spacer(1, 2 * mm))
    rule = Table([[""]], colWidths=[40 * mm], rowHeights=[1])
    rule.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, -1), 1.5, SKY)]))
    story += [rule, Spacer(1, 8 * mm)]

    greeting = "Cher/Chère" if lang == "FR" else "Dear"
    story.append(Paragraph(f"{greeting} {esc(data['student_name'])},", st["body"]))
    story.append(Spacer(1, 4 * mm))
    for paragraph in body:
        story.append(Paragraph(paragraph, st["body"]))
        story.append(Spacer(1, 3 * mm))
    if bullets:
        heading = "Informations importantes" if lang == "FR" else "Important Information"
        story.append(Paragraph(f"<b>{heading}</b>", st["body"]))
        for bullet in bullets:
            story.append(Paragraph(bullet, st["body"], bulletText="•"))
        story.append(Spacer(1, 3 * mm))

    story.append(Spacer(1, 8 * mm))
    closing = "Veuillez agréer nos salutations distinguées," if lang == "FR" else "Sincerely,"
    story.append(Paragraph(closing, st["body"]))
    story.append(Spacer(1, 16 * mm))
    signature = Table([[""]], colWidths=[60 * mm], rowHeights=[1])
    signature.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, -1), 0.6, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    signature.hAlign = "LEFT"
    story.append(signature)
    signer = data.get("signer_name") or branding.principal_name
    if signer:
        story.append(Paragraph(f"<b>{esc(signer)}</b>", st["body"]))
    story.append(Paragraph(esc(data.get("signer_title") or branding.principal_title or label("principal", lang)), st["body"]))
    story.append(Paragraph(esc(branding.name), st["body"]))

    frame = Frame(MARGIN, 40 * mm, WIDTH - 2 * MARGIN, HEIGHT - 62 * mm - 40 * mm, showBoundary=0)
    # A letter is one page: addFromList consumes what fits, the rest never overlaps the footer.
    frame.addFromList(story, c)
    c.showPage()
    c.save()
    return buffer.getvalue()
