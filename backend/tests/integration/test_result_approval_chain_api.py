"""Results approval chain on the Test University demo: HOD -> Dean -> Examination Officer ->
Senate, returns with comments, publish and withhold by the last stage, and the one-by-one
approve/publish endpoints refused while the chain is in use. The MAT101 batch (under review at
stage 1 in the seed) is restored afterwards."""

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token

BASE = "/api/v1/academics"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _h(user_id, role, school_id):
    return {"Authorization": "Bearer " + create_access_token(
        {"sub": str(user_id), "role": role, "school_id": school_id, "user_type": "TENANT"})}


GRADES = ("SELECT g.id FROM grades g JOIN assessments a ON a.id = g.assessment_id WHERE a.school_id = :s "
          "AND a.academic_year = :y AND a.term = :t AND a.class_id = :c AND a.stream_id = :st AND a.subject_id = :sub")


@pytest.fixture
def chain():
    engine = _engine()
    with engine.begin() as conn:
        school = conn.execute(text("SELECT id FROM schools WHERE code = 'TU-DEMO'")).scalar()
        if school is None:
            pytest.skip("needs the Test University demo (scripts/seed_test_university.py)")
        batch = conn.execute(text(
            "SELECT b.* FROM result_batches b JOIN subjects s ON s.id = b.subject_id "
            "WHERE b.school_id = :s AND s.code = 'MAT101' AND b.status = 'UNDER_REVIEW' AND b.current_stage = 1"),
            {"s": school}).mappings().first()
        if batch is None:
            pytest.skip("needs the seeded MAT101 batch under review at the first stage")
        batch = dict(batch)
        if conn.execute(text("SELECT count(*) FROM approval_stages WHERE school_id = :s"), {"s": school}).scalar():
            pytest.skip("Test University has a custom chain")
        keys = {"s": school, "y": batch["academic_year"], "t": batch["term"], "c": batch["class_id"],
                "st": batch["stream_id"], "sub": batch["subject_id"]}
        grades = conn.execute(text(
            f"SELECT id, approval_status, approved_by, approved_at, rejection_reason FROM grades WHERE id IN ({GRADES})"),
            keys).mappings().all()
        assessments = conn.execute(text(
            "SELECT id, published_at FROM assessments WHERE school_id = :s AND academic_year = :y AND term = :t "
            "AND class_id = :c AND stream_id = :st AND subject_id = :sub"), keys).mappings().all()
        users = dict(conn.execute(text(
            "SELECT replace(split_part(email, '@', 1), 'eyamberigobert2017+', ''), id FROM users WHERE school_id = :s"),
            {"s": school}).all())
        action_start = conn.execute(text("SELECT coalesce(max(id), 0) FROM result_batch_actions")).scalar_one()
        audit_start = conn.execute(text("SELECT coalesce(max(id), 0) FROM audit_logs")).scalar_one()
    yield {"school": school, "batch": batch, "users": users, "grade_ids": [g["id"] for g in grades]}
    with engine.begin() as conn:
        for g in grades:
            conn.execute(text(
                "UPDATE grades SET approval_status = :approval_status, approved_by = :approved_by, "
                "approved_at = :approved_at, rejection_reason = :rejection_reason WHERE id = :id"), dict(g))
        for a in assessments:
            conn.execute(text("UPDATE assessments SET published_at = :published_at WHERE id = :id"), dict(a))
        conn.execute(text(
            "UPDATE result_batches SET status = :status, current_stage = :current_stage, published_at = :published_at, "
            "submitted_by = :submitted_by, submitted_at = :submitted_at WHERE id = :id"), batch)
        conn.execute(text("DELETE FROM result_batch_actions WHERE id > :a"), {"a": action_start})
        conn.execute(text("DELETE FROM approval_stages WHERE school_id = :s"), {"s": school})
        conn.execute(text("DELETE FROM audit_logs WHERE id > :a AND entity = 'result_batch'"), {"a": audit_start})
    engine.dispose()


