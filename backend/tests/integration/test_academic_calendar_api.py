"""API tests for academic calendar platform and institution endpoints.

Requires a running database and platform admin credentials in the
environment variables PLATFORM_TEST_EMAIL and PLATFORM_TEST_PASSWORD.
Tests are skipped when these are not set.
"""

import os
import time

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings

PLATFORM_EMAIL = os.environ.get("PLATFORM_TEST_EMAIL")
PLATFORM_PASSWORD = os.environ.get("PLATFORM_TEST_PASSWORD")
YEAR = "2099-2100"

pytestmark = pytest.mark.skipif(
    not (PLATFORM_EMAIL and PLATFORM_PASSWORD),
    reason="PLATFORM_TEST_EMAIL and PLATFORM_TEST_PASSWORD must be set",
)


def _payload(**overrides):
    values = {
        "academic_year_start_date": "2099-09-01",
        "academic_year_end_date": "2100-06-30",
        "term_1_start_date": "2099-09-01",
        "term_1_end_date": "2099-12-20",
        "term_2_start_date": "2100-01-05",
        "term_2_end_date": "2100-03-31",
        "term_3_start_date": "2100-04-10",
        "term_3_end_date": "2100-06-30",
        "semester_1_start_date": "2099-09-01",
        "semester_1_end_date": "2100-01-31",
        "semester_2_start_date": "2100-02-01",
        "semester_2_end_date": "2100-06-30",
    }
    values.update(overrides)
    return values


@pytest.fixture
def platform_headers(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"identifier": PLATFORM_EMAIL, "password": PLATFORM_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def institution_school():
    """Register a temporary higher-education institution; remove it afterwards."""
    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    ts = int(time.time() * 1000)
    email = f"calendar.api.{ts}@example.com"
    yield {"email": email, "name": f"Calendar API School {ts}", "ts": ts}
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM academic_calendars WHERE academic_year = :y AND school_id IN (SELECT id FROM schools WHERE name = :n)"), {"y": YEAR, "n": f"Calendar API School {ts}"})
        conn.execute(text("DELETE FROM audit_logs WHERE school_id IN (SELECT id FROM schools WHERE name = :n)"), {"n": f"Calendar API School {ts}"})
        conn.execute(text("DELETE FROM promotion_results WHERE school_id IN (SELECT id FROM schools WHERE name = :n)"), {"n": f"Calendar API School {ts}"})
        conn.execute(text("DELETE FROM institution_memberships WHERE school_id IN (SELECT id FROM schools WHERE name = :n)"), {"n": f"Calendar API School {ts}"})
        conn.execute(text("DELETE FROM users WHERE school_id IN (SELECT id FROM schools WHERE name = :n)"), {"n": f"Calendar API School {ts}"})
        conn.execute(text("DELETE FROM notification_logs WHERE school_id IN (SELECT id FROM schools WHERE name = :n)"), {"n": f"Calendar API School {ts}"})
        conn.execute(text("DELETE FROM schools WHERE name = :n"), {"n": f"Calendar API School {ts}"})
        conn.execute(text("DELETE FROM authorization_audit_logs WHERE entity_type = 'academic_calendar' AND entity_id = :y"), {"y": YEAR})
    engine.dispose()


@pytest.fixture
def institution_headers(client, institution_school):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "school_name": institution_school["name"],
            "section": "EN",
            "city": "Buea",
            "institution_type_code": "HIGHER_EDUCATION",
            "admin_name": "Calendar API Admin",
            "admin_phone": f"+2376{institution_school['ts'] % 100000000:08d}",
            "admin_email": institution_school["email"],
            "password": "TestPass1234",
            "language": "EN",
        },
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def platform_calendar(client, platform_headers):
    response = client.put(
        f"/api/v1/platform/academic-calendars/{YEAR}",
        headers=platform_headers,
        json=_payload(),
    )
    assert response.status_code == 200, response.text
    yield
    client.delete(f"/api/v1/platform/academic-calendars/{YEAR}", headers=platform_headers)


