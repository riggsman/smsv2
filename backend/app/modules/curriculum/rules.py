FURTHER_MATHEMATICS_CODE = "0775"
FURTHER_MATHEMATICS_SERIES = {"S6", "S8"}

ARTS_SERIES = {"A1", "A2", "A3", "A4", "A5"}
SCIENCE_SERIES = {"S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "C", "D"}

ARTS_ONLY_COURSES = {"0725", "0735", "0745", "0746", "0750", "0760", "0790"}
SCIENCE_ONLY_COURSES = {"0710", "0715", "0755", "0775", "0780", "0795", "0796"}

ALLOWED_SERIES_BY_COURSE = {
    "0710": {"S2", "S3", "S4", "S7", "S8", "D"},
    "0725": {"A2", "A3", "A4"},
    "0735": {"A1", "A3", "A5"},
    "0745": {"A1"},
    "0746": {"A1"},
    "0750": {"A2", "A4"},
    "0755": {"S4"},
    "0760": {"A1", "A2", "A3", "A5"},
    "0765": {"A4", "S1", "S3", "S5", "S6", "S7", "S8", "C", "D"},
    "0770": {"A4", "S1", "S3", "S5", "S6", "S7", "S8", "C", "D"},
    "0775": FURTHER_MATHEMATICS_SERIES,
    "0780": {"S1", "S2", "S6", "S7", "S8", "C"},
    "0790": {"A5"},
    "0795": {"S5"},
    "0796": SCIENCE_SERIES,
}


def is_compatible_series_course(series_code: str, course_code: str, exam_level: str | None = None) -> bool:
    series = str(series_code).strip().upper()
    course = str(course_code).strip().upper()
    if exam_level and exam_level.upper() == "O_LEVEL":
        return False
    allowed = ALLOWED_SERIES_BY_COURSE.get(course)
    if allowed is not None:
        return series in allowed
    if course in ARTS_ONLY_COURSES:
        return series in ARTS_SERIES
    if course in SCIENCE_ONLY_COURSES:
        return series in SCIENCE_SERIES
    return True
