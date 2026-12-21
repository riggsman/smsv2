"""Institution admins set the permissions of shared system roles for their own institution."""

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token

ROLES = "/api/v1/institution/roles"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _token(user_id: int, role: str, school_id: int) -> dict:
    claims = {"sub": str(user_id), "role": role, "school_id": school_id, "user_type": "TENANT"}
    return {"Authorization": "Bearer " + create_access_token(claims)}


@pytest.fixture
def env():
    engine = _engine()
    with engine.begin() as conn:
        found = conn.execute(
            text(
                """
                SELECT t.school_id, t.user_id AS teacher_user, a.id AS admin_user, r.id AS role_id
                FROM user_roles ur
                JOIN institution_memberships m ON m.id = ur.membership_id
                JOIN roles r ON r.id = ur.role_id AND r.code = 'TEACHER'
                JOIN teachers t ON t.user_id = m.user_id AND t.school_id = m.school_id
                JOIN users a ON a.school_id = m.school_id AND a.role IN ('PRINCIPAL', 'SCHOOL_ADMIN')
                    AND a.status = 'ACTIVE'
                JOIN users tu ON tu.id = t.user_id AND tu.status = 'ACTIVE'
                ORDER BY m.school_id, a.id
                LIMIT 1
                """
            )
        ).mappings().first()
        if found is None:
            pytest.skip("needs a school with an admin and a teacher holding the TEACHER role")
        found = dict(found)
        saved = conn.execute(
            text(
                "SELECT permission_id, effect FROM tenant_role_permissions"
                " WHERE school_id = :s AND role_id = :r"
            ),
            {"s": found["school_id"], "r": found["role_id"]},
        ).all()
        defaults = sorted(
            conn.execute(
                text("SELECT permission_id FROM role_permissions WHERE role_id = :r"), {"r": found["role_id"]}
            ).scalars()
        )
        audit_start = conn.execute(text("SELECT coalesce(max(id), 0) FROM authorization_audit_logs")).scalar_one()
        # Start from the system default for this institution.
        conn.execute(
            text("DELETE FROM tenant_role_permissions WHERE school_id = :s AND role_id = :r"),
            {"s": found["school_id"], "r": found["role_id"]},
        )
    yield {**found, "engine": engine, "defaults": defaults}
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM tenant_role_permissions WHERE school_id = :s AND role_id = :r"),
            {"s": found["school_id"], "r": found["role_id"]},
        )
        for permission_id, effect in saved:
            conn.execute(
                text(
                    "INSERT INTO tenant_role_permissions (school_id, role_id, permission_id, effect)"
                    " VALUES (:s, :r, :p, :e)"
                ),
                {"s": found["school_id"], "r": found["role_id"], "p": permission_id, "e": effect},
            )
        conn.execute(
            text("DELETE FROM authorization_audit_logs WHERE id > :id AND action LIKE 'ROLE_PERMISSIONS_%'"),
            {"id": audit_start},
        )
    engine.dispose()


def _allowed(client, headers) -> set[str]:
    body = client.get("/api/v1/auth/authorization", headers=headers)
    assert body.status_code == 200, body.text
    return {code for code, value in body.json()["permissions"].items() if value.get("allowed")}


def test_admin_changes_shared_role_for_own_institution(client, env):
    school_id, role_id = env["school_id"], env["role_id"]
    admin = _token(env["admin_user"], "PRINCIPAL", school_id)
    teacher = _token(env["teacher_user"], "TEACHER", school_id)

    roles = client.get(ROLES, headers=admin).json()["roles"]
    assert all(role["role_type"] != "PLATFORM" for role in roles)
    role = next(role for role in roles if role["id"] == role_id)
    assert role["shared"] and role["permissions_editable"] and not role["customised"]

    permissions = client.get(f"{ROLES}/{role_id}/permissions", headers=admin).json()["permissions"]
    held = [p for p in permissions if p["assigned"]]
    before = _allowed(client, teacher)
    grant = next((p for p in permissions if not p["assigned"] and p["available"] and p["code"] not in before), None)
    if not held or grant is None:
        pytest.skip("TEACHER needs a held permission and a grantable one it lacks")

    # Teachers cannot change roles.
    denied = client.put(f"{ROLES}/{role_id}/permissions", headers=teacher, json={"permission_ids": []})
    assert denied.status_code == 403

    ids = [p["id"] for p in held if p["id"] != held[0]["id"]] + [grant["id"]]
    saved = client.put(f"{ROLES}/{role_id}/permissions", headers=admin, json={"permission_ids": ids})
    assert saved.status_code == 200, saved.text
    assert saved.json()["role"]["customised"] is True

    with env["engine"].begin() as conn:
        rows = dict(
            conn.execute(
                text("SELECT permission_id, effect FROM tenant_role_permissions WHERE school_id = :s AND role_id = :r"),
                {"s": school_id, "r": role_id},
            ).all()
        )
        # The shared definition is untouched; only this institution's changes are stored.
        assert sorted(
            conn.execute(text("SELECT permission_id FROM role_permissions WHERE role_id = :r"), {"r": role_id}).scalars()
        ) == env["defaults"]
    assert rows == {held[0]["id"]: "REVOKE", grant["id"]: "GRANT"}

    after = _allowed(client, teacher)
    assert grant["code"] in after

    view = client.get(f"{ROLES}/{role_id}/permissions", headers=admin).json()["permissions"]
    assert {p["code"] for p in view if p["customised"]} == {held[0]["code"], grant["code"]}

    reset = client.post(f"{ROLES}/{role_id}/permissions/reset", headers=admin)
    assert reset.status_code == 200 and reset.json()["role"]["customised"] is False
    assert _allowed(client, teacher) == before
