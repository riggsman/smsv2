"""Unit tests for class rank, PDF output and remark selection helpers (no database)."""

from datetime import date

from app.modules.transcripts.pdf import render_result_slip_pdf, render_transcript_pdf
from app.modules.transcripts.service import rank_of


def test_rank_is_one_for_highest_average():
    averages = {1: 14.0, 2: 12.5, 3: 9.0}
    assert rank_of(averages, 1) == (1, 3)
    assert rank_of(averages, 3) == (3, 3)


def test_tied_students_share_a_rank():
    averages = {1: 12.0, 2: 12.0, 3: 9.0}
    assert rank_of(averages, 2) == (1, 3)


def test_students_without_average_are_not_ranked():
    averages = {1: 12.0, 2: None}
    assert rank_of(averages, 2) == (None, 1)


def test_result_slip_pdf_is_a_pdf_document():
    slip = {
        "student_id": 7,
        "student_name": "Test Student",
        "academic_year": "2026-2027",
        "period_type": "TERM",
        "term": 1,
        "period_start_date": date(2026, 9, 1),
        "period_end_date": date(2026, 12, 20),
        "average": 11.5,
        "class_rank": 2,
        "total_students": 30,
        "remark": {
            "grade": "B",
            "mention_fr": "Bien",
            "mention_en": "Good",
            "remark_fr": "Travail sérieux",
            "remark_en": "Serious work",
        },
        "subjects": [{"subject_id": 1, "subject_name": "Maths", "average": 11.5, "assessments_count": 2}],
    }
    pdf = render_result_slip_pdf(slip)
    assert pdf.startswith(b"%PDF")


def test_transcript_pdf_handles_empty_transcript():
    pdf = render_transcript_pdf({"student_id": 1, "student_name": "Empty", "years": []})
    assert pdf.startswith(b"%PDF")
