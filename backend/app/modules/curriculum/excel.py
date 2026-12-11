from io import BytesIO
from typing import Optional

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from app.db.models.curriculum import GceCourse, GceSeries, GceSeriesCourse
from app.modules.curriculum.rules import is_compatible_series_course

COURSE_HEADERS = [
    "board_code",
    "exam_level",
    "name",
    "category",
    "is_compulsory",
    "has_practical",
    "active",
]
SERIES_HEADERS = [
    "code",
    "label",
    "track",
    "exam_level",
    "source",
    "legacy",
    "active",
]
RELATIONSHIP_HEADERS = [
    "series_code",
    "course_code",
    "requirement_type",
    "choice_group",
]
OFFERING_HEADERS = [
    "course_code",
    "class_name",
    "stream_name",
    "academic_year",
    "semester",
    "offering_code",
    "capacity",
    "status",
]
UNIVERSITY_COURSE_HEADERS = [
    "course_code",
    "course_title",
    "department",
    "level",
    "semester",
    "credits",
    "credit_hours",
    "course_type",
    "status",
]
STANDARD_UNIVERSITY_COURSES = [
    ("ENG101", "Academic English", "General Studies", "L1", "1", 3, 3, "GENERAL", "ACTIVE"),
    ("MAT101", "Basic Mathematics", "Mathematics", "L1", "1", 3, 3, "CORE", "ACTIVE"),
    ("CSC101", "Introduction to Computing", "Computer Science", "L1", "1", 3, 4, "CORE", "ACTIVE"),
    ("PHY101", "General Physics", "Physical Sciences", "L1", "1", 3, 4, "CORE", "ACTIVE"),
    ("CHM101", "General Chemistry", "Physical Sciences", "L1", "2", 3, 4, "CORE", "ACTIVE"),
    ("BIO101", "General Biology", "Life Sciences", "L1", "2", 3, 4, "CORE", "ACTIVE"),
    ("ECO101", "Principles of Economics", "Economics", "L1", "2", 3, 3, "CORE", "ACTIVE"),
    ("ACC101", "Financial Accounting", "Accounting", "L1", "2", 3, 3, "CORE", "ACTIVE"),
    ("BUS101", "Introduction to Business", "Business", "L1", "2", 3, 3, "GENERAL", "ACTIVE"),
    ("STA101", "Descriptive Statistics", "Statistics", "L2", "1", 3, 3, "CORE", "ACTIVE"),
    ("LAW101", "Introduction to Law", "Law", "L2", "1", 3, 3, "GENERAL", "ACTIVE"),
    ("HIS101", "World History", "Humanities", "L2", "2", 2, 2, "ELECTIVE", "ACTIVE"),
]


def _style_header(ws, headers: list[str], widths: list[int]) -> None:
    ws.append(headers)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width


def _add_list_validation(ws, column: str, values: list[str]) -> None:
    validation = DataValidation(type="list", formula1=f'"{",".join(values)}"', allow_blank=False)
    validation.error = "Choose one of the listed values"
    validation.errorTitle = "Invalid value"
    ws.add_data_validation(validation)
    validation.add(f"{column}2:{column}5000")


def _bool_text(value: bool) -> str:
    return "YES" if value else "NO"


