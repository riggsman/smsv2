"""University courses and offerings: prerequisites without cycles, the offering lifecycle with its
primary lecturer, and registration that lists every failed rule (window, capacity, prerequisite,
credit limit). Runs on the Test University demo (scripts/seed_test_university.py)."""

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token

ACADEMIC = "/api/v1/academic"
ENROLL = "/api/v1/university/course-enrollments"
PREFIX = "ZZT"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _h(user_id, role, school_id):
    return {"Authorization": "Bearer " + create_access_token(
        {"sub": str(user_id), "role": role, "school_id": school_id, "user_type": "TENANT"})}


def _cleanup(conn, school_id):
    subjects = "SELECT id FROM subjects WHERE school_id = :s AND code LIKE :p"
    courses = "SELECT id FROM courses WHERE school_id = :s AND code LIKE :p"
    args = {"s": school_id, "p": f"{PREFIX}%"}
    conn.execute(text("DELETE FROM university_course_enrollments WHERE school_id = :s AND course_id LIKE :p"), args)
    conn.execute(text(f"DELETE FROM offering_teachers WHERE offering_id IN (SELECT id FROM course_offerings WHERE course_id IN ({courses}))"), args)
    conn.execute(text(f"DELETE FROM course_offerings WHERE course_id IN ({courses})"), args)
    conn.execute(text(f"DELETE FROM course_prerequisites WHERE course_id IN ({courses}) OR requires_course_id IN ({courses})"), args)
    conn.execute(text(f"DELETE FROM courses WHERE id IN ({courses})"), args)
    conn.execute(text(f"DELETE FROM subjects WHERE id IN ({subjects})"), args)


@pytest.fixture
def uni():
    engine = _engine()
    with engine.begin() as conn:
        school = conn.execute(text("SELECT id FROM schools WHERE code = 'TU-DEMO'")).scalar()
        if school is None:
            pytest.skip("needs the Test University demo (scripts/seed_test_university.py)")
        users = dict(conn.execute(text(
            "SELECT replace(split_part(email, '@', 1), 'eyamberigobert2017+', ''), id FROM users WHERE school_id = :s"),
            {"s": school}).all())
        students = dict(conn.execute(text(
            "SELECT u.email, st.id FROM students st JOIN users u ON u.id = st.user_id WHERE st.school_id = :s"),
            {"s": school}).all())
        group = conn.execute(text(
            "SELECT class_id, stream_id, academic_year FROM course_offerings WHERE school_id = :s ORDER BY id LIMIT 1"),
            {"s": school}).mappings().first()
        csc101 = conn.execute(text("SELECT id FROM courses WHERE school_id = :s AND code = 'CSC101'"), {"s": school}).scalar()
        lecturer = conn.execute(text(
            "SELECT t.id FROM teachers t WHERE t.school_id = :s AND t.user_id = :u"),
            {"s": school, "u": users.get("uni_lecturer")}).scalar()
        if not group or not csc101 or not lecturer:
            pytest.skip("Test University demo is incomplete")
        _cleanup(conn, school)
        audit_start = conn.execute(text("SELECT coalesce(max(id), 0) FROM audit_logs")).scalar_one()
    by_name = {email.split("+")[1].split("@")[0]: sid for email, sid in students.items() if "+" in email}
    yield {"school": school, "users": users, "group": dict(group), "csc101": csc101, "lecturer": lecturer,
           "student1": by_name.get("uni_student1"), "student2": by_name.get("uni_student2")}
    with engine.begin() as conn:
        _cleanup(conn, school)
        conn.execute(text("DELETE FROM audit_logs WHERE id > :a AND entity = 'course_offering'"), {"a": audit_start})
    engine.dispose()


