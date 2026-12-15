"""Maintenance mode against the real database.

Email sending is replaced by a recorder, so no real message is sent. The
original maintenance settings are restored afterwards.
"""

import time

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.modules.maintenance import service


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _database_available() -> bool:
    try:
        engine = _engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM platform_settings LIMIT 1"))
        engine.dispose()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _database_available(), reason="database not reachable")


@pytest.fixture
def people():
    """A temporary student with a known password, plus an existing platform admin."""
    engine = _engine()
    stamp = int(time.time() * 1000)
    email = f"maintenance.student.{stamp}@example.com"
    password = f"Pw-{stamp}"
    with engine.begin() as conn:
        admin_id = conn.execute(
            text("SELECT id FROM users WHERE user_type = 'PLATFORM' AND role = 'SUPER_ADMIN' AND status = 'ACTIVE' LIMIT 1")
        ).scalar()
        school_id = conn.execute(text("SELECT id FROM schools WHERE status = 'ACTIVE' ORDER BY id LIMIT 1")).scalar()
        if admin_id is None or school_id is None:
            pytest.skip("needs a platform admin and an active school")
        student_id = conn.execute(
            text(
                "INSERT INTO users (school_id, user_type, role, name, email, password_hash, status, language) "
                "VALUES (:s, 'TENANT', 'STUDENT', 'Maintenance Probe', :e, :p, 'ACTIVE', 'FR') RETURNING id"
            ),
            {"s": school_id, "e": email, "p": hash_password(password)},
        ).scalar_one()
        original = dict(
            conn.execute(
                text("SELECT key, value FROM platform_settings WHERE key IN ('maintenance_mode', 'maintenance_message')")
            ).all()
        )
    yield {
        "admin": {"Authorization": "Bearer " + create_access_token({"sub": str(admin_id), "user_type": "PLATFORM", "role": "SUPER_ADMIN"})},
        "student": {"Authorization": "Bearer " + create_access_token({"sub": str(student_id), "school_id": school_id, "user_type": "TENANT", "role": "STUDENT"})},
        "email": email,
        "password": password,
    }
    with engine.begin() as conn:
        for key, value in original.items():
            conn.execute(text("UPDATE platform_settings SET value = :v WHERE key = :k"), {"k": key, "v": value})
        if "maintenance_mode" not in original:
            conn.execute(text("UPDATE platform_settings SET value = 'false' WHERE key = 'maintenance_mode'"))
        conn.execute(text("DELETE FROM institution_memberships WHERE user_id = :u"), {"u": student_id})
        conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": student_id})
    engine.dispose()
    service.forget_cached_state()


@pytest.fixture
def mailbox(monkeypatch):
    sent = []

    async def record(message):
        sent.append(message)

    monkeypatch.setattr(service, "notify_maintenance_started", record)
    return sent


def _set(client, headers, **values):
    response = client.put("/api/v1/platform-settings", headers=headers, json={"values": values})
    assert response.status_code == 200, response.text


def test_maintenance_blocks_everyone_but_platform_admins(client, people, mailbox):
    _set(client, people["admin"], maintenance_mode="false")
    assert client.get("/api/v1/auth/me", headers=people["student"]).status_code == 200

    _set(client, people["admin"], maintenance_mode="true", maintenance_message="Back at 18:00.")
    assert mailbox == ["Back at 18:00."]

    status = client.get("/api/v1/maintenance").json()
    assert status == {"enabled": True, "message": "Back at 18:00."}

    blocked = client.get("/api/v1/auth/me", headers=people["student"])
    assert blocked.status_code == 503
    assert blocked.json()["error"]["code"] == "MAINTENANCE_MODE"
    assert blocked.json()["error"]["message"] == "Back at 18:00."
    assert blocked.headers.get("retry-after") == "300"

    login = client.post("/api/v1/auth/login", json={"identifier": people["email"], "password": people["password"]})
    assert login.status_code == 503
    assert login.json()["error"]["code"] == "MAINTENANCE_MODE"

    wrong_password = client.post("/api/v1/auth/login", json={"identifier": people["email"], "password": "nope"})
    assert wrong_password.status_code == 401

    assert client.get("/api/v1/platform-settings", headers=people["admin"]).status_code == 200

    # Saving again while already on does not email a second time.
    _set(client, people["admin"], maintenance_mode="true")
    assert mailbox == ["Back at 18:00."]

    _set(client, people["admin"], maintenance_mode="false")
    assert client.get("/api/v1/maintenance").json()["enabled"] is False
    assert client.get("/api/v1/auth/me", headers=people["student"]).status_code == 200
    assert mailbox == ["Back at 18:00."]


def test_recipients_are_admins_and_students_once_each(client, people):
    import asyncio

    from app.core.database import AsyncSessionLocal

    async def load():
        async with AsyncSessionLocal() as db:
            return await service.recipients(db)

    found = client.portal.call(load) if hasattr(client, "portal") else asyncio.run(load())
    addresses = [email.lower() for email, _, _ in found]
    assert len(addresses) == len(set(addresses))
    assert people["email"] in addresses
    probe = next(row for row in found if row[0] == people["email"])
    assert probe[2] == "FR"


def test_email_wording_follows_language_and_escapes_html():
    subject, text_body, html_body = service._email_text("FR", "Amina", "Retour à <18h>")
    assert subject == "Maintenance de la plateforme"
    assert "Bonjour Amina" in text_body and "Retour à <18h>" in text_body
    assert "&lt;18h&gt;" in html_body and "<18h>" not in html_body
    subject, text_body, _ = service._email_text("EN", "Amina", "Back soon")
    assert subject == "Platform maintenance" and "Hello Amina" in text_body
