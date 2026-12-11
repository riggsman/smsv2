"""Inactive institutions must not be able to log in or refresh tokens."""

import time

from sqlalchemy import create_engine, text

from app.core.config import settings

PASSWORD = "TestPass1234"


def _cleanup(school_id: int) -> None:
    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with engine.begin() as conn:
        for stmt in [
            "DELETE FROM notification_logs WHERE school_id = :s",
            "DELETE FROM audit_logs WHERE school_id = :s",
            "DELETE FROM notification_settings WHERE school_id = :s",
            "DELETE FROM institution_memberships WHERE school_id = :s",
            "DELETE FROM users WHERE school_id = :s",
            "DELETE FROM schools WHERE id = :s",
        ]:
            conn.execute(text(stmt), {"s": school_id})
    engine.dispose()


def test_inactive_institution_login_and_refresh_are_blocked(client):
    ts = int(time.time() * 1000)
    email = f"inactive.admin.{ts}@example.com"
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "school_name": f"Inactive Institution {ts}",
            "section": "EN",
            "city": "Buea",
            "institution_type_code": "SECONDARY",
            "admin_name": "Inactive Admin",
            "admin_phone": f"+2377{ts % 100000000:08d}",
            "admin_email": email,
            "password": PASSWORD,
            "language": "EN",
        },
    )
    assert registered.status_code == 201, registered.text
    school_id = registered.json()["user"]["school_id"]

    try:
        active = client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": PASSWORD, "language": "EN"},
        )
        assert active.status_code == 200, active.text

        engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
        with engine.begin() as conn:
            conn.execute(text("UPDATE schools SET status = 'SUSPENDED' WHERE id = :s"), {"s": school_id})
        engine.dispose()

        blocked = client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": PASSWORD, "language": "EN"},
        )
        assert blocked.status_code == 403, blocked.text
        body = blocked.json()
        assert body["success"] is False
        assert body["error"]["code"] == "INSTITUTION_INACTIVE"
        assert "suspended" in body["error"]["message"].lower()
        details = body["error"]["details"]
        assert details["institution_status"] == "SUSPENDED"
        assert details["support_phone"]
        assert details["support_email"] == settings.PLATFORM_SUPPORT_EMAIL

        refreshed = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": active.json()["refresh_token"]},
        )
        assert refreshed.status_code == 403, refreshed.text
        assert refreshed.json()["error"]["code"] == "INSTITUTION_INACTIVE"

        wrong_password = client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": "WrongPassword123", "language": "EN"},
        )
        assert wrong_password.status_code == 401
        assert wrong_password.json()["error"]["code"] == "Invalid phone/email or password"
    finally:
        _cleanup(school_id)
