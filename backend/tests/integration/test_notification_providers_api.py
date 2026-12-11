"""Notification provider delivery tests.

Uses a local webhook receiver and a fake SMTP connection to prove that the
configured providers receive messages instead of assuming delivery.
"""

import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from json import loads

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings


class WebhookHandler(BaseHTTPRequestHandler):
    received = []

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        WebhookHandler.received.append(loads(self.rfile.read(length)))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


@pytest.fixture
def school_admin(client):
    ts = int(time.time() * 1000)
    name = f"Notify Provider School {ts}"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "school_name": name,
            "section": "EN",
            "city": "Buea",
            "institution_type_code": "SECONDARY",
            "admin_name": "Notify Admin",
            "admin_phone": f"+2377{ts % 100000000:08d}",
            "admin_email": f"notify.admin.{ts}@example.com",
            "password": "TestPass1234",
            "language": "EN",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    yield {
        "name": name,
        "school_id": body["user"]["school_id"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }

    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with engine.begin() as conn:
        for stmt in [
            "DELETE FROM notification_logs WHERE school_id = :s",
            "DELETE FROM audit_logs WHERE school_id = :s",
            "DELETE FROM notification_templates WHERE school_id = :s",
            "DELETE FROM notification_settings WHERE school_id = :s",
            "DELETE FROM institution_memberships WHERE school_id = :s",
            "DELETE FROM users WHERE school_id = :s",
            "DELETE FROM schools WHERE id = :s",
        ]:
            conn.execute(text(stmt), {"s": body["user"]["school_id"]})
    engine.dispose()


def test_notification_config_uses_tenant_school_id_without_request_body_school_id(client, school_admin):
    configured = client.post(
        "/api/v1/notifications/settings",
        headers=school_admin["headers"],
        json={
            "mode": "ordered_fallback",
            "channel_order": ["sms", "inapp"],
            "activated_channels": ["sms", "inapp"],
        },
    )
    assert configured.status_code == 201, configured.text
    assert configured.json()["school_id"] == school_admin["school_id"]

    template = client.post(
        "/api/v1/notifications/templates",
        headers=school_admin["headers"],
        json={
            "event_type": "absence_recorded",
            "channel": "sms",
            "language": "EN",
            "template_text": "Hello {{studentName}}",
        },
    )
    assert template.status_code == 201, template.text
    assert template.json()["school_id"] == school_admin["school_id"]


def test_get_notification_settings_uses_env_defaults(client, school_admin):
    response = client.get("/api/v1/notifications/settings", headers=school_admin["headers"])
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["smtp_host"] == settings.SMTP_HOST
    assert data["smtp_port"] == settings.SMTP_PORT
    # Empty env values are normalised to None by get_env_smtp_config().
    assert data["smtp_username"] == (settings.SMTP_USERNAME or None)
    assert data["smtp_use_tls"] == settings.SMTP_USE_TLS
    assert data["smtp_configured"] is True
    assert data["smtp_password_configured"] is True
    assert data["smtp_status"] == "configured"


def test_sms_webhook_delivery(client, school_admin):
    WebhookHandler.received = []
    server = HTTPServer(("127.0.0.1", 0), WebhookHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    webhook = f"http://127.0.0.1:{server.server_address[1]}/sms"

    try:
        configured = client.post(
            "/api/v1/notifications/settings",
            headers=school_admin["headers"],
            json={
                "school_id": school_admin["school_id"],
                "mode": "ordered_fallback",
                "channel_order": ["sms"],
                "activated_channels": ["sms"],
                "sms_webhook_url": webhook,
                "sms_webhook_token": "test-token",
            },
        )
        assert configured.status_code == 201, configured.text
        password_value = configured.json()["smtp_password"]
        assert password_value in (None, "********")
        assert configured.json()["smtp_password_configured"] == (password_value == "********")

        response = client.post(
            "/api/v1/notifications/send",
            headers=school_admin["headers"],
            json={
                "event_type": "absence_recorded",
                "recipients": [{"id": 1, "type": "parent", "phone": "+237700000000", "language": "EN"}],
                "variables": {
                    "studentName": "Ama",
                    "subject": "Maths",
                    "classDisplay": "Form 4",
                    "date": "2026-11-17",
                    "reason": "Sick",
                },
            },
        )
        assert response.status_code == 200, response.text
        assert response.json()["results"] == [{"recipient": "parent", "channel": "sms", "status": "sent"}]
        assert len(WebhookHandler.received) == 1
        assert WebhookHandler.received[0]["to"] == "+237700000000"
        assert "Ama" in WebhookHandler.received[0]["message"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_email_delivery_uses_smtp_adapter(client, school_admin, monkeypatch):
    import app.adapters.email as email_module

    class FakeSMTP:
        messages = []

        def __init__(self, host, port, timeout=None):
            self.host = host
            self.port = port

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            self.tls = True

        def login(self, username, password):
            self.logged_in = True

        def send_message(self, message):
            FakeSMTP.messages.append(message)

    FakeSMTP.messages = []
    monkeypatch.setattr(email_module.smtplib, "SMTP", FakeSMTP)

    configured = client.post(
        "/api/v1/notifications/settings",
        headers=school_admin["headers"],
        json={
            "school_id": school_admin["school_id"],
            "mode": "ordered_fallback",
            "channel_order": ["email"],
            "activated_channels": ["email"],
            "smtp_host": "smtp.example.test",
            "smtp_port": 587,
            "smtp_username": "sender",
            "smtp_password": "secret",
            "smtp_from_email": "school@example.test",
            "smtp_from_name": "Test School",
        },
    )
    assert configured.status_code == 201, configured.text
    assert configured.json()["smtp_password"] == "********"

    response = client.post(
        "/api/v1/notifications/send",
        headers=school_admin["headers"],
        json={
            "event_type": "payment_confirmed",
            "recipients": [{"id": 1, "type": "parent", "email": "parent@example.test", "language": "EN"}],
            "variables": {"amount": 1000, "studentName": "Ama", "receiptNumber": "R-1"},
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["results"] == [{"recipient": "parent", "channel": "email", "status": "sent"}]
    assert len(FakeSMTP.messages) == 1
    assert FakeSMTP.messages[0]["To"] == "parent@example.test"
