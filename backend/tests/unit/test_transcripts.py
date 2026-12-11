"""Unit tests for transcript and result slip calculations (no database)."""

from datetime import date
from types import SimpleNamespace

from app.modules.transcripts.service import _mean, _period_dates, _subject_rows


def _row(subject_id, subject_name, mark, max_mark):
    grade = SimpleNamespace(mark=mark, max_mark=max_mark)
    assessment = SimpleNamespace()
    subject = SimpleNamespace(id=subject_id, name=subject_name)
    return grade, assessment, subject


def test_mean_rounds_to_two_decimals():
    assert _mean([10, 11, 12]) == 11.0
    assert _mean([10, 11]) == 10.5
    assert _mean([]) is None


def test_marks_are_normalised_to_twenty():
    rows = [
        _row(1, "Maths", 15, 20),  # 15/20 -> 15
        _row(1, "Maths", 50, 100),  # 50/100 -> 10
    ]
    subjects = _subject_rows(rows)
    assert subjects == [
        {"subject_id": 1, "subject_name": "Maths", "average": 12.5, "assessments_count": 2}
    ]


def test_subjects_are_sorted_by_name_and_counted_separately():
    rows = [
        _row(2, "Physics", 10, 20),
        _row(1, "Chemistry", 18, 20),
    ]
    subjects = _subject_rows(rows)
    assert [s["subject_name"] for s in subjects] == ["Chemistry", "Physics"]
    assert all(s["assessments_count"] == 1 for s in subjects)


def test_zero_max_mark_is_ignored_for_average():
    rows = [_row(1, "Art", 5, 0)]
    subjects = _subject_rows(rows)
    assert subjects[0]["average"] is None
    assert subjects[0]["assessments_count"] == 0


def test_period_dates_come_from_calendar():
    effective = SimpleNamespace(
        term_1_start_date=date(2026, 9, 1),
        term_1_end_date=date(2026, 12, 20),
    )
    assert _period_dates(effective, "TERM", 1) == (date(2026, 9, 1), date(2026, 12, 20))


def test_period_dates_are_none_when_calendar_missing():
    assert _period_dates(None, "TERM", 1) == (None, None)
