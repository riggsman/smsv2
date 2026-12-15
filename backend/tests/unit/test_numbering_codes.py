"""Admission number shapes and code generation (no database)."""

from datetime import date
from itertools import islice

from app.db.models.academic_calendar import year_code_for
from app.modules.numbering import codes


def test_secondary_and_primary_numbers():
    assert codes.compose("TS", "26", 1) == "TS260001"
    assert codes.compose("TS", "26", 1, branch="K") == "TSK260001"


def test_university_numbers():
    assert codes.compose("TS", "26", 1, unit="ENG") == "TS26ENG0001"
    assert codes.compose("TS", "26", 1, branch="K", unit="ENG") == "TSK26ENG0001"
    assert codes.compose("TS", "26", 1, branch="B", unit="ENG") == "TSB26ENG0001"


def test_serial_widens_after_9999():
    assert codes.compose("TS", "26", 9999) == "TS269999"
    assert codes.compose("TS", "26", 10000) == "TS2610000"


def test_institution_letters_come_from_the_code_then_the_name():
    assert codes.institution_letters("TS-0005", "Test School") == "TS"
    assert codes.institution_letters("LBD-0012", "Anything") == "LBD"
    assert codes.institution_letters(None, "Lycée Bilingue de Douala") == "LBD"
    assert codes.institution_letters("", "") == "SCH"


def test_institution_code_candidates_stay_letters_and_short():
    first = list(islice(codes.institution_code_candidates("TS"), 4))
    assert first == ["TS", "TSA", "TSB", "TSC"]
    for candidate in islice(codes.institution_code_candidates("ABCDE"), 200):
        assert candidate.isalpha() and len(candidate) <= codes.INSTITUTION_CODE_MAX


def test_branch_codes_start_with_the_first_letter():
    assert next(codes.branch_code_candidates("Kumba")) == "K"
    assert list(islice(codes.branch_code_candidates("Bamenda"), 2)) == ["B", "BA"]
    assert next(codes.branch_code_candidates("Campus de Buea")) == "B"
    for candidate in islice(codes.branch_code_candidates("Limbe"), 100):
        assert candidate.isalpha() and len(candidate) <= codes.BRANCH_CODE_MAX


def test_unit_codes_for_custom_names():
    assert next(codes.unit_code_candidates("Engineering")) == "ENG"
    assert next(codes.unit_code_candidates("School of Health Sciences")) == "HSE"
    assert next(codes.unit_code_candidates("Faculty of Arts Letters Music")) == "ALM"
    candidates = list(islice(codes.unit_code_candidates("Engineering"), 5))
    assert len(set(candidates)) == 5


def test_system_list_codes_are_unique_letters():
    unit_codes = [code for code, _ in codes.SYSTEM_UNITS]
    assert len(unit_codes) == len(set(unit_codes))
    assert {"ENG", "MKT", "GEN"} <= set(unit_codes)
    assert all(code.isalpha() and code.isupper() for code in unit_codes)


def test_year_codes():
    assert codes.year_code_from("2026-2027") == "26"
    assert codes.year_code_from("bad") is None
    assert year_code_for("2026-2027") == "26"
    assert codes.academic_year_on(date(2026, 9, 1)) == "2026-2027"
    assert codes.academic_year_on(date(2027, 3, 1)) == "2026-2027"


def test_clean_code_rejects_digits_and_long_values():
    assert codes.clean_code(" ts ", 6) == "TS"
    assert codes.clean_code("TS1", 6) is None
    assert codes.clean_code("ABCDEFG", 6) is None


def test_university_type_detection():
    assert codes.is_university("HIGHER_EDUCATION")
    assert codes.is_university("university")
    assert not codes.is_university("SECONDARY")
    assert not codes.is_university(None)
