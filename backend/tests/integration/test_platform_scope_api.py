"""Platform administrators: tenant changes need the tenant scope, platform-wide ones none.

Uses two throwaway institutions and removes them afterwards.
"""

import time

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token, hash_password

FEATURE = "admissions"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _database_available() -> bool:
    try:
        engine = _engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM features WHERE code = :c"), {"c": FEATURE}).scalar_one()
        engine.dispose()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _database_available(), reason="database not reachable or not seeded")


@pytest.fixture
def world():
    engine = _engine()
    stamp = int(time.time() * 1000)
    names = [f"Scope School A {stamp}", f"Scope School B {stamp}"]
    with engine.begin() as conn:
        admin_id = conn.execute(
            text("SELECT id FROM users WHERE user_type = 'PLATFORM' AND role = 'SUPER_ADMIN' AND status = 'ACTIVE' LIMIT 1")
        ).scalar()
        if admin_id is None:
            pytest.skip("needs a platform admin")
        ids = [
            conn.execute(
                text(
                    "INSERT INTO schools (name, section, status, language, timezone, code) "
                    "VALUES (:n, 'EN', 'ACTIVE', 'EN', 'Africa/Douala', :c) RETURNING id"
                ),
                {"n": name, "c": f"SC{index}-{stamp}"},
            ).scalar_one()
            for index, name in enumerate(names)
        ]
        tenant_admin = conn.execute(
            text(
                "INSERT INTO users (school_id, user_type, role, name, email, password_hash, status, language) "
                "VALUES (:s, 'TENANT', 'SCHOOL_ADMIN', 'Scope Admin', :e, :p, 'ACTIVE', 'EN') RETURNING id"
            ),
            {"s": ids[0], "e": f"scope.admin.{stamp}@example.com", "p": hash_password("x")},
        ).scalar_one()
        feature_id = conn.execute(text("SELECT id FROM features WHERE code = :c"), {"c": FEATURE}).scalar_one()
    admin = {"Authorization": "Bearer " + create_access_token({"sub": str(admin_id), "user_type": "PLATFORM", "role": "SUPER_ADMIN"})}
    yield {
        "a": ids[0],
        "b": ids[1],
        "feature_id": feature_id,
        "admin": admin,
        "in_a": {**admin, "X-Tenant-Scope": str(ids[0])},
        "in_b": {**admin, "X-Tenant-Scope": str(ids[1])},
        "tenant_admin": {"Authorization": "Bearer " + create_access_token(
            {"sub": str(tenant_admin), "school_id": ids[0], "user_type": "TENANT", "role": "SCHOOL_ADMIN"})},
    }
    with engine.begin() as conn:
        for table in ("authorization_audit_logs", "tenant_feature_configs", "authorization_cache_versions", "users"):
            conn.execute(text(f"DELETE FROM {table} WHERE school_id = ANY(:ids)"), {"ids": ids})
        conn.execute(text("DELETE FROM schools WHERE id = ANY(:ids)"), {"ids": ids})
    engine.dispose()


def _error(response):
    return response.json()["error"]["code"]


def _audit(school_id):
    engine = _engine()
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT action, new_value FROM authorization_audit_logs WHERE school_id = :s ORDER BY id"),
            {"s": school_id},
        ).all()
    engine.dispose()
    return rows


def _feature(client, headers, feature_id):
    body = client.get("/api/v1/platform/scope/features", headers=headers).json()
    return next(row for row in body["features"] if row["id"] == feature_id)


def test_tenant_feature_changes_need_the_matching_scope(client, world):
    path = f"/api/v1/platform/institutions/{world['a']}/features/{FEATURE}"
    assert _error(client.put(path, headers=world["admin"], json={"enabled": False})) == "TENANT_SCOPE_REQUIRED"
    assert _error(client.put(path, headers=world["in_b"], json={"enabled": False})) == "TENANT_SCOPE_MISMATCH"
    assert client.put(path, headers=world["in_a"], json={"enabled": False}).status_code == 200

    assert _feature(client, world["in_a"], world["feature_id"])["enabled"] is False
    assert _feature(client, world["in_b"], world["feature_id"])["enabled"] is True
    assert _audit(world["b"]) == []
    action, new_value = _audit(world["a"])[-1]
    assert action == "PLATFORM_TENANT_FEATURE_UPDATE"
    assert new_value["by_platform"] is True and new_value["enabled"] is False