def build_gce_template(
    courses: list[GceCourse],
    series: list[GceSeries],
    relationships: list[GceSeriesCourse],
    offerings: list[dict] | None = None,
) -> bytes:
    workbook = Workbook()
    readme = workbook.active
    readme.title = "README"
    readme.column_dimensions["A"].width = 110
    instructions = [
        "Cameroon GCE Board course import template",
        "",
        "1. Fill the Courses, Series, and SeriesCourses sheets. Do not rename sheets or columns.",
        "2. board_code must match the GCE Board code. Excel may store codes like 0505 as 505; the importer restores the leading zero.",
        "3. SeriesCourses.series_code references Series.code and SeriesCourses.course_code references Courses.board_code.",
        "4. Use YES or NO for is_compulsory, has_practical, active, and legacy.",
        "5. CORE subjects are required for the series. ALTERNATIVE subjects need the same choice_group to form one choice.",
        "6. CourseOfferings applies to Secondary 2nd Cycle A-Level courses. class_name and stream_name must match the institution's existing classes and streams.",
        "7. Repeated course, series, relationship, and offering rows are skipped automatically.",
        "8. Further Mathematics (0775) is valid only for S6 and S8; incompatible series-course rows are skipped.",
        "9. Upload this workbook from Academic Structure > Subjects > Upload completed template.",
    ]
    for row_number, value in enumerate(instructions, start=1):
        cell = readme.cell(row=row_number, column=1, value=value)
        if row_number == 1:
            cell.font = Font(bold=True, size=14)

    course_sheet = workbook.create_sheet("Courses")
    _style_header(course_sheet, COURSE_HEADERS, [14, 14, 42, 16, 16, 16, 10])
    for course in courses:
        course_sheet.append(
            [
                course.board_code,
                course.exam_level,
                course.name,
                course.category,
                _bool_text(course.is_compulsory),
                _bool_text(course.has_practical),
                _bool_text(course.active),
            ]
        )
    _add_list_validation(course_sheet, "B", ["O_LEVEL", "A_LEVEL"])
    _add_list_validation(course_sheet, "D", ["COMPULSORY", "ARTS", "SCIENCE", "NEUTRAL"])
    _add_list_validation(course_sheet, "E", ["YES", "NO"])
    _add_list_validation(course_sheet, "F", ["YES", "NO"])
    _add_list_validation(course_sheet, "G", ["YES", "NO"])

    series_sheet = workbook.create_sheet("Series")
    _style_header(series_sheet, SERIES_HEADERS, [12, 60, 14, 14, 24, 10, 10])
    for item in series:
        series_sheet.append(
            [
                item.code,
                item.label,
                item.track,
                item.exam_level,
                item.source,
                _bool_text(item.legacy),
                _bool_text(item.active),
            ]
        )
    _add_list_validation(series_sheet, "C", ["ARTS", "SCIENCE", "GENERAL"])
    _add_list_validation(series_sheet, "D", ["A_LEVEL"])
    _add_list_validation(series_sheet, "E", ["GCE_BOARD", "CAMEROON_SECONDARY"])
    _add_list_validation(series_sheet, "F", ["YES", "NO"])
    _add_list_validation(series_sheet, "G", ["YES", "NO"])

    relationship_sheet = workbook.create_sheet("SeriesCourses")
    _style_header(relationship_sheet, RELATIONSHIP_HEADERS, [16, 16, 20, 24])
    series_by_id = {item.id: item.code for item in series}
    course_by_id = {item.id: item.board_code for item in courses}
    for relationship in relationships:
        relationship_sheet.append(
            [
                series_by_id.get(relationship.series_id, ""),
                course_by_id.get(relationship.course_id, ""),
                relationship.requirement_type,
                relationship.choice_group or "",
            ]
        )
    _add_list_validation(relationship_sheet, "C", ["CORE", "ALTERNATIVE"])

    offering_sheet = workbook.create_sheet("CourseOfferings")
    _style_header(offering_sheet, OFFERING_HEADERS, [14, 16, 16, 16, 12, 18, 12, 12])
    for item in offerings or []:
        offering_sheet.append(
            [
                item.get("course_code", ""),
                item.get("class_name", ""),
                item.get("stream_name", ""),
                item.get("academic_year", ""),
                item.get("semester", ""),
                item.get("offering_code", ""),
                item.get("capacity", 30),
                item.get("status", "DRAFT"),
            ]
        )
    _add_list_validation(offering_sheet, "E", ["1", "2", "SEMESTER_1", "SEMESTER_2", "TERM_1", "TERM_2", "TERM_3"])
    _add_list_validation(offering_sheet, "H", ["DRAFT", "PUBLISHED", "ACTIVE", "COMPLETED", "CANCELLED"])

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def build_university_template() -> bytes:
    workbook = Workbook()
    readme = workbook.active
    readme.title = "README"
    readme.column_dimensions["A"].width = 110
    instructions = [
        "Standard university course structure template",
        "",
        "1. Fill only the Courses sheet. Do not rename the sheet or columns.",
        "2. course_code is unique within the institution. Repeated course_code rows are skipped automatically.",
        "3. credits and credit_hours must be between 0 and 12.",
        "4. course_type must be CORE, GENERAL, or ELECTIVE.",
        "5. Upload this workbook from Academic Structure > Subjects > Upload completed template.",
        "6. Course offerings remain managed separately and apply mainly to Secondary 2nd Cycle delivery.",
    ]
    for row_number, value in enumerate(instructions, start=1):
        cell = readme.cell(row=row_number, column=1, value=value)
        if row_number == 1:
            cell.font = Font(bold=True, size=14)

    course_sheet = workbook.create_sheet("Courses")
    _style_header(course_sheet, UNIVERSITY_COURSE_HEADERS, [16, 42, 24, 10, 12, 10, 14, 14, 12])
    for item in STANDARD_UNIVERSITY_COURSES:
        course_sheet.append(list(item))
    _add_list_validation(course_sheet, "D", ["L1", "L2", "L3", "L4", "L5"])
    _add_list_validation(course_sheet, "E", ["1", "2"])
    _add_list_validation(course_sheet, "H", ["CORE", "GENERAL", "ELECTIVE"])
    _add_list_validation(course_sheet, "I", ["ACTIVE", "INACTIVE"])

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _normalise_code(value, field: str, row: int) -> str:
    if value is None or str(value).strip() == "":
        raise ValueError(f"{field} is required on row {row}")
    text = str(value).strip()
    if text.isdigit() and field == "board_code" and len(text) < 4:
        text = text.zfill(4)
    return text.upper()


