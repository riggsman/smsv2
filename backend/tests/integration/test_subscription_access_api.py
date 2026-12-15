"""Tenant subscription access, payment and reminder integration tests."""

import asyncio
import os
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings

PASSWORD = "TestPass1234"
PLATFORM_EMAIL = os.getenv("PLATFORM_TEST_EMAIL", "wireitapp@gmail.com")
PLATFORM_PASSWORD = os.getenv("PLATFORM_TEST_PASSWORD", "password1234")


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _cleanup(school_id: int, plan_code: str | None = None) -> None:
    engine = _engine()
    with engine.begin() as conn:
        statements = [
            "DELETE FROM notification_logs WHERE school_id = :s",
            "DELETE FROM authorization_audit_logs WHERE school_id = :s",
            "DELETE FROM subscription_reminder_logs WHERE school_id = :s",
            "DELETE FROM notification_templates WHERE school_id = :s",
            "DELETE FROM notification_settings WHERE school_id = :s",
            "DELETE FROM download_events WHERE school_id = :s",
            "DELETE FROM receipts WHERE school_id = :s",
            "DELETE FROM payments WHERE school_id = :s",
            "DELETE FROM invoices WHERE school_id = :s",
            "DELETE FROM audit_logs WHERE school_id = :s",
            "DELETE FROM tenant_subscriptions WHERE school_id = :s",
            "DELETE FROM institution_memberships WHERE school_id = :s",
            "DELETE FROM users WHERE school_id = :s",
            "DELETE FROM schools WHERE id = :s",
        ]
        for stmt in statements:
            conn.execute(text(stmt), {"s": school_id})
        if plan_code:
            conn.execute(
                text("DELETE FROM subscription_plans WHERE code = :code"),
                {"code": plan_code},
            )
    engine.dispose()


def _register_school(client, label: str):
    ts = int(time.time() * 1000)
    email = f"{label}.{ts}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "school_name": f"{label.replace('.', ' ').title()} {ts}",
            "section": "EN",
            "city": "Buea",
            "institution_type_code": "SECONDARY",
            "admin_name": f"{label.title()} Admin",
            "admin_phone": f"+2377{ts % 100000000:08d}",
            "admin_email": email,
            "password": PASSWORD,
            "language": "EN",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["user"]["school_id"], email


def _login(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD, "language": "EN"},
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _platform_headers(client) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"identifier": PLATFORM_EMAIL, "password": PLATFORM_PASSWORD, "language": "EN"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _legacy_plan_id() -> int:
    engine = _engine()
    with engine.connect() as conn:
        plan_id = conn.execute(
            text("SELECT id FROM subscription_plans WHERE code = 'LEGACY_ACTIVE'")
        ).scalar_one()
    engine.dispose()
    return int(plan_id)


def _create_subscription(school_id: int, plan_id: int, expires_at: datetime) -> int:
    engine = _engine()
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM tenant_subscriptions WHERE school_id = :s"),
            {"s": school_id},
        )
        result = conn.execute(
            text(
                """
                INSERT INTO tenant_subscriptions
                    (school_id, plan_id, status, starts_at, expires_at, created_at, updated_at)
                VALUES (:s, :p, 'ACTIVE', now(), :e, now(), now())
                RETURNING id
                """
            ),
            {"s": school_id, "p": plan_id, "e": expires_at},
        )
        subscription_id = result.scalar_one()
    engine.dispose()
    return int(subscription_id)


def _update_expiry(school_id: int, expires_at: datetime) -> None:
    engine = _engine()
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE tenant_subscriptions SET expires_at = :e WHERE school_id = :s"),
            {"e": expires_at, "s": school_id},
        )
    engine.dispose()


def test_subscription_access_uses_env_grace_and_reminder_policy(client, monkeypatch):
    monkeypatch.setattr(settings, "SUBSCRIPTION_GRACE_DAYS", 7)
    monkeypatch.setattr(settings, "SUBSCRIPTION_REMINDER_LEAD_DAYS", "7")
    school_id, email = _register_school(client, "SubPolicyAdmin")
    _create_subscription(
        school_id,
        _legacy_plan_id(),
        datetime.now(timezone.utc) + timedelta(days=1),
    )
    headers = _login(client, email)

    try:
        soon = client.get("/api/v1/subscriptions/current", headers=headers)
        assert soon.status_code == 200, soon.text
        assert soon.json()["access"]["state"] == "EXPIRING_SOON"

        _update_expiry(school_id, datetime.now(timezone.utc) - timedelta(hours=1))
        soft = client.get("/api/v1/subscriptions/current", headers=headers)
        assert soft.status_code == 200, soft.text
        state = soft.json()["access"]
        assert state["state"] == "EXPIRED_SOFT"
        assert state["allow_login"] is True
        assert state["allow_downloads"] is False

        monkeypatch.setattr(settings, "SUBSCRIPTION_GRACE_DAYS", 0)
        hard = client.get("/api/v1/subscriptions/current", headers=headers)
        assert hard.status_code == 403, hard.text
        assert hard.json()["error"]["code"] == "TENANT_SUBSCRIPTION_HARD_BLOCKED"
        details = hard.json()["error"]["details"]
        assert details["support_email"] == settings.PLATFORM_SUPPORT_EMAIL
        assert details["support_phone"]
    finally:
        _cleanup(school_id)


