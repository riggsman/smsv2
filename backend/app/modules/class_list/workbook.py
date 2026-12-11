"""Build the class-list workbook in memory from the Form 1A layout."""

import base64
import binascii
from io import BytesIO

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.page import PageMargins
from openpyxl.worksheet.pagebreak import Break

NAVY = "1F4E79"
TITLE = "2E75B6"
MUTED = "5D6D7E"
LOGO_FILL = "EBF5FB"
ZEBRA = ("F8F9F9", "D6EAF8")
THIN = Border(
    left=Side(style="thin", color="B0B7C3"),
    right=Side(style="thin", color="B0B7C3"),
    top=Side(style="thin", color="B0B7C3"),
    bottom=Side(style="thin", color="B0B7C3"),
)
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
A4_HEIGHT_PT = 841.89
HEADER_HEIGHT_PT = 36 + 22 + 22
DATA_ROW_PT = 18
FOOTER_HEIGHT_PT = 20 + 26


def student_full_name(student) -> str:
    """Join first, middle, and last when those parts are present; otherwise the stored name."""
    parts = [
        getattr(student, "first_name", None),
        getattr(student, "middle_name", None),
        getattr(student, "last_name", None),
    ]
    provided = [part.strip() for part in parts if isinstance(part, str) and part.strip()]
    if provided:
        return " ".join(provided)
    return (getattr(student, "name", None) or "").strip()


def gender_label(value: str | None) -> str:
    text = (value or "").strip().upper()
    return {
        "M": "Male",
        "MALE": "Male",
        "F": "Female",
        "FEMALE": "Female",
        "OTHER": "Other",
    }.get(text, (value or "").strip())


def year_label(academic_year: str) -> str:
    text = (academic_year or "").strip()
    if len(text) == 9 and text[4] == "-" and text[:4].isdigit() and text[5:].isdigit():
        return text.replace("-", "/")
    return text


def logo_bytes(value: str | None) -> bytes | None:
    """Read a data URI or a local image file. Remote addresses stay as an empty logo box."""
    text = (value or "").strip()
    if not text:
        return None
    if text.startswith("data:image/"):
        _, _, payload = text.partition(",")
        try:
            raw = base64.b64decode(payload, validate=True)
        except (binascii.Error, ValueError):
            return None
        return raw if raw and len(raw) <= 1_000_000 else None
    from pathlib import Path

    path = Path(text)
    if not path.is_file() or path.suffix.lower() not in IMAGE_TYPES:
        return None
    try:
        if path.stat().st_size > 1_000_000:
            return None
        return path.read_bytes()
    except OSError:
        return None


def _style_range(sheet, start_row, end_row, start_column, end_column, font, fill, alignment, border=THIN):
    for row in range(start_row, end_row + 1):
        for column in range(start_column, end_column + 1):
            cell = sheet.cell(row, column)
            cell.font = font
            cell.fill = fill
            cell.alignment = alignment
            cell.border = border