class TestPlatformCalendarApi:
    def test_upsert_and_read(self, client, platform_headers, platform_calendar):
        response = client.get(
            f"/api/v1/platform/academic-calendars/{YEAR}", headers=platform_headers
        )
        assert response.status_code == 200
        assert response.json()["academic_year"] == YEAR
        assert response.json()["semester_2_end_date"] == "2100-06-30"

    def test_rejects_overlapping_terms(self, client, platform_headers):
        response = client.put(
            f"/api/v1/platform/academic-calendars/{YEAR}",
            headers=platform_headers,
            json=_payload(term_2_start_date="2099-12-01"),
        )
        assert response.status_code == 422

    def test_rejects_year_end_before_start(self, client, platform_headers):
        response = client.put(
            f"/api/v1/platform/academic-calendars/{YEAR}",
            headers=platform_headers,
            json=_payload(academic_year_end_date="2099-08-31"),
        )
        assert response.status_code == 422

    def test_delete_then_not_found(self, client, platform_headers, platform_calendar):
        response = client.delete(
            f"/api/v1/platform/academic-calendars/{YEAR}", headers=platform_headers
        )
        assert response.status_code == 204
        response = client.get(
            f"/api/v1/platform/academic-calendars/{YEAR}", headers=platform_headers
        )
        assert response.status_code == 404

    def test_tenant_cannot_access_platform_endpoints(
        self, client, institution_headers
    ):
        response = client.get(
            "/api/v1/platform/academic-calendars", headers=institution_headers
        )
        assert response.status_code == 403


class TestInstitutionCalendarApi:
    def test_inherits_platform_default(
        self, client, institution_headers, platform_calendar
    ):
        response = client.get(
            f"/api/v1/institution/academic-calendars/{YEAR}",
            headers=institution_headers,
        )
        assert response.status_code == 200
        body = response.json()
        assert body["period_type"] == "SEMESTER"
        assert body["source"] == "PLATFORM"
        assert body["has_override"] is False
        assert body["effective"]["term_1_start_date"] == "2099-09-01"

    def test_override_takes_precedence_then_reset_restores_inheritance(
        self, client, institution_headers, platform_calendar
    ):
        response = client.put(
            f"/api/v1/institution/academic-calendars/{YEAR}",
            headers=institution_headers,
            json=_payload(academic_year_end_date="2100-07-01"),
        )
        assert response.status_code == 200

        body = client.get(
            f"/api/v1/institution/academic-calendars/{YEAR}",
            headers=institution_headers,
        ).json()
        assert body["source"] == "INSTITUTION"
        assert body["has_override"] is True
        assert body["effective"]["academic_year_end_date"] == "2100-07-01"
        assert body["platform"]["academic_year_end_date"] == "2100-06-30"

        response = client.delete(
            f"/api/v1/institution/academic-calendars/{YEAR}",
            headers=institution_headers,
        )
        assert response.status_code == 204

        body = client.get(
            f"/api/v1/institution/academic-calendars/{YEAR}",
            headers=institution_headers,
        ).json()
        assert body["source"] == "PLATFORM"
        assert body["has_override"] is False

    def test_invalid_override_is_rejected(
        self, client, institution_headers, platform_calendar
    ):
        response = client.put(
            f"/api/v1/institution/academic-calendars/{YEAR}",
            headers=institution_headers,
            json=_payload(term_1_start_date="2099-08-01"),
        )
        assert response.status_code == 422

    def test_list_includes_platform_year(
        self, client, institution_headers, platform_calendar
    ):
        response = client.get(
            "/api/v1/institution/academic-calendars", headers=institution_headers
        )
        assert response.status_code == 200
        years = [item["academic_year"] for item in response.json()["items"]]
        assert YEAR in years


