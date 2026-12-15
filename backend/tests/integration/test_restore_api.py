"""Database restore. Restores only ever go into a throwaway database, never the test database."""

import time
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.security import create_access_token
from app.modules.backups import restore, service
from app.modules.maintenance import service as maintenance
from tests.integration.test_backups_api import _engine, _ready, _wait_ready, env  # noqa: F401  (env is a fixture)


def _tools() -> bool:
    try:
        for tool in ("pg_dump", "pg_restore", "psql"):
            service.pg_tool(tool)
        return _ready()
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _tools(), reason="database or PostgreSQL client tools not available")
STATUS = "/api/v1/platform/backups/restore/status"


@pytest.fixture
def throwaway(monkeypatch):
    """An empty database the restore writes into, dropped afterwards."""
    name = f"cbs_restore_test_{uuid.uuid4().hex[:8]}"
    main = make_url(settings.DATABASE_URL)
    assert name != main.database
    target = main.set(database=name).render_as_string(hide_password=False)
    server = create_engine(
        main.set(drivername="postgresql+psycopg", database="postgres").render_as_string(hide_password=False),
        isolation_level="AUTOCOMMIT",
    )
    with server.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))

    status_file = service.backup_dir() / restore.STATUS_FILE
    saved_status = status_file.read_bytes() if status_file.exists() else None
    status_file.unlink(missing_ok=True)  # start from "no restore yet"; put back afterwards
    before = {path.name for path in service.backup_dir().iterdir()}
    monkeypatch.setattr(restore, "target_database_url", lambda: target)
    monkeypatch.setattr(restore, "_status", None)
    yield target

    deadline = time.time() + 120
    while restore.is_running() and time.time() < deadline:
        time.sleep(0.5)
    maintenance.set_restore_in_progress(False)
    for path in service.backup_dir().iterdir():  # safety backups of the throwaway database
        if path.name not in before and path.name.startswith((restore.SNAPSHOT_PREFIX, restore.UPLOAD_PREFIX)):
            path.unlink(missing_ok=True)
    if saved_status is None:
        status_file.unlink(missing_ok=True)
    else:
        status_file.write_bytes(saved_status)
    restore._status = None
    with server.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    server.dispose()


@pytest.fixture
def audit_cleanup(env):  # noqa: F811
    with env["engine"].connect() as conn:
        start = conn.execute(text("SELECT coalesce(max(id), 0) FROM authorization_audit_logs")).scalar_one()
    yield
    with env["engine"].begin() as conn:
        conn.execute(
            text("DELETE FROM authorization_audit_logs WHERE id > :id AND action LIKE 'PLATFORM_DATABASE_RESTORE%'"),
            {"id": start},
        )


def _wait_restore(client, headers, timeout=300):
    deadline = time.time() + timeout
    while time.time() < deadline:
        body = client.get(STATUS, headers=headers).json()
        if body["state"] != "running":
            return body
        time.sleep(0.5)
    raise AssertionError("restore did not finish")


def test_restore_from_waiting_backup_into_a_fresh_database(client, env, throwaway, audit_cleanup):  # noqa: F811
    headers = env["admin"]
    created = client.post("/api/v1/platform/backups", headers=headers)
    assert created.status_code == 202, created.text
    backup = _wait_ready(client, headers, created.json()["id"])
    assert backup["status"] == "READY", backup

    unconfirmed = client.post(f"/api/v1/platform/backups/{backup['id']}/restore", headers=headers, json={"confirm": "yes"})
    assert unconfirmed.status_code == 400 and unconfirmed.json()["error"]["code"] == "RESTORE_NOT_CONFIRMED"

    started = client.post(
        f"/api/v1/platform/backups/{backup['id']}/restore",
        headers=headers,
        json={"confirm": "RESTORE", "reason": "automated test"},
    )
    assert started.status_code == 202, started.text
    assert started.json()["state"] == "running"

    # While it runs only the status endpoint answers.
    if client.get(STATUS, headers=headers).json()["state"] == "running":
        blocked = client.get("/api/v1/platform/backups", headers=headers)
        assert blocked.status_code in (200, 503)  # it may already have finished
        if blocked.status_code == 503:
            assert blocked.json()["error"]["details"]["restoring"] is True

    result = _wait_restore(client, headers)
    assert result["state"] == "done", result
    assert result["database_changed"] is True and result["rolled_back"] is False
    steps = {step["key"]: step["status"] for step in result["steps"]}
    assert steps == {"validate": "done", "snapshot": "done", "restore": "done", "migrate": "skipped", "finalize": "done"}
    summary = result["summary"]
    assert summary["tables"] > 50 and summary["revision_now"] == summary["revision_restored"]
    assert summary["safety_backup"]["filename"].startswith("edusphere-db-before-restore-")

    with env["engine"].connect() as conn:
        users = conn.execute(text("SELECT count(*) FROM users")).scalar_one()
    assert summary["counts"]["users"] == users  # same data as the database that was backed up

    copy = create_engine(make_url(throwaway).set(drivername="postgresql+psycopg"))
    with copy.connect() as conn:
        kinds = conn.execute(text("SELECT kind FROM database_backups WHERE status = 'READY'")).scalars().all()
        audited = conn.execute(
            text("SELECT count(*) FROM authorization_audit_logs WHERE action = 'PLATFORM_DATABASE_RESTORE' AND reason = 'automated test'")
        ).scalar_one()
    copy.dispose()
    assert "PRE_RESTORE" in kinds and audited == 1
    assert not maintenance.restore_in_progress()
    # The backup restored from is still waiting on the real server.
    assert client.get(f"/api/v1/platform/backups/{backup['id']}", headers=headers).json()["status"] == "READY"


def test_upload_that_is_not_a_backup_is_refused(client, env, throwaway, audit_cleanup):  # noqa: F811
    headers = env["admin"]
    files = {"file": ("notes.dump", b"this is not a database backup" * 100, "application/octet-stream")}
    response = client.post("/api/v1/platform/backups/restore", headers=headers, files=files, data={"confirm": "RESTORE"})
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "RESTORE_INVALID_FILE"
    assert not any(path.name.startswith(restore.UPLOAD_PREFIX) for path in service.backup_dir().iterdir())
    assert client.get(STATUS, headers=headers).json()["state"] == "idle"

    missing_confirm = client.post("/api/v1/platform/backups/restore", headers=headers, files=files)
    assert missing_confirm.status_code == 400
    assert missing_confirm.json()["error"]["code"] == "RESTORE_NOT_CONFIRMED"


def test_restore_is_platform_admin_only(client, env):  # noqa: F811
    assert client.get(STATUS).status_code == 401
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
    assert client.get(STATUS, headers=headers).status_code == 403
    files = {"file": ("x.dump", b"PGDMP", "application/octet-stream")}
    assert client.post("/api/v1/platform/backups/restore", headers=headers, files=files, data={"confirm": "RESTORE"}).status_code == 403
    assert client.post("/api/v1/platform/backups/1/restore", headers=headers, json={"confirm": "RESTORE"}).status_code == 403
