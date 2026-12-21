"""Branch administrators see only their branches; school-wide admins see all and can switch."""

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token, hash_password

EMAIL = "eyamberigobert2017+branch_test@gmail.com"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _h(user_id, role, school_id, branch=None):
    headers = {"Authorization": "Bearer " + create_access_token(
        {"sub": str(user_id), "role": role, "school_id": school_id, "user_type": "TENANT"})}
    if branch is not None:
        headers["X-Branch-Id"] = str(branch)
    return headers


@pytest.fixture
def env():
    engine = _engine()
    with engine.begin() as conn:
        found = conn.execute(text(
            """
            SELECT e.school_id, e.student_id, e.class_id, c.section, c.level, c.cycle, i.id AS invoice_id, a.id AS admin_id
            FROM enrollments e
            JOIN classes c ON c.id = e.class_id AND c.branch_id IS NULL
            JOIN invoices i ON i.student_id = e.student_id
            JOIN users a ON a.school_id = e.school_id AND a.role = 'SCHOOL_ADMIN' AND a.status = 'ACTIVE'
                 AND NOT EXISTS (SELECT 1 FROM user_branch_scopes u WHERE u.user_id = a.id)
            WHERE e.status = 'ACTIVE' ORDER BY e.id LIMIT 1
            """
        )).mappings().first()
        if found is None:
            pytest.skip("needs a main-campus enrolment with an invoice and an unrestricted school admin")
        found = dict(found)
        school = found["school_id"]
        branch_id = conn.execute(text(
            "INSERT INTO school_branches (school_id, name, code, city, is_active) VALUES (:s, 'Acceptance Branch', 'ZZT', 'Test', true) RETURNING id"),
            {"s": school}).scalar()
        class_id = conn.execute(text(
            "INSERT INTO classes (school_id, section, level, name, cycle, branch_id) VALUES (:s, :sec, :lvl, 'Acceptance Form', :cyc, :b) RETURNING id"),
            {"s": school, "sec": found["section"], "lvl": found["level"], "cyc": found["cycle"], "b": branch_id}).scalar()
        user_id = conn.execute(text(
            "INSERT INTO users (school_id, user_type, role, name, email, password_hash, status, language) "
            "VALUES (:s, 'TENANT', 'SCHOOL_ADMIN', 'Branch Test', :e, :p, 'ACTIVE', 'EN') RETURNING id"),
            {"s": school, "e": EMAIL, "p": hash_password("Branch#Test1")}).scalar()
        conn.execute(text("INSERT INTO user_branch_scopes (school_id, user_id, branch_id) VALUES (:s, :u, :b)"),
                     {"s": school, "u": user_id, "b": branch_id})
    yield {**found, "engine": engine, "branch_id": branch_id, "branch_class": class_id, "branch_admin": user_id}
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM user_branch_scopes WHERE user_id = :u"), {"u": user_id})
        conn.execute(text("DELETE FROM classrooms WHERE branch_id = :b"), {"b": branch_id})
        conn.execute(text("DELETE FROM classes WHERE branch_id = :b"), {"b": branch_id})
        conn.execute(text("DELETE FROM authorization_audit_logs WHERE actor_id = :u"), {"u": user_id})
        conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": user_id})
        conn.execute(text("DELETE FROM school_branches WHERE id = :b"), {"b": branch_id})
    engine.dispose()


def test_branch_admin_is_isolated(client, env):
    school = env["school_id"]
    branch_admin = _h(env["branch_admin"], "SCHOOL_ADMIN", school)
    admin = _h(env["admin_id"], "SCHOOL_ADMIN", school)

    classes = {c["id"] for c in client.get("/api/v1/academic/classes", headers=branch_admin).json()}
    assert classes == {env["branch_class"]}
    assert client.get("/api/v1/admission/students", headers=branch_admin).json() == []
    assert client.get(f"/api/v1/admission/students/{env['student_id']}", headers=branch_admin).status_code == 404
    assert client.get(f"/api/v1/fees/invoices/{env['invoice_id']}", headers=branch_admin).status_code in (403, 404)
    assert client.get(f"/api/v1/academic/classes/{env['class_id']}", headers=branch_admin).status_code == 404

    # Creating: their branch by default; another branch is refused.
    room = client.post("/api/v1/academic/classrooms", headers=branch_admin, json={"name": "Acceptance Room", "capacity": 30})
    assert room.status_code == 201 and room.json()["branch_id"] == env["branch_id"]
    assert client.post("/api/v1/academic/classrooms", headers=branch_admin,
                       json={"name": "Elsewhere", "capacity": 30, "branch_id": env["branch_id"] + 100000}).status_code == 403

    branches = client.get("/api/v1/institution/branches", headers=branch_admin).json()
    assert branches["restricted"] is True and [b["id"] for b in branches["branches"]] == [env["branch_id"]]
    assert client.get("/api/v1/academic/classes", headers={**branch_admin, "X-Branch-Id": "0"}).status_code == 403

    # A school-wide admin sees both campuses, and the switcher narrows the view.
    everything = {c["id"] for c in client.get("/api/v1/academic/classes", headers=admin).json()}
    assert {env["class_id"], env["branch_class"]} <= everything
    only_branch = {c["id"] for c in client.get("/api/v1/academic/classes", headers=_h(env["admin_id"], "SCHOOL_ADMIN", school, env["branch_id"])).json()}
    assert only_branch == {env["branch_class"]}
    main_only = {c["id"] for c in client.get("/api/v1/academic/classes", headers=_h(env["admin_id"], "SCHOOL_ADMIN", school, 0)).json()}
    assert env["class_id"] in main_only and env["branch_class"] not in main_only
    assert any(s["id"] == env["student_id"] for s in client.get("/api/v1/admission/students", headers=admin).json())

    # Only an unrestricted admin manages branch limits.
    membership = client.get("/api/v1/institution/memberships", headers=admin)
    assert membership.status_code == 200
    assert client.put("/api/v1/institution/memberships/1/branches", headers=branch_admin, json={"branch_ids": []}).status_code == 403
