"""Database backups: on-demand download-then-delete, scheduled backups waiting for download."""

import time
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token
from app.db.models.backups import BackupSchedule
from app.modules.backups import service


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _ready() -> bool:
    try:
        service.pg_dump_binary()
        engine = _engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM backup_schedules WHERE id = 1")).scalar_one()
        engine.dispose()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _ready(), reason="database or pg_dump not available")


@pytest.fixture
def env(monkeypatch):
    events = []

    async def record(backup_id, event, actor_id=None):  # no real notifications or emails from tests
        events.append((backup_id, event))

    monkeypatch.setattr(service, "_notify_backup_event", record)
    engine = _engine()
    with engine.begin() as conn:
        admin_id = conn.execute(
            text("SELECT id FROM users WHERE user_type = 'PLATFORM' AND role = 'SUPER_ADMIN' AND status = 'ACTIVE' LIMIT 1")
        ).scalar()
        if admin_id is None:
            pytest.skip("needs a platform admin")
        schedule = dict(conn.execute(text("SELECT * FROM backup_schedules WHERE id = 1")).mappings().one())
        start_id = conn.execute(text("SELECT coalesce(max(id), 0) FROM database_backups")).scalar_one()
        audit_start = conn.execute(text("SELECT coalesce(max(id), 0) FROM authorization_audit_logs")).scalar_one()
    admin = {"Authorization": "Bearer " + create_access_token({"sub": str(admin_id), "user_type": "PLATFORM", "role": "SUPER_ADMIN"})}
    yield {"admin": admin, "engine": engine, "events": events}
    with engine.begin() as conn:
        for row in conn.execute(text("SELECT storage_key FROM database_backups WHERE id > :id AND storage_key IS NOT NULL"), {"id": start_id}):
            (service.backup_dir() / row[0]).unlink(missing_ok=True)
        conn.execute(text("DELETE FROM database_backups WHERE id > :id"), {"id": start_id})
        conn.execute(
            text("DELETE FROM authorization_audit_logs WHERE id > :id AND action LIKE 'PLATFORM_BACKUP%'"),
            {"id": audit_start},
        )
        columns = ", ".join(f"{key} = :{key}" for key in schedule if key != "id")
        conn.execute(text(f"UPDATE backup_schedules SET {columns} WHERE id = 1"), schedule)
    engine.dispose()