def test_expired_subscription_blocks_login(client, monkeypatch):
    monkeypatch.setattr(settings, "SUBSCRIPTION_GRACE_DAYS", 7)
    school_id, email = _register_school(client, "SubHardBlockAdmin")
    _create_subscription(
        school_id,
        _legacy_plan_id(),
        datetime.now(timezone.utc) - timedelta(days=30),
    )

    try:
        blocked = client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": PASSWORD, "language": "EN"},
        )
        assert blocked.status_code == 403, blocked.text
        assert blocked.json()["error"]["code"] == "TENANT_SUBSCRIPTION_HARD_BLOCKED"
        assert blocked.json()["success"] is False
    finally:
        _cleanup(school_id)


def test_subscription_payment_confirmation_and_soft_download_block(client, monkeypatch):
    monkeypatch.setattr(settings, "SUBSCRIPTION_GRACE_DAYS", 7)
    school_id, email = _register_school(client, "SubPayAdmin")
    plan_code = f"TESTPAY{int(time.time() * 1000) % 1000000}"
    engine = _engine()
    with engine.begin() as conn:
        plan_id = conn.execute(
            text(
                """
                INSERT INTO subscription_plans
                    (code, name, price_xaf, billing_period, duration_days,
                     is_active, sort_order, created_at, updated_at)
                VALUES (:code, :name, 5000, 'MONTHLY', 30, true, 99, now(), now())
                RETURNING id
                """
            ),
            {"code": plan_code, "name": "Test Monthly"},
        ).scalar_one()
    engine.dispose()
    _create_subscription(
        school_id,
        int(plan_id),
        datetime.now(timezone.utc) + timedelta(days=30),
    )

    try:
        headers = _login(client, email)
        checkout = client.post(
            "/api/v1/subscriptions/checkout",
            headers=headers,
            json={"plan_id": int(plan_id), "action": "RENEWAL", "method": "CASH"},
        )
        assert checkout.status_code == 201, checkout.text
        payment_id = checkout.json()["payment_id"]

        platform_headers = _platform_headers(client)
        unscoped = client.post(
            f"/api/v1/platform/subscriptions/payments/{payment_id}/confirm",
            headers=platform_headers,
        )
        assert unscoped.status_code == 409
        assert unscoped.json()["error"]["code"] == "TENANT_SCOPE_REQUIRED"
        confirmed = client.post(
            f"/api/v1/platform/subscriptions/payments/{payment_id}/confirm",
            headers={**platform_headers, "X-Tenant-Scope": str(school_id)},
        )
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["status"] == "CONFIRMED"

        status = client.get(
            f"/api/v1/subscriptions/payments/{payment_id}", headers=headers
        )
        assert status.status_code == 200, status.text
        receipt_id = status.json()["receipt_id"]
        assert receipt_id

        receipt = client.get(
            f"/api/v1/fees/receipts/{receipt_id}/download", headers=headers
        )
        assert receipt.status_code == 200, receipt.text

        _update_expiry(school_id, datetime.now(timezone.utc) - timedelta(hours=1))
        blocked = client.get(
            f"/api/v1/fees/receipts/{receipt_id}/download", headers=headers
        )
        assert blocked.status_code == 403, blocked.text
        assert blocked.json()["error"]["code"] == "TENANT_DOWNLOADS_DISABLED"
        assert blocked.json()["error"]["details"]["subscription_state"] == "EXPIRED_SOFT"

        report = client.post(
            "/api/v1/reports/fees",
            headers=headers,
            json={"from_date": "2026-01-01", "to_date": "2026-12-31", "format": "CSV"},
        )
        assert report.status_code == 403, report.text
        assert report.json()["error"]["code"] == "TENANT_DOWNLOADS_DISABLED"
    finally:
        _cleanup(school_id, plan_code)


def test_env_reminder_lead_days_drive_deduped_reminders(client, monkeypatch):
    monkeypatch.setattr(settings, "SUBSCRIPTION_GRACE_DAYS", 7)
    monkeypatch.setattr(settings, "SUBSCRIPTION_REMINDER_LEAD_DAYS", "7,1")
    monkeypatch.setattr(settings, "SUBSCRIPTION_REMINDERS_ENABLED", True)
    school_id, _ = _register_school(client, "SubReminderAdmin")
    subscription_id = _create_subscription(
        school_id,
        _legacy_plan_id(),
        datetime.now(timezone.utc) + timedelta(hours=23),
    )
    engine = _engine()
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO notification_settings
                    (school_id, mode, channel_order, activated_channels,
                     sms_enabled, inapp_enabled, created_at, updated_at)
                VALUES (:s, 'broadcast', '["inapp"]'::jsonb, '["inapp"]'::jsonb,
                        false, true, now(), now())
                """
            ),
            {"s": school_id},
        )
    engine.dispose()

    try:
        from app.modules.subscriptions.scheduler import send_due_reminders

        async def _sweep() -> int:
            test_engine = create_async_engine(settings.DATABASE_URL)
            test_sessions = async_sessionmaker(test_engine, expire_on_commit=False)
            try:
                async with test_sessions() as db:
                    return await send_due_reminders(db=db)
            finally:
                await test_engine.dispose()

        asyncio.run(_sweep())

        engine = _engine()
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    """
                    SELECT lead_days, channel, status
                    FROM subscription_reminder_logs
                    WHERE subscription_id = :s
                    """
                ),
                {"s": subscription_id},
            ).mappings().all()
        engine.dispose()
        assert len(rows) == 1
        assert rows[0]["lead_days"] == 1
        assert rows[0]["channel"] == "inapp"
    finally:
        _cleanup(school_id)
