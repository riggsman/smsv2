"""Tests for academic calendar validation rules (no database required)."""

from datetime import date
from types import SimpleNamespace

import pytest

from app.modules.academic_calendar.service import (
    ReportPeriodError,
    normalize_academic_year,
    period_type_for,
    resolve_active_period,
    resolve_period_dates,
    validate_calendar_payload,
)
from app.schemas.academic_calendar import AcademicCalendarPayload


def _payload(**overrides) -> AcademicCalendarPayload:
    values = {
        "academic_year_start_date": date(2026, 9, 1),
        "academic_year_end_date": date(2027, 6, 30),
        "term_1_start_date": date(2026, 9, 1),
        "term_1_end_date": date(2026, 12, 20),
        "term_2_start_date": date(2027, 1, 5),
        "term_2_end_date": date(2027, 3, 31),
        "term_3_start_date": date(2027, 4, 10),
        "term_3_end_date": date(2027, 6, 30),
        "semester_1_start_date": date(2026, 9, 1),
        "semester_1_end_date": date(2027, 1, 31),
        "semester_2_start_date": date(2027, 2, 1),
        "semester_2_end_date": date(2027, 6, 30),
    }
    values.update(overrides)
    return AcademicCalendarPayload(**values)


class TestNormalizeAcademicYear:
    def test_accepts_consecutive_years(self):
        assert normalize_academic_year(" 2026-2027 ") == "2026-2027"

    @pytest.mark.parametrize("value", ["2026/2027", "2026-2028", "26-27", "2026"])
    def test_rejects_invalid_format_or_gap(self, value):
        with pytest.raises(ValueError):
            normalize_academic_year(value)


class TestPeriodType:
    @pytest.mark.parametrize("code", ["HIGHER_EDUCATION", "UNIVERSITY", "university"])
    def test_universities_use_semesters(self, code):
        assert period_type_for(code) == "SEMESTER"

    @pytest.mark.parametrize("code", ["PRIMARY", "SECONDARY", "TECHNICAL", None])
    def test_other_types_use_terms(self, code):
        assert period_type_for(code) == "TERM"


class TestValidateCalendarPayload:
    def test_valid_payload_passes(self):
        validate_calendar_payload(_payload(), "2026-2027")

    def test_year_end_must_follow_start(self):
        with pytest.raises(ValueError, match="end date must be after"):
            validate_calendar_payload(
                _payload(academic_year_end_date=date(2026, 8, 31)), "2026-2027"
            )

    def test_period_must_fall_inside_year(self):
        with pytest.raises(ValueError, match="inside the academic year"):
            validate_calendar_payload(
                _payload(term_1_start_date=date(2026, 8, 15)), "2026-2027"
            )

    def test_start_must_not_follow_end(self):
        with pytest.raises(ValueError, match="on or before"):
            validate_calendar_payload(
                _payload(term_1_end_date=date(2026, 8, 30),
                         term_1_start_date=date(2026, 9, 2)),
                "2026-2027",
            )

    def test_term_overlap_is_rejected(self):
        with pytest.raises(ValueError, match="must start after"):
            validate_calendar_payload(
                _payload(term_2_start_date=date(2026, 12, 1)), "2026-2027"
            )

    def test_period_requires_both_dates(self):
        with pytest.raises(ValueError, match="requires both"):
            validate_calendar_payload(
                _payload(semester_1_end_date=None), "2026-2027"
            )

    def test_term_2_requires_term_1(self):
        with pytest.raises(ValueError, match="requires Term 1"):
            validate_calendar_payload(
                _payload(term_1_start_date=None, term_1_end_date=None),
                "2026-2027",
            )

    def test_gaps_between_periods_are_allowed(self):
        validate_calendar_payload(
            _payload(term_2_start_date=date(2027, 1, 20)), "2026-2027"
        )

    def test_semesters_are_optional(self):
        validate_calendar_payload(
            _payload(
                semester_1_start_date=None,
                semester_1_end_date=None,
                semester_2_start_date=None,
                semester_2_end_date=None,
            ),
            "2026-2027",
        )


class TestResolvePeriodDates:
    def _effective(self):
        values = _payload().model_dump()
        return SimpleNamespace(**values)

    def test_term_uses_term_dates(self):
        assert resolve_period_dates(self._effective(), "TERM", 2) == (
            date(2027, 1, 5),
            date(2027, 3, 31),
        )

    def test_semester_uses_semester_dates(self):
        assert resolve_period_dates(self._effective(), "SEMESTER", 2) == (
            date(2027, 2, 1),
            date(2027, 6, 30),
        )

    def test_term_three_is_invalid_for_semester_institutions(self):
        with pytest.raises(ReportPeriodError, match="between 1 and 2"):
            resolve_period_dates(self._effective(), "SEMESTER", 3)

    def test_semester_three_is_invalid_for_term_institutions(self):
        with pytest.raises(ReportPeriodError, match="between 1 and 3"):
            resolve_period_dates(self._effective(), "TERM", 4)

    def test_missing_calendar_is_rejected(self):
        with pytest.raises(ReportPeriodError, match="No academic calendar"):
            resolve_period_dates(None, "TERM", 1)

    def test_unconfigured_period_is_rejected(self):
        effective = self._effective()
        effective.term_1_start_date = None
        effective.term_1_end_date = None
        with pytest.raises(ReportPeriodError, match="Term 1 dates are not configured"):
            resolve_period_dates(effective, "TERM", 1)


class TestResolveActivePeriod:
    @staticmethod
    def _item(period_type: str):
        effective = SimpleNamespace(
            academic_year_start_date=date(2026, 9, 1),
            academic_year_end_date=date(2027, 6, 30),
            term_1_start_date=date(2026, 9, 1),
            term_1_end_date=date(2026, 12, 20),
            term_2_start_date=date(2027, 1, 5),
            term_2_end_date=date(2027, 3, 31),
            term_3_start_date=date(2027, 4, 10),
            term_3_end_date=date(2027, 6, 30),
            semester_1_start_date=date(2026, 9, 1),
            semester_1_end_date=date(2027, 1, 31),
            semester_2_start_date=date(2027, 2, 1),
            semester_2_end_date=date(2027, 6, 30),
        )
        return SimpleNamespace(academic_year="2026-2027", period_type=period_type, effective=effective)

    def test_selects_current_term(self):
        result = resolve_active_period([self._item("TERM")], today=date(2027, 2, 1))
        assert result["academic_year"] == "2026-2027"
        assert result["term"] == 2
        assert result["period_label"] == "Term 2"
        assert result["is_active"] is True

    def test_selects_current_semester(self):
        result = resolve_active_period([self._item("SEMESTER")], today=date(2027, 2, 1))
        assert result["term"] == 2
        assert result["period_label"] == "Semester 2"
        assert [period["label"] for period in result["periods"]] == ["Semester 1", "Semester 2"]

    def test_uses_latest_calendar_when_today_is_outside_all_years(self):
        result = resolve_active_period([self._item("TERM")], today=date(2030, 1, 1))
        assert result["academic_year"] == "2026-2027"
        assert result["term"] == 3
        assert result["is_active"] is False