def test_courses_offerings_and_registration_rules(client, uni):
    school, users, group = uni["school"], uni["users"], uni["group"]
    admin = _h(users["uni_admin"], "SCHOOL_ADMIN", school)
    student1 = _h(users["uni_student1"], "STUDENT", school)
    student2 = _h(users["uni_student2"], "STUDENT", school)
    year = group["academic_year"]

    # Catalogue: only managers create courses; codes are unique.
    body = {"code": f"{PREFIX}201", "title": "Data Structures", "credit_value": 4, "department": "Computer Science"}
    assert client.post(f"{ACADEMIC}/courses", headers=student1, json=body).status_code == 403
    created = client.post(f"{ACADEMIC}/courses", headers=admin, json=body)
    assert created.status_code == 201, created.text
    course = created.json()
    assert client.post(f"{ACADEMIC}/courses", headers=admin, json=body).status_code == 409

    # Prerequisites: ZZT201 needs CSC101; the reverse would be a loop.
    added = client.post(f"{ACADEMIC}/courses/{course['id']}/prerequisites", headers=admin,
                        json={"requires_course_id": uni["csc101"]})
    assert added.status_code == 201, added.text
    loop = client.post(f"{ACADEMIC}/courses/{uni['csc101']}/prerequisites", headers=admin,
                       json={"requires_course_id": course["id"]})
    assert loop.status_code == 422

    # Offering for semester 2 with one seat, starting as a draft.
    offered = client.post(f"{ACADEMIC}/offerings", headers=admin, json={
        "course_id": course["id"], "academic_year": year, "semester": "2",
        "class_id": group["class_id"], "stream_id": group["stream_id"], "capacity": 1})
    assert offered.status_code == 201, offered.text
    offering = offered.json()
    assert offering["status"] == "DRAFT" and offering["code"].startswith(f"{PREFIX}201")
    enroll = {"course_id": f"{PREFIX}201", "academic_year": year, "term": 2}

    closed = client.post(ENROLL, headers=student1, json=enroll)
    assert closed.status_code == 422
    assert "WINDOW" in [r["rule"] for r in closed.json()["error"]["details"]["failed_rules"]]

    # Lifecycle: draft cannot jump to active; active needs exactly one primary lecturer.
    url = f"{ACADEMIC}/offerings/{offering['id']}"
    assert client.post(f"{url}/transition", headers=admin, json={"status": "ACTIVE"}).status_code == 409
    assert client.post(f"{url}/transition", headers=admin, json={"status": "PUBLISHED"}).status_code == 200
    assert client.post(f"{url}/transition", headers=admin, json={"status": "ACTIVE"}).status_code == 409
    teacher = client.post(f"{url}/teachers", headers=admin, json={"teacher_id": uni["lecturer"], "role": "PRIMARY"})
    assert teacher.status_code == 201, teacher.text
    assert client.post(f"{url}/teachers", headers=admin,
                       json={"teacher_id": uni["lecturer"], "role": "PRIMARY"}).status_code == 409
    active = client.post(f"{url}/transition", headers=admin, json={"status": "ACTIVE"})
    assert active.status_code == 200 and active.json()["status"] == "ACTIVE"
    primary = active.json()["teachers"][0]
    no_cover = client.post(f"{ACADEMIC}/offering-teachers/{primary['id']}/end", headers=admin, json={"reason": "Leave"})
    assert no_cover.status_code == 409

    # Student 2 failed CSC101: prerequisite. Student 1 passed and takes the only seat.
    missing = client.post(ENROLL, headers=student2, json=enroll)
    assert missing.status_code == 422
    rules = missing.json()["error"]["details"]["failed_rules"]
    assert [r for r in rules if r["rule"] == "PREREQUISITE" and r["course"] == "CSC101"]
    taken = client.post(ENROLL, headers=student1, json=enroll)
    assert taken.status_code == 201, taken.text
    full = client.post(ENROLL, headers=student2, json=enroll)
    rules = [r["rule"] for r in full.json()["error"]["details"]["failed_rules"]]
    assert full.status_code == 422 and {"CAPACITY", "PREREQUISITE"} <= set(rules)
    listed = client.get(f"{ACADEMIC}/offerings?semester=2", headers=admin).json()
    assert [o for o in listed if o["id"] == offering["id"]][0]["registered"] == 1

    # Credit limit (default 30 a semester).
    heavy = client.post(f"{ACADEMIC}/courses", headers=admin, json={
        "code": f"{PREFIX}299", "title": "Final Project", "credit_value": 30}).json()
    heavy_offering = client.post(f"{ACADEMIC}/offerings", headers=admin, json={
        "course_id": heavy["id"], "academic_year": year, "semester": "2",
        "class_id": group["class_id"], "stream_id": group["stream_id"]}).json()
    client.post(f"{ACADEMIC}/offerings/{heavy_offering['id']}/transition", headers=admin, json={"status": "PUBLISHED"})
    over = client.post(ENROLL, headers=student1, json={**enroll, "course_id": f"{PREFIX}299"})
    assert over.status_code == 422
    assert [r["rule"] for r in over.json()["error"]["details"]["failed_rules"]] == ["CREDIT_LIMIT"]

    # Cancelling with students registered needs a reason.
    assert client.post(f"{url}/transition", headers=admin, json={"status": "CANCELLED"}).status_code == 422
    assert client.post(f"{url}/transition", headers=admin,
                       json={"status": "CANCELLED", "reason": "Lecturer unavailable"}).status_code == 200
