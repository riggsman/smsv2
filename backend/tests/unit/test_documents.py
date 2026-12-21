"""Document renderers, verification tokens and the in-memory rule."""

import os
from datetime import date

import pytest

from app.modules.documents.common import Branding, fmt_money, ordinal
from app.modules.documents.renderers.admission_letter import render_admission_letter
from app.modules.documents.renderers.certificate import KINDS, default_wording, render_certificate
from app.modules.documents.renderers.finance import render_invoice, render_receipt
from app.modules.documents.renderers.report_card import render_report_card, render_report_cards
from app.modules.documents.renderers.transcript import render_transcript
from app.modules.documents import verification as v

STUDENT = {
    "name": "Ngwa Emmanuel Tabi",
    "registration_number": "GBHS/24/0012",
    "dob": date(2010, 4, 3),
    "birth_place": "Bamenda",
    "gender": "M",
    "class_name": "Form 3",
    "stream_name": "A",
    "status": "ACTIVE",
}


def branding(lang="EN"):
    return Branding(name="Test High School", code="THS-0001", motto="Work", city="Buea", language=lang,
                    principal_name="Jane Doe", principal_title="Principal")


def report_card(university=False):
    subjects = [
        {"name": "Mathematics", "code": "MTH", "coefficient": 4, "credits": 3, "average": 15.0, "weighted": 60.0,
         "grade": "A", "grade_point": 4.0, "remark": "Very good"},
        {"name": "History", "code": "HIS", "coefficient": 2, "credits": 2, "average": 9.0, "weighted": 18.0,
         "grade": "D", "grade_point": 1.0, "remark": "Weak"},
    ]
    return {"student": STUDENT, "academic_year": "2026-2027", "term": 1, "period_type": "TERM",
            "subjects": subjects, "coefficient_total": 6, "weighted_total": 78.0, "average": 13.0,
            "average_remark": "Good", "rank": 2, "total_students": 30, "overall_remark": "",
            "attendance": {"present": 40, "absent": 1, "late": 0, "excused": 0}, "grading_keys": [],
            "university": university, "gpa": 2.8, "credits_registered": 5, "credits_earned": 5}


@pytest.fixture
def empty_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.mark.parametrize("lang", ["EN", "FR"])
def test_every_document_renders_in_memory(lang, empty_cwd):
    b = branding(lang)
    qr = v.verify_url("THS-0001", v.make_token(v.REPORT_CARD, 1, 9))
    outputs = []
    for level in ("PRIMARY", "SECONDARY", "UNIVERSITY"):
        outputs.append(render_admission_letter(b, {"student_name": STUDENT["name"], "institution": b.name,
                                                   "academic_year": "2026-2027", "admission_number": "X1",
                                                   "class_name": "Form 3", "level": level, "reference": "AL-1"}, qr))
    for kind in KINDS:
        outputs.append(render_certificate(b, {"kind": kind, "student_name": STUDENT["name"], "institution": b.name,
                                              "class_name": "Form 3", "academic_year": "2026-2027",
                                              "number": "ACH-1"}, qr))
    outputs.append(render_report_card(b, report_card(), qr))
    outputs.append(render_report_card(b, report_card(university=True), qr))
    outputs.append(render_report_cards(b, [(report_card(), qr, ""), (report_card(), qr, "")]))
    period = {"term": 1, "period_type": "TERM", "average": 13.0, "gpa": None, "subjects": [
        {"subject_id": 1, "subject_name": "Mathematics", "subject_code": "MTH", "credits": 3, "coefficient": 4,
         "average": 15.0, "assessments_count": 2}]}
    years = [{"academic_year": "2026-2027", "average": 13.0, "periods": [period]}]
    outputs.append(render_transcript(b, {"student": STUDENT, "years": years, "university": False}, qr))
    outputs.append(render_transcript(b, {"student": STUDENT, "years": years, "university": True}, qr))
    outputs.append(render_transcript(b, {"student": STUDENT, "years": [], "university": False}, qr))
    outputs.append(render_invoice(b, {"number": "INV-1", "student": STUDENT, "academic_year": "2026-2027",
                                      "issued_on": date.today(), "total": 100000, "paid": 0, "balance": 100000,
                                      "status": "UNPAID", "payments": []}, qr))
    outputs.append(render_receipt(b, {"number": "REC-1", "student": STUDENT, "academic_year": "2026-2027",
                                      "paid_on": date.today(), "amount": 50000, "method": "CASH",
                                      "purpose": "TUITION"}, qr))
    for pdf in outputs:
        assert pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF")
    assert os.listdir(empty_cwd) == []  # nothing written to disk


def test_token_round_trip_and_tamper():
    token = v.make_token(v.CERTIFICATE, 7, 42, k="ACH", n="ACH-000042-20261214")
    payload = v.read_token(token)
    assert payload["t"] == v.CERTIFICATE and payload["s"] == 7 and payload["r"] == 42
    body, signature = token.split(".")
    forged = v._b64(v._unb64(body).replace(b'"s":7', b'"s":8')) + "." + signature
    assert v.read_token(forged) is None
    assert v.read_token("garbage") is None


def test_verify_url_puts_tenant_code_in_path():
    url = v.verify_url("THS-0001", "abc.def")
    assert url.endswith("/THS-0001/verify/abc.def")


def test_certificate_wording_per_kind():
    titles = {default_wording(kind, "EN", {})["subtitle"] for kind in KINDS}
    assert len(titles) == len(KINDS)
    assert default_wording("CONDUCT", "FR", {})["subtitle"] == "DE BONNE CONDUITE"


def test_formatting_helpers():
    # Amounts are whole francs (CFA has no cents).
    assert fmt_money(150000) == "150 000 XAF"
    assert fmt_money(-10000) == "-10 000 XAF"
    assert ordinal(1, "EN") == "1st" and ordinal(12, "EN") == "12th" and ordinal(1, "FR") == "1er"


def test_document_language_follows_user_preference():
    from app.modules.documents.router import _language

    assert _language({"language": "EN"}) == "EN"
    assert _language({"language": "fr"}) == "FR"
    assert _language({"language": "FR"}, "EN") == "EN"  # explicit choice wins
    assert _language({}) is None  # falls back to the school's language


def test_admission_letter_wording_switches_language():
    data = {"student_name": "Amina Ndi", "institution": "Test School", "academic_year": "2026-2027",
            "admission_number": "REG-1", "class_name": "Upper Sixth", "level": "SECONDARY", "reference": "AL-1"}
    from app.modules.documents.renderers.admission_letter import _wording

    assert _wording("SECONDARY", "EN", data)[0] == "ADMISSION OFFER"
    assert _wording("SECONDARY", "FR", data)[0] == "OFFRE D'ADMISSION"
