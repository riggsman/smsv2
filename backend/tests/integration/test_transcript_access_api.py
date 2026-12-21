"""Transcript and result slip: rank, remark, PDF output and role-based access.

Requires a running database and PLATFORM_TEST_EMAIL / PLATFORM_TEST_PASSWORD
(calendar is set through the platform API). Creates and removes its own data.
"""

import os
import time
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.academics import Assessment, Grade, RemarkRule
from app.db.models.enrollment import Enrollment
from app.db.models.identity import Parent, ParentLink, Student, Teacher, User

PLATFORM_EMAIL = os.environ.get("PLATFORM_TEST_EMAIL")
PLATFORM_PASSWORD = os.environ.get("PLATFORM_TEST_PASSWORD")
YEAR = "2094-2095"
PASSWORD = "StudentPass123"

pytestmark = pytest.mark.skipif(
    not (PLATFORM_EMAIL and PLATFORM_PASSWORD),
    reason="PLATFORM_TEST_EMAIL and PLATFORM_TEST_PASSWORD must be set",
)


def _calendar():
    return {
        "academic_year_start_date": "2094-09-01",
        "academic_year_end_date": "2095-06-30",
        "term_1_start_date": "2094-09-01",
        "term_1_end_date": "2094-12-20",
        "term_2_start_date": "2095-01-05",
        "term_2_end_date": "2095-03-31",
        "term_3_start_date": "2095-04-10",
        "term_3_end_date": "2095-06-30",
        "semester_1_start_date": "2094-09-01",
        "semester_1_end_date": "2095-01-31",
        "semester_2_start_date": "2095-02-01",
        "semester_2_end_date": "2095-06-30",
    }


@pytest.fixture
def world(client):
    ts = int(time.time() * 1000)
    name = f"Transcript Access School {ts}"
    platform = client.post(
        "/api/v1/auth/login",
        json={"identifier": PLATFORM_EMAIL, "password": PLATFORM_PASSWORD},
    ).json()["access_token"]
    platform_headers = {"Authorization": f"Bearer {platform}"}
    assert client.put(
        f"/api/v1/platform/academic-calendars/{YEAR}", headers=platform_headers, json=_calendar()
    ).status_code == 200

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "school_name": name,
            "section": "EN",
            "city": "Buea",
            "institution_type_code": "SECONDARY",
            "admin_name": "Access Admin",
            "admin_phone": f"+2377{ts % 100000000:08d}",
            "admin_email": f"access.admin.{ts}@example.com",
            "password": "TestPass1234",
            "language": "EN",
        },
    )
    assert reg.status_code == 201, reg.text
    school_id = reg.json()["user"]["school_id"]
    staff = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with Session(engine) as db:
        def make_user(role, label, email):
            user = User(
                school_id=school_id, user_type="TENANT", role=role, name=label,
                phone=f"+2376{ts % 100000000:08d}{len(label)}{role[:1]}",
                email=email, password_hash=hash_password(PASSWORD), language="EN", status="ACTIVE",
            )
            db.add(user)
            db.flush()
            return user

        user_a = make_user("STUDENT", "Student A", f"a.{ts}@example.com")
        user_b = make_user("STUDENT", "Student B", f"b.{ts}@example.com")
        user_parent = make_user("PARENT", "Parent", f"p.{ts}@example.com")
        user_teacher = make_user("TEACHER", "Teacher", f"t.{ts}@example.com")
        student_a = Student(school_id=school_id, user_id=user_a.id, name="Student A")
        student_b = Student(school_id=school_id, user_id=user_b.id, name="Student B")
        teacher = Teacher(school_id=school_id, user_id=user_teacher.id, status="ACTIVE")
        klass = Class(school_id=school_id, section="EN", level="SECONDARY", name="Form 1")
        stream = Stream(school_id=school_id, name="A")
        subject = Subject(school_id=school_id, name="Maths")
        db.add_all([student_a, student_b, teacher, klass, stream, subject])
        db.flush()
        parent = Parent(school_id=school_id, user_id=user_parent.id, name="Parent", phone="+237600000000")
        db.add(parent)
        db.flush()

        for student in (student_a, student_b):
            db.add(Enrollment(
                school_id=school_id, academic_year=YEAR, student_id=student.id,
                class_id=klass.id, stream_id=stream.id, status="ACTIVE",
            ))
        db.add(RemarkRule(
            school_id=school_id, level="SECONDARY", system="/20", min_mark=0, max_mark=20,
            grade="B", mention_fr="Bien", mention_en="Good",
            remark_fr="Travail sérieux", remark_en="Serious work", active=True,
        ))

        now = datetime.now(timezone.utc)
        assessment = Assessment(
            school_id=school_id, academic_year=YEAR, class_id=klass.id, stream_id=stream.id,
            subject_id=subject.id, term=1, type="EXAM", date=now, max_mark=20,
        )
        db.add(assessment)
        db.flush()
        db.add_all([
            Grade(school_id=school_id, student_id=student_a.id, assessment_id=assessment.id,
                  subject_id=subject.id, mark=16, max_mark=20, teacher_id=teacher.id),
            Grade(school_id=school_id, student_id=student_b.id, assessment_id=assessment.id,
                  subject_id=subject.id, mark=10, max_mark=20, teacher_id=teacher.id),
        ])
        db.add(ParentLink(
            school_id=school_id, parent_id=parent.id, student_id=student_a.id,
            relationship_type="FATHER", verified=True,
        ))
        db.commit()
        data = {
            "student_a": student_a.id,
            "student_b": student_b.id,
            "email_a": user_a.email,
            "email_parent": user_parent.email,
        }
    engine.dispose()

    yield {"staff": staff, "platform": platform_headers, **data}

    with engine.begin() as conn:
        for table in ("parent_links", "parents", "remark_rules", "grades", "assessments",
                      "enrollments", "students", "teachers", "subjects", "streams", "classes",
                      "institution_memberships"):
            conn.execute(text(f"DELETE FROM {table} WHERE school_id IN (SELECT id FROM schools WHERE name = :n)"), {"n": name})
        # PDF downloads are recorded per user (download_events), which blocks deleting the users.
        conn.execute(text("DELETE FROM download_events WHERE school_id IN (SELECT id FROM schools WHERE name = :n)"), {"n": name})
        conn.execute(text("DELETE FROM users WHERE school_id IN (SELECT id FROM schools WHERE name = :n)"), {"n": name})
        conn.execute(text("DELETE FROM notification_logs WHERE school_id IN (SELECT id FROM schools WHERE name = :n)"), {"n": name})
        conn.execute(text("DELETE FROM schools WHERE name = :n"), {"n": name})
        conn.execute(text("DELETE FROM academic_calendars WHERE academic_year = :y"), {"y": YEAR})
        conn.execute(text("DELETE FROM authorization_audit_logs WHERE entity_type = 'academic_calendar' AND entity_id = :y"), {"y": YEAR})
    engine.dispose()