def test_result_batch_moves_through_the_chain(client, chain):
    school, users, batch = chain["school"], chain["users"], chain["batch"]
    hod = _h(users["uni_hod"], "HEAD_OF_DEPARTMENT", school)
    dean = _h(users["uni_dean"], "FACULTY_DEAN", school)
    exams = _h(users["uni_exams"], "EXAMINATION_OFFICER", school)
    senate = _h(users["uni_senate"], "ACADEMIC_BOARD_SENATE", school)
    admin = _h(users["uni_admin"], "SCHOOL_ADMIN", school)
    lecturer = _h(users["uni_lecturer"], "LECTURER", school)
    url = f"{BASE}/result-batches/{batch['id']}"

    stages = client.get(f"{BASE}/approval-stages", headers=admin).json()
    assert stages["uses_chain"] and not stages["custom"]
    assert [s["role_code"] for s in stages["stages"]] == [
        "HEAD_OF_DEPARTMENT", "FACULTY_DEAN", "EXAMINATION_OFFICER", "ACADEMIC_BOARD_SENATE"]
    # The chain cannot change while a batch is under review.
    assert client.put(f"{BASE}/approval-stages", headers=admin, json={"stages": []}).status_code == 409

    # Queues: the batch waits for the Head of Department only.
    assert batch["id"] in [b["id"] for b in client.get(f"{BASE}/result-batches?queue=mine", headers=hod).json()]
    assert batch["id"] not in [b["id"] for b in client.get(f"{BASE}/result-batches?queue=mine", headers=dean).json()]
    assert client.post(f"{url}/approve", headers=dean, json={}).status_code == 403

    # One-by-one approval and publishing are refused while the chain is used.
    grade_id = chain["grade_ids"][0]
    assert client.post(f"{BASE}/grades/{grade_id}/approve", headers=admin, json={}).status_code == 409

    step = client.post(f"{url}/approve", headers=hod, json={"comment": "Checked"})
    assert step.status_code == 200 and step.json()["current_stage"] == 2
    assert client.post(f"{url}/return", headers=dean, json={}).status_code == 422
    back = client.post(f"{url}/return", headers=dean, json={"comment": "Recheck student 2's exam mark"})
    assert back.status_code == 200 and back.json()["current_stage"] == 1
    for headers in (hod, dean, exams):
        assert client.post(f"{url}/approve", headers=headers, json={}).status_code == 200
    assert client.post(f"{url}/publish", headers=senate, json={}).status_code == 409  # not approved yet
    done = client.post(f"{url}/approve", headers=senate, json={"comment": "Ratified"})
    assert done.status_code == 200 and done.json()["status"] == "APPROVED"

    # Only the last stage publishes; marks become visible.
    assert client.post(f"{url}/publish", headers=exams, json={}).status_code == 403
    published = client.post(f"{url}/publish", headers=senate, json={})
    assert published.status_code == 200 and published.json()["status"] == "PUBLISHED"
    history = [h["action"] for h in published.json()["history"]]
    assert history[-7:] == ["APPROVE", "RETURN", "APPROVE", "APPROVE", "APPROVE", "APPROVE", "PUBLISH"]
    with _engine().connect() as conn:
        statuses = conn.execute(text("SELECT DISTINCT approval_status FROM grades WHERE id = ANY(:ids)"),
                                {"ids": chain["grade_ids"]}).scalars().all()
    assert statuses == ["APPROVED"]

    # The lecturer sees their submission; withholding needs a reason.
    assert batch["id"] in [b["id"] for b in client.get(f"{BASE}/result-batches", headers=lecturer).json()]
    assert client.post(f"{url}/withhold", headers=senate, json={}).status_code == 422
    held = client.post(f"{url}/withhold", headers=senate, json={"comment": "Exam malpractice inquiry"})
    assert held.status_code == 200 and held.json()["status"] == "WITHHELD" and held.json()["published_at"] is None