def test_scoped_features_page_switches_only_the_selected_tenant(client, world):
    url = f"/api/v1/platform/scope/features/{world['feature_id']}"
    assert _error(client.put(url, headers=world["admin"], json={"enabled": False})) == "TENANT_SCOPE_REQUIRED"
    response = client.put(url, headers=world["in_b"], json={"enabled": False, "reason": "Pilot ended"})
    assert response.status_code == 200 and response.json()["enabled"] is False
    assert _feature(client, world["in_a"], world["feature_id"])["enabled"] is True

    history = client.get("/api/v1/platform/scope/history", headers=world["in_b"]).json()
    assert history[0]["action"] == "PLATFORM_TENANT_FEATURE_UPDATE"
    assert history[0]["reason"] == "Pilot ended" and history[0]["by_platform"] is True

    assert client.put(url, headers=world["in_b"], json={"enabled": True}).status_code == 200
    assert _feature(client, world["in_b"], world["feature_id"])["enabled"] is True


def test_platform_wide_changes_are_refused_inside_a_scope(client, world):
    current = client.get("/api/v1/platform-settings", headers=world["admin"]).json()
    values = {row["key"]: row["value"] for row in current["settings"]} if "settings" in current else {}
    message = values.get("maintenance_message", "EduSphere is undergoing scheduled maintenance. Please try again shortly.")
    blocked = client.put("/api/v1/platform-settings", headers=world["in_a"], json={"values": {"maintenance_message": message}})
    assert blocked.status_code == 409 and _error(blocked) == "TENANT_SCOPE_ACTIVE"
    policy = client.put(f"/api/v1/platform/features/{world['feature_id']}/policy", headers=world["in_a"], json={})
    assert _error(policy) == "TENANT_SCOPE_ACTIVE"
    # Own notifications are personal, not platform-wide.
    assert client.post("/api/v1/platform/notifications/read-all", headers=world["in_a"]).status_code == 204
    assert _audit(world["a"]) == []


def test_institution_edits_are_logged_against_the_tenant(client, world):
    path = f"/api/v1/platform/institutions/{world['a']}"
    assert _error(client.patch(path, headers=world["admin"], json={"city": "Kumba"})) == "TENANT_SCOPE_REQUIRED"
    assert client.patch(path, headers=world["in_a"], json={"city": "Kumba"}).status_code == 200
    action, new_value = _audit(world["a"])[-1]
    assert action == "PLATFORM_INSTITUTION_UPDATE"
    assert new_value == {"city": "Kumba", "by_platform": True}


def test_entering_and_leaving_a_scope_is_logged_and_visible_to_the_tenant(client, world):
    entered = client.post("/api/v1/platform/scope/enter", headers=world["admin"], json={"school_id": world["a"]})
    assert entered.status_code == 200 and entered.json()["school_id"] == world["a"]
    assert client.post("/api/v1/platform/scope/exit", headers=world["in_a"], json={"school_id": world["a"]}).status_code == 204
    assert [action for action, _ in _audit(world["a"])] == ["PLATFORM_SCOPE_ENTER", "PLATFORM_SCOPE_EXIT"]

    own = client.get("/api/v1/institution/authorization/audit", headers=world["tenant_admin"])
    assert own.status_code == 200, own.text
    assert {row["action"] for row in own.json() if row["by_platform"]} == {"PLATFORM_SCOPE_ENTER", "PLATFORM_SCOPE_EXIT"}


def test_unknown_scope_is_rejected(client, world):
    headers = {**world["admin"], "X-Tenant-Scope": "999999999"}
    response = client.put(f"/api/v1/platform/institutions/{world['a']}/features/{FEATURE}", headers=headers, json={"enabled": True})
    assert _error(response) == "TENANT_SCOPE_NOT_FOUND"


def test_activating_a_school_needs_its_scope_and_is_logged(client, world):
    path = f"/api/v1/schools/{world['a']}/deactivate"
    assert _error(client.patch(path, headers=world["admin"])) == "TENANT_SCOPE_REQUIRED"
    assert _error(client.patch(path, headers=world["in_b"])) == "TENANT_SCOPE_MISMATCH"
    assert client.patch(path, headers=world["in_a"]).status_code == 200
    action, new_value = _audit(world["a"])[-1]
    assert action == "PLATFORM_INSTITUTION_DEACTIVATE" and new_value["status"] == "INACTIVE"
    # Creating an institution is platform-wide, so it is refused inside a scope.
    created = client.post("/api/v1/schools", headers=world["in_a"], json={"name": "Never Created", "section": "EN"})
    assert _error(created) == "TENANT_SCOPE_ACTIVE"
