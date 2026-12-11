"""Grade approval workflow: teacher entry, submission, principal decision, publishing."""

import time
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.academics import Assessment, Grade
from app.db.models.enrollment import Enrollment
from app.db.models.identity import Student, Teacher, User
from app.db.models.teachers import TeacherAssignment

YEAR = "2095-2096"
PASSWORD = "ApprovalTest123"


@pytest.fixture
def school(client):
    ts = int(time.time() * 1000)
    name = f"Approval School {ts}"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "school_name": name,
            "section": "EN",
            "city": "Buea",
            "institution_type_code": "SECONDARY",
            "admin_name": "Approval Admin",
            "admin_phone": f"+2377{ts % 100000000:08d}",
            "admin_email": f"approval.admin.{ts}@example.com",
            "password": "TestPass1234",
            "language": "EN",
        },
    )
    assert reg.status_code == 201, reg.text
    body = reg.json()
    school_id = body["user"]["school_id"]
    admin_headers = {"Authorization": f"Bearer {body['access_token']}"}

    teacher_email = f"approval.teacher.{ts}@example.com"
    student_email = f"approval.student.{ts}@example.com"
    principal_email = f"approval.principal.{ts}@example.com"
    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with Session(engine) as db:
        teacher_user = User(school_id=school_id, user_type="TENANT", role="TEACHER", name="Approval Teacher",
                            phone=f"+2376{ts % 100000000:08d}1", email=teacher_email,
                            password_hash=hash_password(PASSWORD), language="EN", status="ACTIVE")
        student_user = User(school_id=school_id, user_type="TENANT", role="STUDENT", name="Approval Student",
                            phone=f"+2376{ts % 100000000:08d}2", email=student_email,
                            password_hash=hash_password(PASSWORD), language="EN", status="ACTIVE")
        principal_user = User(school_id=school_id, user_type="TENANT", role="PRINCIPAL", name="Approval Principal",
                              phone=f"+2376{ts % 100000000:08d}3", email=principal_email,
                              password_hash=hash_password(PASSWORD), language="EN", status="ACTIVE")
        db.add_all([teacher_user, student_user, principal_user])
        db.flush()
        teacher = Teacher(school_id=school_id, user_id=teacher_user.id, status="ACTIVE")
        student = Student(school_id=school_id, user_id=student_user.id, name="Approval Student")
        klass = Class(school_id=school_id, section="EN", level="SECONDARY", name="Form 4")
        stream = Stream(school_id=school_id, name="Science")
        subject = Subject(school_id=school_id, name="Mathematics", code="MTH4", credits=3)
        db.add_all([teacher, student, klass, stream, subject])
        db.flush()
        db.add(TeacherAssignment(school_id=school_id, academic_year=YEAR, teacher_id=teacher.id,
                                 subject_id=subject.id, class_id=klass.id, stream_id=stream.id))
        db.add(Enrollment(school_id=school_id, academic_year=YEAR, student_id=student.id,
                          class_id=klass.id, stream_id=stream.id, status="ACTIVE"))
        now = datetime.now(timezone.utc)
        assessments = []
        for seq in (1, 2):
            assessment = Assessment(school_id=school_id, academic_year=YEAR, class_id=klass.id,
                                    stream_id=stream.id, subject_id=subject.id, term=1,
                                    type="CA", sequence=seq, date=now, max_mark=20)
            db.add(assessment)
            assessments.append(assessment)
        db.commit()
        ids = {
            "assessment_ids": [a.id for a in assessments],
            "class_id": klass.id,
            "stream_id": stream.id,
            "subject_id": subject.id,
            "student_id": student.id,
        }
    engine.dispose()

    def login(identifier):
        response = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": PASSWORD})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    yield {
        "school_id": school_id,
        "name": name,
        "admin": admin_headers,
        "teacher": login(teacher_email),
        "student": login(student_email),
        "principal": login(principal_email),
        "student_email": student_email,
        **ids,
    }

    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with engine.begin() as conn:
        for stmt in [
            "DELETE FROM notification_logs WHERE school_id = :s",
            "DELETE FROM audit_logs WHERE school_id = :s",
            "DELETE FROM grade_history WHERE grade_id IN (SELECT id FROM grades WHERE school_id = :s)",
            "DELETE FROM grades WHERE school_id = :s",
            "DELETE FROM assessments WHERE school_id = :s",
            "DELETE FROM teacher_assignments WHERE school_id = :s",
            "DELETE FROM enrollments WHERE school_id = :s",
            "DELETE FROM students WHERE school_id = :s",
            "DELETE FROM teachers WHERE school_id = :s",
            "DELETE FROM subjects WHERE school_id = :s",
            "DELETE FROM streams WHERE school_id = :s",
            "DELETE FROM classes WHERE school_id = :s",
            "DELETE FROM institution_memberships WHERE school_id = :s",
            "DELETE FROM users WHERE school_id = :s",
            "DELETE FROM schools WHERE id = :s",
        ]:
            conn.execute(text(stmt), {"s": school_id})
    engine.dispose()