def _wait_ready(client, headers, backup_id, timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        body = client.get(f"/api/v1/platform/backups/{backup_id}", headers=headers).json()
        if body["status"] not in ("PENDING", "RUNNING"):
            return body
        time.sleep(0.5)
    raise AssertionError("backup did not finish")


def test_manual_backup_is_deleted_after_confirmed_download(client, env):
    headers = env["admin"]
    created = client.post("/api/v1/platform/backups", headers=headers)
    assert created.status_code == 202, created.text
    backup = _wait_ready(client, headers, created.json()["id"])
    assert backup["status"] == "READY", backup
    assert backup["size_bytes"] > 0 and len(backup["sha256"]) == 64

    # Cannot be confirmed before it was downloaded.
    early = client.post(f"/api/v1/platform/backups/{backup['id']}/downloaded", headers=headers)
    assert early.status_code == 409 and early.json()["error"]["code"] == "BACKUP_NOT_DOWNLOADED"

    file = client.get(f"/api/v1/platform/backups/{backup['id']}/download", headers=headers)
    assert file.status_code == 200
    assert file.content[:5] == b"PGDMP"  # pg_dump custom format
    assert "attachment" in file.headers["content-disposition"]

    with env["engine"].connect() as conn:
        key = conn.execute(text("SELECT storage_key FROM database_backups WHERE id = :id"), {"id": backup["id"]}).scalar_one()
    assert (service.backup_dir() / key).exists()

    confirmed = client.post(f"/api/v1/platform/backups/{backup['id']}/downloaded", headers=headers)
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "DOWNLOADED"
    assert not (service.backup_dir() / key).exists()
    assert client.get(f"/api/v1/platform/backups/{backup['id']}/download", headers=headers).status_code == 410


def test_backups_are_platform_admin_only(client, env):
    with env["engine"].connect() as conn:
        tenant = conn.execute(text("SELECT id, school_id FROM users WHERE user_type = 'TENANT' AND status = 'ACTIVE' AND school_id IS NOT NULL LIMIT 1")).first()
    if tenant is None:
        pytest.skip("needs a tenant user")
    headers = {"Authorization": "Bearer " + create_access_token({"sub": str(tenant[0]), "school_id": str(tenant[1]), "user_type": "TENANT", "role": "SCHOOL_ADMIN"})}
    assert client.get("/api/v1/platform/backups", headers=headers).status_code == 403
    assert client.post("/api/v1/platform/backups", headers=headers).status_code == 403


def test_schedule_validation_and_next_run(client, env):
    headers = env["admin"]
    bad = client.put("/api/v1/platform/backups/schedule", headers=headers, json={"enabled": True, "time_of_day": "25:00"})
    assert bad.status_code == 422
    ok = client.put(
        "/api/v1/platform/backups/schedule",
        headers=headers,
        json={"enabled": True, "frequency": "WEEKLY", "time_of_day": "03:30", "weekday": 6, "timezone": "Africa/Douala", "keep_count": 2},
    )
    assert ok.status_code == 200, ok.text
    data = ok.json()
    next_run = datetime.fromisoformat(data["next_run_at"])
    assert next_run > datetime.now(timezone.utc)
    local = next_run.astimezone(__import__("zoneinfo").ZoneInfo("Africa/Douala"))
    assert (local.weekday(), local.hour, local.minute) == (6, 3, 30)


def test_next_run_calculation():
    zone = __import__("zoneinfo").ZoneInfo("Africa/Douala")  # UTC+1, no daylight saving
    now = datetime(2026, 12, 15, 10, 0, tzinfo=zone).astimezone(timezone.utc)  # a Tuesday
    daily = BackupSchedule(enabled=True, frequency="DAILY", time_of_day="02:00", timezone="Africa/Douala")
    assert service.next_run(daily, now).astimezone(zone) == datetime(2026, 12, 16, 2, 0, tzinfo=zone)
    later_today = BackupSchedule(enabled=True, frequency="DAILY", time_of_day="23:15", timezone="Africa/Douala")
    assert service.next_run(later_today, now).astimezone(zone) == datetime(2026, 12, 15, 23, 15, tzinfo=zone)
    weekly = BackupSchedule(enabled=True, frequency="WEEKLY", time_of_day="02:00", weekday=1, timezone="Africa/Douala")
    assert service.next_run(weekly, now).astimezone(zone) == datetime(2026, 12, 22, 2, 0, tzinfo=zone)
    monthly = BackupSchedule(enabled=True, frequency="MONTHLY", time_of_day="02:00", day_of_month=1, timezone="Africa/Douala")
    assert service.next_run(monthly, now).astimezone(zone) == datetime(2027, 1, 1, 2, 0, tzinfo=zone)
    assert service.next_run(BackupSchedule(enabled=False), now) is None


def test_scheduled_backup_waits_for_download_and_notifies(client, env, monkeypatch):
    headers = env["admin"]
    notified = env["events"]
    with env["engine"].begin() as conn:
        conn.execute(
            text("UPDATE backup_schedules SET enabled = true, frequency = 'DAILY', time_of_day = '02:00', "
                 "timezone = 'Africa/Douala', keep_count = 3, next_run_at = :due WHERE id = 1"),
            {"due": datetime.now(timezone.utc) - timedelta(minutes=1)},
        )

    backup_id = client.portal.call(service.run_due_schedule)
    assert backup_id, "a due schedule starts a backup"
    assert client.portal.call(service.run_due_schedule) is None  # claimed once only

    backup = _wait_ready(client, headers, backup_id)
    assert backup["status"] == "READY" and backup["kind"] == "SCHEDULED"
    for _ in range(40):
        if notified:
            break
        time.sleep(0.25)
    assert notified == [(backup_id, "READY")]

    listing = client.get("/api/v1/platform/backups", headers=headers).json()
    assert backup_id in [row["id"] for row in listing["waiting"]]
    assert datetime.fromisoformat(listing["schedule"]["next_run_at"]) > datetime.now(timezone.utc)

    assert client.get(f"/api/v1/platform/backups/{backup_id}/download", headers=headers).status_code == 200
    done = client.post(f"/api/v1/platform/backups/{backup_id}/downloaded", headers=headers).json()
    assert done["status"] == "DOWNLOADED"
    for _ in range(40):
        if (backup_id, "DOWNLOADED") in notified:
            break
        time.sleep(0.25)
    assert notified == [(backup_id, "READY"), (backup_id, "DOWNLOADED")]  # emailed: ready, then deleted
    listing = client.get("/api/v1/platform/backups", headers=headers).json()
    assert backup_id not in [row["id"] for row in listing["waiting"]]
