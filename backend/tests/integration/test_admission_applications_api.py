"""Admission applications: review workflow, single conversion, public form."""

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token

BASE = "/api/v1/admission/applications"
NAME = "Acceptance Applicant"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


@pytest.fixture
def env():
    engine = _engine()
    with engine.begin() as conn:
        found = conn.execute(text(
            """
            SELECT s.id AS school_id, s.code, u.id AS admin_id, t.id AS teacher_id, c.id AS class_id, sa.academic_year
            FROM schools s
            JOIN users u ON u.school_id = s.id AND u.role IN ('SCHOOL_ADMIN', 'PRINCIPAL') AND u.status = 'ACTIVE'
            JOIN users t ON t.school_id = s.id AND t.role = 'TEACHER' AND t.status = 'ACTIVE'
            JOIN stream_assignments sa ON sa.school_id = s.id
            JOIN classes c ON c.id = sa.class_id
            JOIN streams st ON st.id = sa.stream_id
            WHERE s.status = 'ACTIVE' AND s.code IS NOT NULL
              AND (SELECT count(*) FROM enrollments e WHERE e.stream_id = sa.stream_id AND e.class_id = sa.class_id
                   AND e.academic_year = sa.academic_year AND e.status = 'ACTIVE') < st.capacity - 1
            ORDER BY s.id, u.id LIMIT 1
            """
        )).mappings().first()
        if found is None:
            pytest.skip("needs an active school with a code, an admin, a teacher and a stream with room")
        found = dict(found)
    yield {**found, "engine": engine}
    with engine.begin() as conn:
        students = [r[0] for r in conn.execute(
            text("SELECT converted_student_id FROM admission_applications WHERE applicant_name LIKE :n AND converted_student_id IS NOT NULL"),
            {"n": f"{NAME}%"},
        )]
        conn.execute(text("DELETE FROM admission_applications WHERE applicant_name LIKE :n"), {"n": f"{NAME}%"})
        for sid in students:
            user_id = conn.execute(text("SELECT user_id FROM students WHERE id = :s"), {"s": sid}).scalar()
            for table in ("admission_documents", "invoices", "enrollments", "student_profiles", "parent_links"):
                conn.execute(text(f"DELETE FROM {table} WHERE student_id = :s"), {"s": sid})
            conn.execute(text("DELETE FROM students WHERE id = :s"), {"s": sid})
            if user_id:
                conn.execute(text("DELETE FROM user_roles WHERE membership_id IN (SELECT id FROM institution_memberships WHERE user_id = :u)"), {"u": user_id})
                conn.execute(text("DELETE FROM institution_memberships WHERE user_id = :u"), {"u": user_id})
                conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": user_id})
    engine.dispose()


def _headers(user_id, role, school_id):
    return {"Authorization": "Bearer " + create_access_token(
        {"sub": str(user_id), "role": role, "school_id": school_id, "user_type": "TENANT"})}


def test_application_workflow_and_single_conversion(client, env, no_real_emails):
    admin = _headers(env["admin_id"], "SCHOOL_ADMIN", env["school_id"])
    teacher = _headers(env["teacher_id"], "TEACHER", env["school_id"])
    body = {"academic_year": env["academic_year"], "applicant_name": NAME, "class_id": env["class_id"],
            "gender": "F", "guardian_name": "Acceptance Guardian", "guardian_email": "eyamberigobert2017+applicant@gmail.com",
            "guardian_relationship": "MOTHER"}

    assert client.post(BASE, headers=teacher, json=body).status_code == 403
    created = client.post(BASE, headers=admin, json=body)
    assert created.status_code == 201, created.text
    app = created.json()
    assert app["status"] == "SUBMITTED" and app["reference"].startswith(f"APP-{env['academic_year'][:4]}-")
    assert app["converted_student_id"] is None

    url = f"{BASE}/{app['id']}"
    assert client.post(f"{url}/convert", headers=admin, json={}).status_code == 409          # not approved
    assert client.post(f"{url}/transition", headers=admin, json={"status": "APPROVED"}).status_code == 409  # must be reviewed
    assert client.post(f"{url}/transition", headers=admin, json={"status": "UNDER_REVIEW"}).status_code == 200
    assert client.post(f"{url}/transition", headers=admin, json={"status": "AWAITING_DOCUMENTS"}).status_code == 422  # reason needed
    assert client.post(f"{url}/transition", headers=admin, json={"status": "AWAITING_DOCUMENTS", "comment": "Birth certificate"}).status_code == 200
    up = client.post(f"{url}/documents", headers=admin, data={"document_type": "BIRTH_CERTIFICATE"},
                     files={"file": ("birth.pdf", b"%PDF-1.4 test", "application/pdf")})
    assert up.status_code == 201, up.text
    assert client.post(f"{url}/transition", headers=admin, json={"status": "UNDER_REVIEW"}).status_code == 200
    assert client.post(f"{url}/transition", headers=admin, json={"status": "APPROVED"}).status_code == 200

    first = client.post(f"{url}/convert", headers=admin, json={})
    assert first.status_code == 200, first.text
    second = client.post(f"{url}/convert", headers=admin, json={})
    assert second.status_code == 200 and second.json()["already_converted"] is True
    assert second.json()["student_id"] == first.json()["student_id"]

    detail = client.get(url, headers=admin).json()
    assert detail["status"] == "CONVERTED"
    assert [e["to"] for e in detail["events"]] == ["SUBMITTED", "UNDER_REVIEW", "AWAITING_DOCUMENTS", "UNDER_REVIEW", "APPROVED", "CONVERTED"]
    with env["engine"].connect() as conn:
        invoices = conn.execute(text("SELECT count(*) FROM invoices WHERE student_id = :s"), {"s": first.json()["student_id"]}).scalar()
        docs = conn.execute(text("SELECT count(*) FROM admission_documents WHERE student_id = :s"), {"s": first.json()["student_id"]}).scalar()
    assert invoices == 1 and docs == 1


def test_public_form(client, env, no_real_emails):
    code = env["code"]
    form = client.get(f"/api/v1/public/{code}/application-form")
    assert form.status_code == 200 and form.json()["classes"]
    body = {"academic_year": env["academic_year"], "applicant_name": f"{NAME} Public", "class_id": env["class_id"],
            "guardian_phone": "677000000"}
    assert client.post(f"/api/v1/public/{code}/applications", json={**body, "website": "spam"}).status_code == 422
    assert client.post(f"/api/v1/public/{code}/applications", json={**body, "guardian_phone": None}).status_code == 422
    ok = client.post(f"/api/v1/public/{code}/applications", json=body)
    assert ok.status_code == 201, ok.text
    assert ok.json()["reference"].startswith("APP-") and set(ok.json()) == {"reference", "status", "school"}
    assert client.get("/api/v1/public/NO-SUCH-CODE/application-form").status_code == 404