def test_grade_submission_approval_and_publishing(client, school):
    created = client.post("/api/v1/academics/grades", headers=school["teacher"], json={
        "assessment_id": school["assessment_ids"][0],
        "student_id": school["student_id"],
        "mark": 15,
        "max_mark": 20,
    })
    assert created.status_code == 201, created.text
    assert created.json()["approval_status"] == "DRAFT"

    publish = client.post("/api/v1/academics/assessments/publish-bulk", headers=school["admin"], json={
        "academic_year": YEAR,
        "term": 1,
        "class_id": school["class_id"],
        "stream_id": school["stream_id"],
    })
    assert publish.status_code == 200, publish.text

    hidden = client.get("/api/v1/academics/me/performance", headers=school["student"])
    assert hidden.status_code == 404, hidden.text

    submitted = client.post("/api/v1/academics/grades/submit", headers=school["teacher"], json={
        "academic_year": YEAR,
        "term": 1,
        "class_id": school["class_id"],
        "stream_id": school["stream_id"],
        "subject_id": school["subject_id"],
    })
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["submitted"] == 1

    pending = client.get("/api/v1/academics/grades/pending", headers=school["principal"])
    assert pending.status_code == 200, pending.text
    assert [row["id"] for row in pending.json()] == [created.json()["id"]]

    forbidden = client.get("/api/v1/academics/grades/pending", headers=school["teacher"])
    assert forbidden.status_code == 403

    approved = client.post(f"/api/v1/academics/grades/{created.json()['id']}/approve",
                           headers=school["principal"], json={})
    assert approved.status_code == 200, approved.text
    assert approved.json()["approval_status"] == "APPROVED"

    visible = client.get("/api/v1/academics/me/performance", headers=school["student"])
    assert visible.status_code == 200, visible.text
    components = visible.json()["courses"][0]["components"]
    assert any(component["label"] == "CA1" and component["mark"] == 15 for component in components)


def test_grade_rejection_requires_reason_and_returns_to_teacher(client, school):
    created = client.post("/api/v1/academics/grades", headers=school["teacher"], json={
        "assessment_id": school["assessment_ids"][1],
        "student_id": school["student_id"],
        "mark": 9,
        "max_mark": 20,
    })
    assert created.status_code == 201, created.text

    client.post("/api/v1/academics/grades/submit", headers=school["teacher"], json={
        "academic_year": YEAR,
        "term": 1,
        "class_id": school["class_id"],
        "stream_id": school["stream_id"],
        "subject_id": school["subject_id"],
    })

    missing_reason = client.post(f"/api/v1/academics/grades/{created.json()['id']}/reject",
                                 headers=school["principal"], json={})
    assert missing_reason.status_code == 422

    rejected = client.post(f"/api/v1/academics/grades/{created.json()['id']}/reject",
                           headers=school["principal"], json={"reason": "Check the mark sheet"})
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["approval_status"] == "REJECTED"
    assert rejected.json()["rejection_reason"] == "Check the mark sheet"

    pending = client.get("/api/v1/academics/grades/pending", headers=school["principal"])
    assert [row["approval_status"] for row in pending.json()] == ["REJECTED"]
