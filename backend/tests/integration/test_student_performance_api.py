"""Student performance dashboard: publishing gate, credit-weighted GPA, GPA withholding.

Requires a running database and PLATFORM_TEST_EMAIL / PLATFORM_TEST_PASSWORD
(the calendar is set through the platform API). Creates and removes its own data.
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
from app.db.models.attendance import UniversityCourseEnrollment
from app.db.models.enrollment import Enrollment
from app.db.models.identity import Student, Teacher, User

PLATFORM_EMAIL = os.environ.get("PLATFORM_TEST_EMAIL")
PLATFORM_PASSWORD = os.environ.get("PLATFORM_TEST_PASSWORD")
YEAR = "2093-2094"
PASSWORD = "StudentPerf123"

pytestmark = pytest.mark.skipif(
    not (PLATFORM_EMAIL and PLATFORM_PASSWORD),
    reason="PLATFORM_TEST_EMAIL and PLATFORM_TEST_PASSWORD must be set",
)


def _calendar():
    return {
        "academic_year_start_date": "2093-09-01",
        "academic_year_end_date": "2094-06-30",
        "term_1_start_date": "2093-09-01",
        "term_1_end_date": "2093-12-20",
        "term_2_start_date": "2094-01-05",
        "term_2_end_date": "2094-03-31",
        "term_3_start_date": "2094-04-10",
        "term_3_end_date": "2094-06-30",
        "semester_1_start_date": "2093-09-01",
        "semester_1_end_date": "2094-01-31",
        "semester_2_start_date": "2094-02-01",
        "semester_2_end_date": "2094-06-30",
    }


@pytest.fixture
def university(client):
    ts = int(time.time() * 1000)
    name = f"Performance University {ts}"
    platform = client.post(
        "/api/v1/auth/login", json={"identifier": PLATFORM_EMAIL, "password": PLATFORM_PASSWORD}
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
            "institution_type_code": "HIGHER_EDUCATION",
            "admin_name": "Perf Admin",
            "admin_phone": f"+2377{ts % 100000000:08d}",
            "admin_email": f"perf.admin.{ts}@example.com",
            "password": "TestPass1234",
            "language": "EN",
        },
    )
    assert reg.status_code == 201, reg.text
    school_id = reg.json()["user"]["school_id"]
    staff = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    student_email = f"perf.student.{ts}@example.com"

    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with Session(engine) as db:
        student_user = User(
            school_id=school_id, user_type="TENANT", role="STUDENT", name="Perf Student",
            phone=f"+2376{ts % 100000000:08d}1", email=student_email,
            password_hash=hash_password(PASSWORD), language="EN", status="ACTIVE",
        )
        teacher_user = User(
            school_id=school_id, user_type="TENANT", role="TEACHER", name="Perf Teacher",
            phone=f"+2376{ts % 100000000:08d}2", email=f"perf.teacher.{ts}@example.com",
            password_hash=hash_password(PASSWORD), language="EN", status="ACTIVE",
        )
        db.add_all([student_user, teacher_user])
        db.flush()
        student = Student(school_id=school_id, user_id=student_user.id, name="Perf Student")
        teacher = Teacher(school_id=school_id, user_id=teacher_user.id, status="ACTIVE")
        klass = Class(school_id=school_id, section="EN", level="UNIVERSITY", name="Year 2")
        stream = Stream(school_id=school_id, name="A")
        maths = Subject(school_id=school_id, name="Mathematics", code="MTH201", credits=3)
        physics = Subject(school_id=school_id, name="Physics", code="PHY201", credits=2)
        db.add_all([student, teacher, klass, stream, maths, physics])
        db.flush()

        db.add(Enrollment(
            school_id=school_id, academic_year=YEAR, student_id=student.id,
            class_id=klass.id, stream_id=stream.id, status="ACTIVE",
        ))
        for code in ("MTH201", "PHY201"):
            db.add(UniversityCourseEnrollment(
                school_id=school_id, student_id=student.id, course_id=code,
                academic_year=YEAR, term=1, status="ACTIVE",
            ))
        db.add_all([
            RemarkRule(school_id=school_id, level="UNIVERSITY", system="GPA", min_mark=0, max_mark=49.99,
                       grade="F", grade_point=0.0, active=True),
            RemarkRule(school_id=school_id, level="UNIVERSITY", system="GPA", min_mark=50, max_mark=69.99,
                       grade="C", grade_point=2.0, active=True),
            RemarkRule(school_id=school_id, level="UNIVERSITY", system="GPA", min_mark=70, max_mark=100,
                       grade="A", grade_point=3.5, active=True),
        ])

        now = datetime.now(timezone.utc)
        for subject, marks in ((maths, (16, 18)), (physics, (9, 12))):
            ca = Assessment(school_id=school_id, academic_year=YEAR, class_id=klass.id, stream_id=stream.id,
                            subject_id=subject.id, term=1, type="CA", date=now, max_mark=20)
            exam = Assessment(school_id=school_id, academic_year=YEAR, class_id=klass.id, stream_id=stream.id,
                              subject_id=subject.id, term=1, type="EXAM", date=now, max_mark=20)
            db.add_all([ca, exam])
            db.flush()
            db.add_all([
                Grade(school_id=school_id, student_id=student.id, assessment_id=ca.id,
                      subject_id=subject.id, mark=marks[0], max_mark=20, teacher_id=teacher.id,
                      approval_status="APPROVED"),
                Grade(school_id=school_id, student_id=student.id, assessment_id=exam.id,
                      subject_id=subject.id, mark=marks[1], max_mark=20, teacher_id=teacher.id,
                      approval_status="APPROVED"),
            ])
        db.commit()
        data = {"student_id": student.id, "class_id": klass.id, "stream_id": stream.id,
                "school_id": school_id, "student_email": student_email}
    engine.dispose()

    yield {"staff": staff, "platform": platform_headers, **data}

    with engine.begin() as conn:
        for stmt in [
            "DELETE FROM audit_logs WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM grade_history WHERE grade_id IN (SELECT g.id FROM grades g JOIN schools s ON g.school_id = s.id WHERE s.name = :n)",
            "DELETE FROM grades WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM assessments WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM remark_rules WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM university_course_enrollments WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM enrollments WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM students WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM teachers WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM subjects WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM streams WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM classes WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM academic_calendars WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM institution_memberships WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM users WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM notification_logs WHERE school_id IN (SELECT id FROM schools WHERE name = :n)",
            "DELETE FROM schools WHERE name = :n",
            "DELETE FROM academic_calendars WHERE school_id IS NULL AND academic_year = :y",
            "DELETE FROM authorization_audit_logs WHERE entity_type = 'academic_calendar' AND entity_id = :y",
        ]:
            conn.execute(text(stmt), {"n": name, "y": YEAR})
    engine.dispose()


def _student_headers(client, email):
    response = client.post("/api/v1/auth/login", json={"identifier": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_unpublished_marks_are_hidden_from_student(client, university):
    headers = _student_headers(client, university["student_email"])
    response = client.get("/api/v1/academics/me/performance", headers=headers)
    assert response.status_code == 404, response.text


def test_publish_context_uses_institution_period_type(client, university):
    response = client.get("/api/v1/academics/results/publish-context", headers=university["staff"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["academic_year"] == YEAR
    assert body["period_type"] == "SEMESTER"
    assert [period["value"] for period in body["periods"]] == [1, 2]
    assert body["term"] in (1, 2)


def test_publish_without_stream_publishes_whole_class(client, university):
    response = client.post(
        "/api/v1/academics/assessments/publish-bulk",
        headers=university["staff"],
        json={"term": 1, "class_id": university["class_id"]},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["published"] == 4
    assert body["academic_year"] == YEAR
    assert body["term"] == 1
    assert body["stream_id"] is None
    assert body["subject_id"] is None


def test_publish_then_credit_weighted_gpa(client, university):
    staff = university["staff"]
    response = client.post(
        "/api/v1/academics/assessments/publish-bulk",
        headers=staff,
        json={"academic_year": YEAR, "term": 1, "class_id": university["class_id"], "stream_id": university["stream_id"]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["published"] == 4

    headers = _student_headers(client, university["student_email"])
    response = client.get("/api/v1/academics/me/performance", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["summary"]["mode"] == "UNIVERSITY"
    assert body["summary"]["gpa_status"] == "OK"
    # Maths 34/40 = 85% -> 3.5 (3 credits); Physics 21/40 = 52.5% -> 2.0 (2 credits)
    assert body["summary"]["gpa"] == 2.9, body["summary"]
    assert body["summary"]["credits_registered"] == 5
    assert body["summary"]["credits_earned"] == 5
    by_code = {c["code"]: c for c in body["courses"]}
    assert by_code["MTH201"]["total_percent"] == 85.0
    assert by_code["PHY201"]["grade_point"] == 2.0
    assert {c["label"] for c in by_code["MTH201"]["components"]} == {"CA1", "Exam"}


def test_gpa_is_withheld_without_grading_scale(client, university):
    publish = client.post(
        "/api/v1/academics/assessments/publish-bulk",
        headers=university["staff"],
        json={"academic_year": YEAR, "term": 1, "class_id": university["class_id"], "stream_id": university["stream_id"]},
    )
    assert publish.status_code == 200, publish.text
    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM remark_rules WHERE school_id = :s"), {"s": university["school_id"]})
    engine.dispose()

    headers = _student_headers(client, university["student_email"])
    response = client.get("/api/v1/academics/me/performance", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["summary"]["gpa"] is None
    assert body["summary"]["gpa_status"] == "GRADING_SCALE_NOT_CONFIGURED"
    assert body["summary"]["graded_courses"] == 2
