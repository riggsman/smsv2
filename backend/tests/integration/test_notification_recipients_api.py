"""Notification emails: extra addresses that receive system event emails."""

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token
from app.modules.invitations import service as notifications

BASE = "/api/v1/platform/notification-recipients"
ADDRESS = "eyamberigobert2017+recipients@gmail.com"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_USERNAME", settings.SMTP_USERNAME or "test-user")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", settings.SMTP_PASSWORD or "test-password")
    engine = _engine()
    with engine.begin() as conn:
        admin_id = conn.execute(
            text("SELECT id FROM users WHERE user_type = 'PLATFORM' AND role = 'SUPER_ADMIN' AND status = 'ACTIVE' LIMIT 1")
        ).scalar()
        if admin_id is None:
            pytest.skip("needs a platform admin")
        conn.execute(text("DELETE FROM system_notification_recipients WHERE email = :email"), {"email": ADDRESS})
        audit_start = conn.execute(text("SELECT coalesce(max(id), 0) FROM authorization_audit_logs")).scalar_one()
        notification_start = conn.execute(text("SELECT coalesce(max(id), 0) FROM platform_notifications")).scalar_one()
    headers = {"Authorization": "Bearer " + create_access_token({"sub": str(admin_id), "user_type": "PLATFORM", "role": "SUPER_ADMIN"})}
    yield {"admin": headers, "engine": engine}
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM system_notification_recipients WHERE email = :email"), {"email": ADDRESS})
        conn.execute(
            text("DELETE FROM authorization_audit_logs WHERE id > :id AND action LIKE 'PLATFORM_NOTIFICATION_RECIPIENT%'"),
            {"id": audit_start},
        )
        conn.execute(text("DELETE FROM platform_notifications WHERE id > :id AND event_type = 'TEST_SYSTEM_EVENT'"), {"id": notification_start})
    engine.dispose()


def test_recipients_receive_system_events(client, env, no_real_emails):
    headers = env["admin"]
    assert client.post(BASE, headers=headers, json={"email": "not-an-email"}).status_code == 422

    created = client.post(BASE, headers=headers, json={"email": ADDRESS.upper(), "name": "Backups inbox"})
    assert created.status_code == 201, created.text
    recipient = created.json()
    assert recipient["email"] == ADDRESS and recipient["enabled"] is True

    duplicate = client.post(BASE, headers=headers, json={"email": ADDRESS})
    assert duplicate.status_code == 409 and duplicate.json()["error"]["code"] == "RECIPIENT_EXISTS"

    listing = client.get(BASE, headers=headers).json()
    assert ADDRESS in [row["email"] for row in listing["items"]]
    assert listing["administrators"] and "same_as_sender" in listing["administrators"][0]

    no_real_emails.clear()
    tested = client.post(f"{BASE}/{recipient['id']}/test", headers=headers)
    assert tested.status_code == 200, tested.text
    assert tested.json()["delivery"]["status"] == "sent"
    assert no_real_emails == [ADDRESS]

    # A system event reaches the address; a normal platform notification does not.
    async def notify(system_event):
        async with AsyncSessionLocal() as db:
            rows = await notifications.create_platform_notifications(
                db, event_type="TEST_SYSTEM_EVENT", title="Test", body="Body", data={"link": "/platform/backups"},
                system_event=system_event,
            )
            await db.commit()
            return [notification.delivery for _, notification in rows]

    no_real_emails.clear()
    deliveries = client.portal.call(notify, True)
    assert ADDRESS in no_real_emails
    assert any(entry.get("recipient") == ADDRESS for entry in deliveries[0])
    no_real_emails.clear()
    client.portal.call(notify, False)
    assert ADDRESS not in no_real_emails

    # Turned off: no more emails.
    assert client.patch(f"{BASE}/{recipient['id']}", headers=headers, json={"enabled": False}).json()["enabled"] is False
    no_real_emails.clear()
    client.portal.call(notify, True)
    assert ADDRESS not in no_real_emails

    assert client.delete(f"{BASE}/{recipient['id']}", headers=headers).status_code == 200
    assert ADDRESS not in [row["email"] for row in client.get(BASE, headers=headers).json()["items"]]


def test_recipients_are_platform_admin_only(client, env):
    with env["engine"].connect() as conn:
        tenant = conn.execute(
            text("SELECT id, school_id FROM users WHERE user_type = 'TENANT' AND status = 'ACTIVE' AND school_id IS NOT NULL LIMIT 1")
        ).first()
    if tenant is None:
        pytest.skip("needs a tenant user")
    headers = {
        "Authorization": "Bearer "
        + create_access_token({"sub": str(tenant[0]), "school_id": str(tenant[1]), "user_type": "TENANT", "role": "SCHOOL_ADMIN"})
    }
    assert client.get(BASE, headers=headers).status_code == 403
    assert client.post(BASE, headers=headers, json={"email": ADDRESS}).status_code == 403