class TestReportCardPeriodApi:
    GENERATE_URL = "/api/v1/academics/report-cards/generate"

    def test_generation_blocked_without_calendar(self, client, institution_headers):
        response = client.post(
            self.GENERATE_URL,
            headers=institution_headers,
            json={"academic_year": YEAR, "term": 1},
        )
        assert response.status_code == 409, response.text
        assert "No academic calendar" in response.json()["error"]["message"]

    def test_higher_education_uses_semester_dates(
        self, client, institution_headers, platform_calendar
    ):
        response = client.post(
            self.GENERATE_URL,
            headers=institution_headers,
            json={"academic_year": YEAR, "term": 2},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["period_type"] == "SEMESTER"
        assert body["period_start_date"] == "2100-02-01"
        assert body["period_end_date"] == "2100-06-30"

    def test_term_outside_period_type_is_rejected(
        self, client, institution_headers, platform_calendar
    ):
        response = client.post(
            self.GENERATE_URL,
            headers=institution_headers,
            json={"academic_year": YEAR, "term": 3},
        )
        assert response.status_code == 409, response.text
        assert "between 1 and 2" in response.json()["error"]["message"]


class TestCashPaymentPurposeApi:
    URL = "/api/v1/fees/payments/cash"

    def test_invalid_purpose_is_rejected(self, client, institution_headers):
        response = client.post(
            self.URL,
            headers=institution_headers,
            json={
                "invoice_id": 1,
                "amount": 100,
                "method": "CASH",
                "purpose": "NOT_A_PURPOSE",
                "received_at": "2026-11-15",
            },
        )
        assert response.status_code == 422, response.text

    def test_non_bursar_is_forbidden(self, client, institution_headers):
        response = client.post(
            self.URL,
            headers=institution_headers,
            json={
                "invoice_id": 1,
                "amount": 100,
                "method": "CASH",
                "purpose": "UNIFORM",
                "received_at": "2026-11-15",
            },
        )
        assert response.status_code == 403, response.text


class TestTranscriptApi:
    def test_unknown_student_transcript_is_404(self, client, institution_headers):
        response = client.get(
            "/api/v1/academics/transcripts/999999999", headers=institution_headers
        )
        assert response.status_code == 404, response.text

    def test_unknown_student_result_slip_is_404(self, client, institution_headers):
        response = client.get(
            "/api/v1/academics/result-slips/999999999",
            headers=institution_headers,
            params={"academic_year": YEAR, "term": 1},
        )
        assert response.status_code == 404, response.text

    def test_result_slip_requires_year_and_valid_term(self, client, institution_headers):
        response = client.get(
            "/api/v1/academics/result-slips/1", headers=institution_headers
        )
        assert response.status_code == 422, response.text
        response = client.get(
            "/api/v1/academics/result-slips/1",
            headers=institution_headers,
            params={"academic_year": YEAR, "term": 4},
        )
        assert response.status_code == 422, response.text


class TestPromotionCalendarRule:
    URL = "/api/v1/promotion/run"

    def test_promotion_blocked_without_calendar(self, client, institution_headers):
        response = client.post(
            self.URL,
            headers=institution_headers,
            json={"year_from": "2095-2096", "year_to": "2096-2097"},
        )
        assert response.status_code == 409, response.text
        assert "No academic calendar" in response.json()["error"]["message"]

    def test_promotion_blocked_before_year_ends(
        self, client, institution_headers, platform_calendar
    ):
        response = client.post(
            self.URL,
            headers=institution_headers,
            json={"year_from": YEAR, "year_to": "2100-2101"},
        )
        assert response.status_code == 409, response.text
        assert "after the academic year ends" in response.json()["error"]["message"]

    def test_promotion_allowed_after_year_ends(
        self, client, institution_headers, platform_headers
    ):
        past_year = "2001-2002"
        payload = _payload(
            academic_year_start_date="2001-09-01",
            academic_year_end_date="2002-06-30",
            term_1_start_date="2001-09-01",
            term_1_end_date="2001-12-20",
            term_2_start_date="2002-01-05",
            term_2_end_date="2002-03-31",
            term_3_start_date="2002-04-10",
            term_3_end_date="2002-06-30",
            semester_1_start_date="2001-09-01",
            semester_1_end_date="2002-01-31",
            semester_2_start_date="2002-02-01",
            semester_2_end_date="2002-06-30",
        )
        response = client.put(
            f"/api/v1/platform/academic-calendars/{past_year}",
            headers=platform_headers,
            json=payload,
        )
        assert response.status_code == 200, response.text
        try:
            response = client.post(
                self.URL,
                headers=institution_headers,
                json={"year_from": past_year, "year_to": "2002-2003"},
            )
            assert response.status_code == 200, response.text
        finally:
            client.delete(
                f"/api/v1/platform/academic-calendars/{past_year}", headers=platform_headers
            )