def _required_text(value, field: str, row: int) -> str:
    if value is None or str(value).strip() == "":
        raise ValueError(f"{field} is required on row {row}")
    return str(value).strip()


def _bool_value(value, field: str, row: int) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    text = str(value).strip().lower()
    if text in ("yes", "y", "true", "1", "active"):
        return True
    if text in ("", "no", "n", "false", "0", "inactive"):
        return False
    raise ValueError(f"{field} must be YES or NO on row {row}")


def _exam_level(value, row: int) -> str:
    text = _required_text(value, "exam_level", row).upper().replace("-", "_").replace(" ", "_")
    if text in ("O", "O_LEVEL", "ORDINARY", "ORDINARY_LEVEL"):
        return "O_LEVEL"
    if text in ("A", "A_LEVEL", "ADVANCED", "ADVANCED_LEVEL"):
        return "A_LEVEL"
    raise ValueError(f"exam_level must be O_LEVEL or A_LEVEL on row {row}")


def _sheet_rows(worksheet, headers: list[str], sheet_name: str) -> list[dict]:
    rows = list(worksheet.iter_rows(values_only=True))
    if not rows:
        raise ValueError(f"{sheet_name} sheet is empty")
    actual_headers = [str(value).strip() if value is not None else "" for value in rows[0]]
    if actual_headers[: len(headers)] != headers:
        raise ValueError(f"{sheet_name} headers must be: {', '.join(headers)}")

    result = []
    for row_number, values in enumerate(rows[1:], start=2):
        if all(value is None or str(value).strip() == "" for value in values):
            continue
        padded = list(values) + [None] * (len(headers) - len(values))
        item = {header: padded[index] for index, header in enumerate(headers)}
        item["_row"] = row_number
        result.append(item)
    return result


def _int_value(value, field: str, row: int, minimum: int = 0, maximum: int = 12) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a number on row {row}")
    if result < minimum or result > maximum:
        raise ValueError(f"{field} must be between {minimum} and {maximum} on row {row}")
    return result


