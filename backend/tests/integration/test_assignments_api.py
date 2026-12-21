"""Student assignments: lifecycle, versioned submissions, hidden grades until return, and the
CA mark sent for approval (decision 5)."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token

BASE = "/api/v1/assignments"
TITLE = "Acceptance assignment"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _h(user_id, role, school_id):
    return {"Authorization": "Bearer " + create_access_token(
        {"sub": str(user_id), "role": role, "school_id": school_id, "user_type": "TENANT"})}


@pytest.fixture
def env():
    engine = _engine()
    with engine.begin() as conn:
        found = conn.execute(text(
            """
            SELECT ta.school_id, ta.academic_year, ta.class_id, ta.stream_id, ta.subject_id, t.user_id AS teacher_user,
                   e.student_id, s.user_id AS student_user, o.user_id AS other_teacher_user
            FROM teacher_assignments ta
            JOIN teachers t ON t.id = ta.teacher_id
            JOIN users tu ON tu.id = t.user_id AND tu.status = 'ACTIVE' AND tu.role = 'TEACHER'
            JOIN enrollments e ON e.class_id = ta.class_id AND e.stream_id = ta.stream_id
                 AND e.academic_year = ta.academic_year AND e.status = 'ACTIVE'
            JOIN classes c ON c.id = ta.class_id AND c.cycle ILIKE '1%'
            JOIN students s ON s.id = e.student_id AND s.user_id IS NOT NULL
            JOIN users su ON su.id = s.user_id AND su.status = 'ACTIVE' AND su.role = 'STUDENT'
            LEFT JOIN teachers o ON o.school_id = ta.school_id AND o.id <> ta.teacher_id
            WHERE NOT EXISTS (SELECT 1 FROM term_locks l WHERE l.school_id = ta.school_id AND l.academic_year = ta.academic_year
                              AND l.term = 2 AND l.class_id = ta.class_id AND l.stream_id = ta.stream_id AND l.subject_id = ta.subject_id)
              AND NOT EXISTS (SELECT 1 FROM assessments a WHERE a.school_id = ta.school_id AND a.academic_year = ta.academic_year
                              AND a.term = 2 AND a.class_id = ta.class_id AND a.stream_id = ta.stream_id
                              AND a.subject_id = ta.subject_id AND a.type = 'CA' AND a.sequence IS NULL)
            ORDER BY ta.id LIMIT 1
            """
        )).mappings().first()
        if found is None:
            pytest.skip("needs a first-cycle teacher assignment with an enrolled student and an unlocked term 2")
        found = dict(found)
        audit_start = conn.execute(text("SELECT coalesce(max(id), 0) FROM audit_logs")).scalar_one()
    yield {**found, "engine": engine}
    with engine.begin() as conn:
        conn.execute(text(
            "DELETE FROM grades WHERE assessment_id IN (SELECT id FROM assessments WHERE school_id = :s AND academic_year = :y "
            "AND term = 2 AND class_id = :c AND stream_id = :st AND subject_id = :sub AND type = 'CA' AND sequence IS NULL)"),
            {"s": found["school_id"], "y": found["academic_year"], "c": found["class_id"], "st": found["stream_id"], "sub": found["subject_id"]})
        conn.execute(text(
            "DELETE FROM assessments WHERE school_id = :s AND academic_year = :y AND term = 2 AND class_id = :c "
            "AND stream_id = :st AND subject_id = :sub AND type = 'CA' AND sequence IS NULL"),
            {"s": found["school_id"], "y": found["academic_year"], "c": found["class_id"], "st": found["stream_id"], "sub": found["subject_id"]})
        conn.execute(text("DELETE FROM assignments WHERE title LIKE :t"), {"t": f"{TITLE}%"})
        conn.execute(text("DELETE FROM audit_logs WHERE id > :a AND entity IN ('assignment', 'assessment')"), {"a": audit_start})
    engine.dispose()


def test_assignment_flow_and_ca(client, env):
    school = env["school_id"]
    teacher = _h(env["teacher_user"], "TEACHER", school)
    student = _h(env["student_user"], "STUDENT", school)
    body = {"academic_year": env["academic_year"], "term": 2, "class_id": env["class_id"], "stream_id": env["stream_id"],
            "subject_id": env["subject_id"], "title": TITLE, "instructions": "Solve exercises 1 to 5",
            "due_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(), "max_mark": 10}

    assert client.post(BASE, headers=student, json=body).status_code == 403
    if env["other_teacher_user"]:
        other = _h(env["other_teacher_user"], "TEACHER", school)
        assert client.post(BASE, headers=other, json=body).status_code in (403,)

    created = client.post(BASE, headers=teacher, json=body)
    assert created.status_code == 201, created.text
    aid = created.json()["id"]
    assert all(a["id"] != aid for a in client.get(f"{BASE}/mine", headers=student).json())  # draft is hidden

    assert client.post(f"{BASE}/{aid}/publish", headers=teacher).status_code == 200
    mine = next(a for a in client.get(f"{BASE}/mine", headers=student).json() if a["id"] == aid)
    assert mine["my_status"] == "PENDING"

    assert client.post(f"{BASE}/{aid}/submissions", headers=student, data={}).status_code == 422
    v1 = client.post(f"{BASE}/{aid}/submissions", headers=student, data={"text": "First answer"})
    v2 = client.post(f"{BASE}/{aid}/submissions", headers=student, data={"text": "Corrected answer"},
                     files={"file": ("work.txt", b"x = 2", "text/plain")})
    assert v1.status_code == 201 and v2.status_code == 201 and v2.json()["version"] == 2

    roster = client.get(f"{BASE}/{aid}/submissions", headers=teacher).json()["students"]
    row = next(r for r in roster if r["student_id"] == env["student_id"])
    assert [v["version"] for v in row["versions"]] == [1, 2] and row["status"] == "SUBMITTED"

    assert client.post(f"{BASE}/{aid}/close", headers=teacher).status_code == 200
    assert client.post(f"{BASE}/{aid}/submissions", headers=student, data={"text": "late"}).status_code == 409
    assert client.put(f"{BASE}/{aid}/grades/{env['student_id']}", headers=teacher, json={"mark": 11}).status_code == 422
    graded = client.put(f"{BASE}/{aid}/grades/{env['student_id']}", headers=teacher, json={"mark": 8, "comment": "Good work"})
    assert graded.status_code == 200

    hidden = next(a for a in client.get(f"{BASE}/mine", headers=student).json() if a["id"] == aid)
    assert hidden["my_status"] == "REVIEWED" and hidden["mark"] is None  # not released yet

    returned = client.post(f"{BASE}/{aid}/return", headers=teacher)
    assert returned.status_code == 200, returned.text
    assert returned.json()["report_card"]["ca"] == "sent for approval"
    shown = next(a for a in client.get(f"{BASE}/mine", headers=student).json() if a["id"] == aid)
    assert shown["my_status"] == "GRADED" and shown["mark"] == 8 and shown["comment"] == "Good work"

    with env["engine"].connect() as conn:
        ca = conn.execute(text(
            "SELECT g.mark, g.approval_status, a.published_at FROM grades g JOIN assessments a ON a.id = g.assessment_id "
            "WHERE a.id = :a AND g.student_id = :s"), {"a": returned.json()["report_card"]["assessment_id"], "s": env["student_id"]}).first()
    assert ca is not None and ca.mark == 16.0 and ca.approval_status == "SUBMITTED" and ca.published_at is None
