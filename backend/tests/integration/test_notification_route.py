"""Notification delivery: in-process dispatch, honest channel results, and the logged outcome.

Requires a running database. Creates and removes its own institution.
"""

import time

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings


@pytest.fixture
def institution(client):
    ts = int(time.time() * 1000)
    name = f"Notify School {ts}"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "school_name": name,
            "section": "EN",
            "city": "Buea",
            "institution_type_code": "SECONDARY",
            "admin_name": "Notify Admin",
            "admin_phone": f"+2377{ts % 100000000:08d}",
            "admin_email": f"notify.{ts}@example.com",
            "password": "TestPass1234",
            "language": "EN",
        },
    )
    assert reg.status_code == 201, reg.text
    school_id = reg.json()["user"]["school_id"]
    yield {"headers": {"Authorization": f"Bearer {reg.json()['access_token']}"}, "school_id": school_id, "name": name}

    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with engine.begin() as conn:
        for stmt in [
            "DELETE FROM notification_logs WHERE school_id = :s",
            "DELETE FROM audit_logs WHERE school_id = :s",
            "DELETE FROM institution_memberships WHERE school_id = :s",
            "DELETE FROM users WHERE school_id = :s",
            "DELETE FROM schools WHERE id = :s",
        ]:
            conn.execute(text(stmt), {"s": school_id})
    engine.dispose()


def test_route_reports_each_channel_honestly(client, institution):
    response = client.post(
        "/api/v1/notifications/send",
        headers=institution["headers"],
        json={
            "event_type": "results_published",
            "recipients": [{"type": "student", "id": 1}],
            "variables": {"studentName": "X", "term": 1},
            "mode": "ordered_fallback",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "partial", body
    assert body["sent_count"] == 1, body
    assert body["failed_count"] == 1, body
    by_channel = {r["channel"]: r["status"] for r in body["results"]}
    # sms is activated by default but has no provider, so it must not report "sent".
    assert by_channel.get("sms") == "failed", body
    # inapp is the delivery channel that succeeds.
    assert by_channel.get("inapp") == "sent", body


def test_every_attempt_is_logged(client, institution):
    client.post(
        "/api/v1/notifications/send",
        headers=institution["headers"],
        json={"event_type": "results_published", "recipients": [{"type": "student", "id": 2}], "variables": {}},
    )
    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with engine.connect() as conn:
        count = conn.execute(
            text("SELECT count(*) FROM notification_logs WHERE school_id = :s AND event_type = 'results_published'"),
            {"s": institution["school_id"]},
        ).scalar()
    engine.dispose()
    assert count >= 1


def test_no_call_site_uses_root_notifications_path():
    import pathlib

    root = pathlib.Path(__file__).resolve().parents[2] / "app"
    offenders = [
        str(p) for p in root.rglob("*.py")
        if "{settings.BASE_URL}/notifications/send" in p.read_text(encoding="utf-8")
        or "API_BASE_URL}/notifications/send" in p.read_text(encoding="utf-8")
    ]
    assert offenders == [], offenders