def _optional_text(value) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _semester_value(value, row: int) -> str:
    text = _required_text(value, "semester", row).upper().replace(" ", "_")
    if text in ("1", "SEMESTER_1", "FIRST", "FIRST_SEMESTER"):
        return "1"
    if text in ("2", "SEMESTER_2", "SECOND", "SECOND_SEMESTER"):
        return "2"
    if text in ("TERM_1", "FIRST_TERM"):
        return "TERM_1"
    if text in ("TERM_2", "SECOND_TERM"):
        return "TERM_2"
    if text in ("TERM_3", "THIRD_TERM"):
        return "TERM_3"
    raise ValueError(f"semester must be 1, 2, or a supported term on row {row}")


def _offering_status(value, row: int) -> str:
    text = _required_text(value, "status", row).upper()
    if text not in ("DRAFT", "PUBLISHED", "ACTIVE", "COMPLETED", "CANCELLED"):
        raise ValueError(f"status must be DRAFT, PUBLISHED, ACTIVE, COMPLETED, or CANCELLED on row {row}")
    return text


def parse_gce_workbook(content: bytes) -> dict:
    workbook = load_workbook(BytesIO(content), data_only=True, read_only=True)
    required_sheets = {"Courses", "Series", "SeriesCourses"}
    missing_sheets = required_sheets.difference(workbook.sheetnames)
    if missing_sheets:
        raise ValueError(f"Missing sheets: {', '.join(sorted(missing_sheets))}")
    skipped_rows = 0

    course_rows = _sheet_rows(workbook["Courses"], COURSE_HEADERS, "Courses")
    series_rows = _sheet_rows(workbook["Series"], SERIES_HEADERS, "Series")
    relationship_rows = _sheet_rows(workbook["SeriesCourses"], RELATIONSHIP_HEADERS, "SeriesCourses")

    courses = []
    course_codes = set()
    course_level_by_code = {}
    for row in course_rows:
        row_number = row["_row"]
        board_code = _normalise_code(row["board_code"], "board_code", row_number)
        if board_code in course_codes:
            skipped_rows += 1
            continue
        course_codes.add(board_code)
        exam_level = _exam_level(row["exam_level"], row_number)
        course_level_by_code[board_code] = exam_level
        courses.append(
            {
                "board_code": board_code,
                "exam_level": exam_level,
                "name": _required_text(row["name"], "name", row_number),
                "category": _required_text(row["category"], "category", row_number).upper(),
                "is_compulsory": _bool_value(row["is_compulsory"], "is_compulsory", row_number),
                "has_practical": _bool_value(row["has_practical"], "has_practical", row_number),
                "active": _bool_value(row["active"], "active", row_number),
            }
        )

    series = []
    series_codes = set()
    for row in series_rows:
        row_number = row["_row"]
        code = _normalise_code(row["code"], "code", row_number)
        if code in series_codes:
            skipped_rows += 1
            continue
        series_codes.add(code)
        series.append(
            {
                "code": code,
                "label": _required_text(row["label"], "label", row_number),
                "track": _required_text(row["track"], "track", row_number).upper(),
                "exam_level": _exam_level(row["exam_level"], row_number),
                "source": _required_text(row["source"], "source", row_number).upper(),
                "legacy": _bool_value(row["legacy"], "legacy", row_number),
                "active": _bool_value(row["active"], "active", row_number),
            }
        )

    relationships = []
    relationship_keys = set()
    for row in relationship_rows:
        row_number = row["_row"]
        series_code = _normalise_code(row["series_code"], "series_code", row_number)
        course_code = _normalise_code(row["course_code"], "course_code", row_number)
        key = (series_code, course_code)
        if (
            series_code not in series_codes
            or course_code not in course_codes
            or key in relationship_keys
            or not is_compatible_series_course(
                series_code, course_code, course_level_by_code.get(course_code)
            )
        ):
            skipped_rows += 1
            continue
        relationship_keys.add(key)
        requirement_type = _required_text(row["requirement_type"], "requirement_type", row_number).upper()
        if requirement_type not in ("CORE", "ALTERNATIVE"):
            raise ValueError(f"requirement_type must be CORE or ALTERNATIVE on row {row_number}")
        choice_group = row["choice_group"]
        relationships.append(
            {
                "series_code": series_code,
                "course_code": course_code,
                "requirement_type": requirement_type,
                "choice_group": str(choice_group).strip().upper() if choice_group is not None and str(choice_group).strip() else None,
            }
        )

    offerings = []
    offering_keys = set()
    if "CourseOfferings" in workbook.sheetnames:
        for row in _sheet_rows(workbook["CourseOfferings"], OFFERING_HEADERS, "CourseOfferings"):
            row_number = row["_row"]
            course_code = _normalise_code(row["course_code"], "course_code", row_number)
            class_name = _required_text(row["class_name"], "class_name", row_number)
            stream_name = _required_text(row["stream_name"], "stream_name", row_number)
            academic_year = _required_text(row["academic_year"], "academic_year", row_number)
            semester = _semester_value(row["semester"], row_number)
            offering_code = _optional_text(row["offering_code"]) or f"{course_code}-{academic_year}-{semester}"
            key = (offering_code.upper(), course_code, class_name.lower(), stream_name.lower(), academic_year, semester)
            if course_code not in course_codes or key in offering_keys:
                skipped_rows += 1
                continue
            offering_keys.add(key)
            offerings.append(
                {
                    "course_code": course_code,
                    "class_name": class_name,
                    "stream_name": stream_name,
                    "academic_year": academic_year,
                    "semester": semester,
                    "offering_code": offering_code.upper(),
                    "capacity": _int_value(row["capacity"], "capacity", row_number, 1, 1000),
                    "status": _offering_status(row["status"], row_number),
                }
            )

    if not courses:
        raise ValueError("Courses sheet has no course rows")
    if not series:
        raise ValueError("Series sheet has no series rows")

    return {
        "courses": courses,
        "series": series,
        "relationships": relationships,
        "offerings": offerings,
        "skipped_rows": skipped_rows,
    }