def _login(client, identifier):
    response = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _slip_url(student_id):
    return f"/api/v1/academics/result-slips/{student_id}"


def test_staff_slip_has_rank_and_remark(client, world):
    response = client.get(
        _slip_url(world["student_a"]), headers=world["staff"],
        params={"academic_year": YEAR, "term": 1},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["average"] == 16.0
    assert body["class_rank"] == 1
    assert body["total_students"] == 2
    assert body["remark"]["grade"] == "B"
    assert body["remark"]["mention_en"] == "Good"

    response = client.get(
        _slip_url(world["student_b"]), headers=world["staff"],
        params={"academic_year": YEAR, "term": 1},
    )
    assert response.json()["class_rank"] == 2


def test_student_sees_own_slip_only(client, world):
    headers = _login(client, world["email_a"])
    assert client.get(
        _slip_url(world["student_a"]), headers=headers, params={"academic_year": YEAR, "term": 1}
    ).status_code == 200
    assert client.get(
        _slip_url(world["student_b"]), headers=headers, params={"academic_year": YEAR, "term": 1}
    ).status_code == 403


def test_parent_sees_linked_child_only(client, world):
    headers = _login(client, world["email_parent"])
    assert client.get(
        f"/api/v1/academics/transcripts/{world['student_a']}", headers=headers
    ).status_code == 200
    assert client.get(
        f"/api/v1/academics/transcripts/{world['student_b']}", headers=headers
    ).status_code == 403


def test_pdf_endpoints_return_pdf(client, world):
    response = client.get(
        f"{_slip_url(world['student_a'])}/pdf", headers=world["staff"],
        params={"academic_year": YEAR, "term": 1},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")

    response = client.get(f"/api/v1/academics/transcripts/{world['student_a']}/pdf", headers=world["staff"])
    assert response.status_code == 200, response.text
    assert response.content.startswith(b"%PDF")
