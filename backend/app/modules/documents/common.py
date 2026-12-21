"""Shared building blocks for the document renderers.

Renderers are pure functions: they take plain dicts and return PDF bytes built
in a BytesIO buffer. They never touch the database or the filesystem.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from io import BytesIO
from typing import Any, Optional
from xml.sax.saxutils import escape

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Flowable

# --- Palette ---------------------------------------------------------------

INK = colors.HexColor("#1f2933")
MUTED = colors.HexColor("#5f6b76")
LINE = colors.HexColor("#9aa5b1")
NAVY = colors.HexColor("#003f88")
BLUE = colors.HexColor("#0057b8")
SKY = colors.HexColor("#00a9e0")
GREEN = colors.HexColor("#1b5e20")
GREEN_FILL = colors.HexColor("#e3f1e4")
GOLD = colors.HexColor("#d4af37")
GOLD_DARK = colors.HexColor("#b8860b")
HEADER_FILL = colors.HexColor("#eef2f6")


# --- Branding ----------------------------------------------------------------


@dataclass
class Branding:
    """Everything a document header needs about the school."""

    name: str
    code: Optional[str] = None
    motto: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    logo: Optional[bytes] = None
    language: str = "FR"
    institution_type: Optional[str] = None
    principal_name: Optional[str] = None
    principal_title: Optional[str] = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def location(self) -> str:
        return ", ".join(part for part in (self.address, self.city) if part)

    @property
    def contact_line(self) -> str:
        return " · ".join(part for part in (self.phone, self.email) if part)


# --- Language ------------------------------------------------------------------

LABELS: dict[str, dict[str, str]] = {
    "date": {"EN": "Date", "FR": "Date"},
    "student": {"EN": "Student", "FR": "Élève"},
    "name": {"EN": "Name", "FR": "Nom"},
    "class": {"EN": "Class", "FR": "Classe"},
    "registration": {"EN": "Registration No.", "FR": "Matricule"},
    "dob": {"EN": "Date of birth", "FR": "Date de naissance"},
    "birth_place": {"EN": "Place of birth", "FR": "Lieu de naissance"},
    "sex": {"EN": "Sex", "FR": "Sexe"},
    "academic_year": {"EN": "Academic year", "FR": "Année académique"},
    "term": {"EN": "Term", "FR": "Trimestre"},
    "semester": {"EN": "Semester", "FR": "Semestre"},
    "subject": {"EN": "Subject", "FR": "Matière"},
    "average": {"EN": "Average", "FR": "Moyenne"},
    "grade": {"EN": "Grade", "FR": "Note"},
    "remark": {"EN": "Remark", "FR": "Appréciation"},
    "rank": {"EN": "Rank", "FR": "Rang"},
    "signature": {"EN": "Signature", "FR": "Signature"},
    "principal": {"EN": "Principal", "FR": "Principal"},
    "verify": {"EN": "Scan to verify", "FR": "Scanner pour vérifier"},
    "printed": {"EN": "Printed on", "FR": "Imprimé le"},
    "page": {"EN": "Page", "FR": "Page"},
}


def lang_of(value: Optional[str]) -> str:
    return "EN" if (value or "").strip().upper().startswith("EN") else "FR"


def label(key: str, language: str) -> str:
    entry = LABELS.get(key, {})
    return entry.get(language) or entry.get("EN") or key


def pick(language: str, english: str, french: str) -> str:
    return french if language == "FR" else english


# --- Formatting ------------------------------------------------------------------

FR_MONTHS = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]


def esc(value: Any) -> str:
    """Escape text for reportlab Paragraph markup."""
    return escape("" if value is None else str(value))


def fmt_date(value: Any, language: str = "EN", long: bool = False) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value[:10])
        except ValueError:
            return value
    if isinstance(value, datetime):
        value = value.date()
    if not long:
        return value.strftime("%d/%m/%Y")
    if language == "FR":
        return f"{value.day} {FR_MONTHS[value.month - 1]} {value.year}"
    return value.strftime("%B %d, %Y").replace(" 0", " ")


def fmt_number(value: Any, digits: int = 2) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, (int, float)):
        return f"{value:.{digits}f}"
    return str(value)


def fmt_money(amount: Optional[int], currency: str = "XAF") -> str:
    """Amounts are whole francs (CFA has no cents): fee structures, invoices and payments
    all store francs. Show them with thin grouping, e.g. 73 000 XAF; negatives keep a sign."""
    value = int(amount or 0)
    whole = f"{abs(value):,}".replace(",", " ")
    return f"{'-' if value < 0 else ''}{whole} {currency}"


def ordinal(value: Optional[int], language: str = "EN") -> str:
    if value is None:
        return "—"
    if language == "FR":
        return f"{value}{'er' if value == 1 else 'e'}"
    if 10 <= value % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(value % 10, "th")
    return f"{value}{suffix}"


# --- Paragraph styles -----------------------------------------------------------


def styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("base", fontName="Helvetica", fontSize=9.5, leading=12.5, textColor=INK)
    return {
        "base": base,
        "small": ParagraphStyle("small", parent=base, fontSize=8, leading=10),
        "small_center": ParagraphStyle("small_center", parent=base, fontSize=8, leading=10, alignment=TA_CENTER),
        "tiny": ParagraphStyle("tiny", parent=base, fontSize=7, leading=8.5, textColor=MUTED),
        "cell": ParagraphStyle("cell", parent=base, fontSize=8, leading=9.5),
        "cell_bold": ParagraphStyle("cell_bold", parent=base, fontName="Helvetica-Bold", fontSize=8, leading=9.5),
        "cell_center": ParagraphStyle("cell_center", parent=base, fontSize=8, leading=9.5, alignment=TA_CENTER),
        "head_cell": ParagraphStyle(
            "head_cell", parent=base, fontName="Helvetica-Bold", fontSize=7.5, leading=9, alignment=TA_CENTER
        ),
        "body": ParagraphStyle("body", parent=base, fontSize=11, leading=16),
        "body_right": ParagraphStyle("body_right", parent=base, fontSize=11, leading=16, alignment=TA_RIGHT),
        "title": ParagraphStyle(
            "title", parent=base, fontName="Helvetica-Bold", fontSize=18, leading=22, alignment=TA_CENTER
        ),
        "title_left": ParagraphStyle(
            "title_left", parent=base, fontName="Helvetica-Bold", fontSize=18, leading=22, alignment=TA_LEFT
        ),
        "section": ParagraphStyle(
            "section", parent=base, fontName="Helvetica-Bold", fontSize=10, leading=13, alignment=TA_CENTER
        ),
        "center": ParagraphStyle("center", parent=base, alignment=TA_CENTER),
        "right": ParagraphStyle("right", parent=base, alignment=TA_RIGHT),
    }


# --- Images and QR --------------------------------------------------------------


def image_reader(data: Optional[bytes]) -> Optional[ImageReader]:
    if not data:
        return None
    try:
        return ImageReader(BytesIO(data))
    except Exception:  # an unreadable logo must not break the document
        return None


def draw_logo(canvas, data: Optional[bytes], x: float, y: float, size: float) -> bool:
    """Draw the logo inside a size x size box anchored at (x, y). True if drawn."""
    reader = image_reader(data)
    if reader is None:
        return False
    width, height = reader.getSize()
    scale = min(size / width, size / height)
    w, h = width * scale, height * scale
    canvas.drawImage(reader, x + (size - w) / 2, y + (size - h) / 2, w, h, mask="auto")
    return True


def draw_qr(canvas, value: Optional[str], x: float, y: float, size: float) -> None:
    if not value:
        return
    widget = QrCodeWidget(value, barLevel="M")
    left, bottom, right, top = widget.getBounds()
    drawing = Drawing(size, size, transform=[size / (right - left), 0, 0, size / (top - bottom), 0, 0])
    drawing.add(widget)
    renderPDF.draw(drawing, canvas, x, y)


class QrFlowable(Flowable):
    """A QR code with a short caption, for use inside platypus stories."""

    def __init__(self, value: str, size: float, caption: Optional[str] = None):
        super().__init__()
        self.value = value
        self.size = size
        self.caption = caption
        self.width = size
        self.height = size + (10 if caption else 0)

    def draw(self):
        offset = 10 if self.caption else 0
        draw_qr(self.canv, self.value, 0, offset, self.size)
        if self.caption:
            self.canv.setFont("Helvetica", 6.5)
            self.canv.setFillColor(MUTED)
            self.canv.drawCentredString(self.size / 2, 2, self.caption)


def initials(name: str, limit: int = 3) -> str:
    words = [word for word in (name or "").replace("-", " ").split() if word[:1].isalnum()]
    return "".join(word[0] for word in words[:limit]).upper() or "S"