def parse_university_workbook(content: bytes) -> dict:
    workbook = load_workbook(BytesIO(content), data_only=True, read_only=True)
    if "Courses" not in workbook.sheetnames:
        raise ValueError("Missing sheet: Courses")

    courses = []
    course_codes = set()
    skipped_rows = 0
    for row in _sheet_rows(workbook["Courses"], UNIVERSITY_COURSE_HEADERS, "Courses"):
        row_number = row["_row"]
        code = _normalise_code(row["course_code"], "course_code", row_number)
        if code in course_codes:
            skipped_rows += 1
            continue
        course_codes.add(code)
        course_type = _required_text(row["course_type"], "course_type", row_number).upper()
        if course_type not in ("CORE", "GENERAL", "ELECTIVE"):
            raise ValueError(f"course_type must be CORE, GENERAL, or ELECTIVE on row {row_number}")
        status = _required_text(row["status"], "status", row_number).upper()
        if status not in ("ACTIVE", "INACTIVE"):
            raise ValueError(f"status must be ACTIVE or INACTIVE on row {row_number}")
        courses.append(
            {
                "code": code,
                "title": _required_text(row["course_title"], "course_title", row_number),
                "department": _optional_text(row["department"]),
                "level": _required_text(row["level"], "level", row_number).upper(),
                "semester": _semester_value(row["semester"], row_number),
                "credits": _int_value(row["credits"], "credits", row_number),
                "credit_hours": _int_value(row["credit_hours"], "credit_hours", row_number),
                "course_type": course_type,
                "status": status,
            }
        )

    if not courses:
        raise ValueError("Courses sheet has no course rows")
    return {"courses": courses, "skipped_rows": skipped_rows}
