"""Grade entry is restricted to assigned teachers.

Administrators and principals may view records and manage approvals, but cannot
enter, change or submit marks. Requires a running database; creates and removes
its own temporary institution.
"""

import time
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.identity import Student, Teacher, User
from app.db.models.teachers import TeacherAssignment

YEAR = "2097-2098"
PW = "TestPass1234"


@pytest.fixture
def seeded(client):
    """Register an institution and seed a class, stream, subject, student and teacher."""
    ts = int(time.time() * 1000)
    name = f"Grade Entry School {ts}"
    teacher_email = f"grade.teacher.{ts}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "school_name": name,
            "section": "EN",
            "city": "Buea",
            "institution_type_code": "SECONDARY",
            "admin_name": "Grade Admin",
            "admin_phone": f"+2377{ts % 100000000:08d}",
            "admin_email": f"grade.entry.{ts}@example.com",
            "password": PW,
            "language": "EN",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    admin_headers = {"Authorization": f"Bearer {body['access_token']}"}
    school_id = body["user"]["school_id"]

    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with Session(engine) as db:
        student_user = User(
            school_id=school_id, user_type="TENANT", role="STUDENT", name="Grade Student",
            phone=f"+2376{ts % 100000000:08d}1", password_hash="x", language="EN", status="ACTIVE",
        )
        teacher_user = User(
            school_id=school_id, user_type="TENANT", role="TEACHER", name="Grade Teacher",
            phone=f"+2376{ts % 100000000:08d}2", email=teacher_email,
            password_hash=hash_password(PW), language="EN", status="ACTIVE",
        )
        db.add_all([student_user, teacher_user])
        db.flush()
        student = Student(school_id=school_id, user_id=student_user.id, name="Grade Student")
        teacher = Teacher(school_id=school_id, user_id=teacher_user.id, status="ACTIVE")
        klass = Class(school_id=school_id, section="EN", level="SECONDARY", name="Form 1")
        stream = Stream(school_id=school_id, name="A")
        subject = Subject(school_id=school_id, name="Maths")
        db.add_all([student, teacher, klass, stream, subject])
        db.flush()
        data = {
            "school_id": school_id,
            "student_id": student.id,
            "teacher_id": teacher.id,
            "class_id": klass.id,
            "stream_id": stream.id,
            "subject_id": subject.id,
        }
        db.commit()

    teacher_login = client.post(
        "/api/v1/auth/login",
        json={"identifier": teacher_email, "password": PW},
    )
    assert teacher_login.status_code == 200, teacher_login.text
    teacher_headers = {"Authorization": f"Bearer {teacher_login.json()['access_token']}"}

    yield {"admin": admin_headers, "teacher": teacher_headers, **data}

    with engine.begin() as conn:
        conn.execute(text("DELETE FROM audit_logs WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM term_locks WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM grade_history WHERE grade_id IN (SELECT id FROM grades WHERE school_id = :s)"), {"s": school_id})
        conn.execute(text("DELETE FROM grades WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM assessments WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM teacher_assignments WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM subjects WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM streams WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM classes WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM teachers WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM students WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM institution_memberships WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM users WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM notification_logs WHERE school_id IN (SELECT id FROM schools WHERE id = :s)"), {"s": school_id})
        conn.execute(text("DELETE FROM subscription_reminder_logs WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM tenant_subscriptions WHERE school_id = :s"), {"s": school_id})
        conn.execute(text("DELETE FROM schools WHERE id = :s"), {"s": school_id})
    engine.dispose()


