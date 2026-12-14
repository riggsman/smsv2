import os
import time

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.modules.invitations import service as invitation_service

PLATFORM_EMAIL = os.environ.get("PLATFORM_TEST_EMAIL")
PLATFORM_PASSWORD = os.environ.get("PLATFORM_TEST_PASSWORD")
pytestmark = pytest.mark.skipif(
    not PLATFORM_EMAIL or not PLATFORM_PASSWORD,
    reason="PLATFORM_TEST_EMAIL and PLATFORM_TEST_PASSWORD must be set",
)


async def fake_deliver_email(to_email, subject, body, body_html=None):
    return {"channel": "email", "status": "sent", "recipient": to_email}


def test_registering_with_invitation_saves_form_and_generates_code(client, monkeypatch):
    monkeypatch.setattr(invitation_service, "_deliver_email", fake_deliver_email)
    ts = int(time.time() * 1000)
    email = f"invite.accept.{ts}@example.com"
    password = "TestPass1234"

    login = client.post(
        "/api/v1/auth/login",
        json={"identifier": PLATFORM_EMAIL, "password": PLATFORM_PASSWORD},
    )
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    created = client.post(
        "/api/v1/platform/invitations",
        headers=headers,
        json={
            "school_name": f"Invite Accept School {ts}",
            "admin_name": "Invite Admin",
            "email": email,
            "whatsapp": f"+2376{ts % 100000000:08d}",
            "institution_type_code": "SECONDARY",
            "section": "EN",
            "city": "Buea",
        },
    )
    assert created.status_code == 201, created.text
    invitation_id = created.json()["id"]
    token = created.json()["invitation_url"].split("invitation=")[1]

    school_id = None
    try:
        registered = client.post(
            "/api/v1/auth/register",
            json={
                "school_name": f"Edited Accept School {ts}",
                "admin_name": "Edited Admin",
                "section": "BILINGUAL",
                "city": "Limbe",
                "admin_phone": f"+2376{ts % 100000000:08d}",
                "admin_email": email,
                "password": password,
                "language": "EN",
                "invitation_token": token,
            },
        )
        assert registered.status_code == 201, registered.text
        school_id = registered.json()["user"]["school_id"]
        code = registered.json()["institution_code"]
        assert code and code.endswith(f"-{school_id:04d}")

        engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
        with engine.connect() as conn:
            row = conn.execute(
                text("select status, accepted_at from school_invitations where id = :id"),
                {"id": invitation_id},
            ).mappings().first()
            school = conn.execute(
                text("select name, section, city, code from schools where id = :id"),
                {"id": school_id},
            ).mappings().first()
        engine.dispose()
        # The invitee's edits to the pre-filled form are what get saved.
        assert school["name"] == f"Edited Accept School {ts}"
        assert school["section"] == "BILINGUAL"
        assert school["city"] == "Limbe"
        assert school["code"] == code
        assert row is not None
        assert row["status"] == "ACTIVE"
        assert row["accepted_at"] is not None
    finally:
        engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
        with engine.begin() as conn:
            if school_id is not None:
                for stmt in [
                    "DELETE FROM notification_logs WHERE school_id = :s",
                    "DELETE FROM audit_logs WHERE school_id = :s",
                        "DELETE FROM platform_notifications WHERE data->>'school_id' = CAST(:s AS TEXT)",
                    "DELETE FROM institution_memberships WHERE school_id = :s",
                    "DELETE FROM users WHERE school_id = :s",
                    "DELETE FROM schools WHERE id = :s",
                ]:
                    conn.execute(text(stmt), {"s": school_id})
            conn.execute(
                text("DELETE FROM school_invitations WHERE id = :id"),
                {"id": invitation_id},
            )
        engine.dispose()