def _rows_per_page(top_margin, bottom_margin) -> int:
    """How many student rows fit under the repeated header on one A4 page."""
    content_height = A4_HEIGHT_PT - (top_margin + bottom_margin) * 72
    return max(1, int((content_height - HEADER_HEIGHT_PT) // DATA_ROW_PT))


def build_class_list(
    *,
    school_name: str,
    logo: bytes | None,
    class_name: str,
    stream_name: str,
    academic_year: str,
    teacher_name: str | None,
    students: list[tuple[str, str]],
) -> bytes:
    """Return the xlsx bytes. The file is not written anywhere."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Class List"
    margins = PageMargins(left=0.4, right=0.4, top=0.4, bottom=0.45, header=0.16, footer=0.16)
    sheet.page_margins = margins
    sheet.page_setup.orientation = "portrait"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.scale = 100
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.print_options.horizontalCentered = True
    sheet.print_options.gridLines = False
    sheet.freeze_panes = "A4"
    sheet.print_title_rows = "1:3"
    sheet.sheet_view.showGridLines = False
    sheet.sheet_format.defaultRowHeight = DATA_ROW_PT
    sheet.page_setup.pageOrder = "downThenOver"

    # Widths sum to the A4 content area so the sheet does not grow a blank second column.
    for column, width in {"A": 6, "B": 24, "C": 20, "D": 18, "E": 16}.items():
        sheet.column_dimensions[column].width = width

    sheet.row_dimensions[1].height = 36
    sheet.row_dimensions[2].height = 22
    sheet.row_dimensions[3].height = 22

    school_font = Font(name="Arial", size=20, bold=True, color=NAVY)
    title_font = Font(name="Arial", size=14, bold=True, color=TITLE)
    year_font = Font(name="Arial", size=10, color=MUTED)
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=11, color="1C2833")
    note_font = Font(name="Arial", size=10, color="1C2833")
    left = Alignment(horizontal="left", vertical="center")
    center = Alignment(horizontal="center", vertical="center")
    right = Alignment(horizontal="right", vertical="center")
    logo_fill = PatternFill("solid", fgColor=LOGO_FILL)
    header_fill = PatternFill("solid", fgColor=NAVY)
    clear = PatternFill(fill_type=None)

    sheet.merge_cells("A1:C1")
    sheet.merge_cells("D1:E1")
    sheet["A1"].value = (school_name or "").strip()
    _style_range(sheet, 1, 1, 1, 3, school_font, clear, left, border=Border())
    _style_range(sheet, 1, 1, 4, 5, Font(name="Arial", size=10), logo_fill, center, border=Border())
    if logo:
        try:
            image = XLImage(BytesIO(logo))
            image.width = 72
            image.height = 40
            sheet.add_image(image, "D1")
        except (OSError, ValueError, TypeError):
            pass

    sheet.merge_cells("A2:C2")
    sheet.merge_cells("D2:E2")
    sheet["A2"].value = f"CLASS LIST — {(class_name or '').strip()} {(stream_name or '').strip()}".strip()
    sheet["D2"].value = f"Academic Year: {year_label(academic_year)}"
    _style_range(sheet, 2, 2, 1, 3, title_font, clear, left, border=Border())
    _style_range(sheet, 2, 2, 4, 5, year_font, clear, right, border=Border())

    sheet.merge_cells("B3:D3")
    sheet["A3"].value = "S/N"
    sheet["B3"].value = "STUDENT FULL NAME"
    sheet["E3"].value = "GENDER"
    _style_range(sheet, 3, 3, 1, 5, header_font, header_fill, center)

    first_student_row = 4
    for index, (full_name, gender) in enumerate(students):
        row = first_student_row + index
        sheet.row_dimensions[row].height = DATA_ROW_PT
        fill = PatternFill("solid", fgColor=ZEBRA[index % 2])
        sheet.merge_cells(start_row=row, start_column=2, end_row=row, end_column=4)
        sheet.cell(row, 1).value = index + 1
        sheet.cell(row, 2).value = full_name
        sheet.cell(row, 5).value = gender
        _style_range(sheet, row, row, 1, 1, body_font, fill, center)
        _style_range(sheet, row, row, 2, 4, body_font, fill, left)
        _style_range(sheet, row, row, 5, 5, body_font, fill, center)

    last_student_row = first_student_row + len(students) - 1 if students else 3
    footer_row = last_student_row + 1
    signature_row = footer_row + 1
    sheet.row_dimensions[footer_row].height = 20
    sheet.row_dimensions[signature_row].height = 26

    capacity = _rows_per_page(margins.top, margins.bottom)
    if students:
        used_on_last_page = len(students) % capacity
        space_left = (capacity - used_on_last_page) * DATA_ROW_PT if used_on_last_page else capacity * DATA_ROW_PT
        if used_on_last_page and space_left < FOOTER_HEIGHT_PT:
            sheet.row_breaks.append(Break(id=last_student_row, man=True))

    teacher = (teacher_name or "").strip() or "________________________"
    sheet.merge_cells(start_row=footer_row, start_column=1, end_row=footer_row, end_column=5)
    sheet.cell(
        footer_row,
        1,
        f"Total Students: {len(students)}  |  Class Teacher: {teacher}  |  Date: ______________",
    )
    _style_range(sheet, footer_row, footer_row, 1, 5, note_font, clear, left, border=Border())

    sheet.merge_cells(start_row=signature_row, start_column=1, end_row=signature_row, end_column=3)
    sheet.merge_cells(start_row=signature_row, start_column=4, end_row=signature_row, end_column=5)
    sheet.cell(signature_row, 1, "Class Teacher Signature: ____________________")
    sheet.cell(signature_row, 4, "Principal / Admin Signature: ____________________")
    _style_range(sheet, signature_row, signature_row, 1, 5, note_font, clear, left, border=Border())

    sheet.print_area = f"A1:E{signature_row}"
    sheet.oddFooter.right.text = "Page &P of &N"
    sheet.oddFooter.right.font = "Arial"
    sheet.oddFooter.right.size = 8

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