def _create_assessment(client, seeded):
    response = client.post(
        "/api/v1/academics/assessments",
        headers=seeded["admin"],
        json={
            "academic_year": YEAR,
            "class_id": seeded["class_id"],
            "stream_id": seeded["stream_id"],
            "subject_id": seeded["subject_id"],
            "term": 1,
            "type": "EXAM",
            "date": datetime.now(timezone.utc).isoformat(),
            "max_mark": 20,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _assign_teacher(seeded):
    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with Session(engine) as db:
        db.add(TeacherAssignment(
            school_id=seeded["school_id"],
            academic_year=YEAR,
            teacher_id=seeded["teacher_id"],
            subject_id=seeded["subject_id"],
            class_id=seeded["class_id"],
            stream_id=seeded["stream_id"],
        ))
        db.commit()
    engine.dispose()


def _grade_payload(seeded, assessment_id, mark=14):
    return {"assessment_id": assessment_id, "student_id": seeded["student_id"], "mark": mark, "max_mark": 20}


def test_admin_cannot_enter_grade(client, seeded):
    assessment_id = _create_assessment(client, seeded)
    _assign_teacher(seeded)
    response = client.post(
        "/api/v1/academics/grades",
        headers=seeded["admin"],
        json=_grade_payload(seeded, assessment_id),
    )
    assert response.status_code == 403, response.text
    assert "Only teachers" in response.json()["error"]["message"]


def test_admin_cannot_change_or_submit_grades(client, seeded):
    assessment_id = _create_assessment(client, seeded)
    _assign_teacher(seeded)
    created = client.post(
        "/api/v1/academics/grades",
        headers=seeded["teacher"],
        json=_grade_payload(seeded, assessment_id),
    )
    assert created.status_code == 201, created.text
    grade_id = created.json()["id"]

    patched = client.patch(
        f"/api/v1/academics/grades/{grade_id}",
        headers=seeded["admin"],
        json={"mark": 18},
    )
    assert patched.status_code == 403, patched.text

    submitted = client.post(
        "/api/v1/academics/grades/submit",
        headers=seeded["admin"],
        json={
            "academic_year": YEAR,
            "term": 1,
            "class_id": seeded["class_id"],
            "stream_id": seeded["stream_id"],
            "subject_id": seeded["subject_id"],
        },
    )
    assert submitted.status_code == 403, submitted.text


def test_teacher_grade_is_attributed_to_self(client, seeded):
    assessment_id = _create_assessment(client, seeded)
    _assign_teacher(seeded)
    response = client.post(
        "/api/v1/academics/grades",
        headers=seeded["teacher"],
        json=_grade_payload(seeded, assessment_id),
    )
    assert response.status_code == 201, response.text
    assert response.json()["teacher_id"] == seeded["teacher_id"]


def test_teacher_grade_without_assignment_is_rejected(client, seeded):
    assessment_id = _create_assessment(client, seeded)
    response = client.post(
        "/api/v1/academics/grades",
        headers=seeded["teacher"],
        json=_grade_payload(seeded, assessment_id),
    )
    assert response.status_code == 403, response.text
    assert "Not assigned" in response.json()["error"]["message"]


def test_locked_term_blocks_grade_entry_until_unlocked(client, seeded):
    assessment_id = _create_assessment(client, seeded)
    _assign_teacher(seeded)
    lock_payload = {
        "term": 1,
        "academic_year": YEAR,
        "class_id": seeded["class_id"],
        "stream_id": seeded["stream_id"],
        "subject_id": seeded["subject_id"],
    }

    assert client.post("/api/v1/academics/terms/lock", headers=seeded["admin"], json=lock_payload).status_code == 200
    assert client.post(
        "/api/v1/academics/grades",
        headers=seeded["teacher"],
        json=_grade_payload(seeded, assessment_id, 12),
    ).status_code == 423
    assert client.post("/api/v1/academics/terms/unlock", headers=seeded["admin"], json=lock_payload).status_code == 200
    assert client.post(
        "/api/v1/academics/grades",
        headers=seeded["teacher"],
        json=_grade_payload(seeded, assessment_id, 12),
    ).status_code == 201


def test_academic_actions_are_audited_by_year(client, seeded):
    assessment_id = _create_assessment(client, seeded)
    _assign_teacher(seeded)
    lock_payload = {
        "term": 1,
        "academic_year": YEAR,
        "class_id": seeded["class_id"],
        "stream_id": seeded["stream_id"],
        "subject_id": seeded["subject_id"],
    }
    assert client.post("/api/v1/academics/terms/lock", headers=seeded["admin"], json=lock_payload).status_code == 200
    assert client.post("/api/v1/academics/terms/unlock", headers=seeded["admin"], json=lock_payload).status_code == 200
    response = client.post(
        "/api/v1/academics/grades",
        headers=seeded["teacher"],
        json=_grade_payload(seeded, assessment_id, 9),
    )
    assert response.status_code == 201, response.text
    grade_id = response.json()["id"]
    patched = client.patch(
        f"/api/v1/academics/grades/{grade_id}",
        headers=seeded["teacher"],
        json={"mark": 11},
    )
    assert patched.status_code == 200, patched.text

    logs = client.get("/api/v1/audit/logs", headers=seeded["admin"], params={"academic_year": YEAR})
    assert logs.status_code == 200, logs.text
    actions = {entry["action"] for entry in logs.json()}
    assert {"TERM_LOCK", "TERM_UNLOCK", "GRADE_CREATE", "GRADE_CHANGE"} <= actions, actions
    assert all(entry["academic_year"] == YEAR for entry in logs.json())
