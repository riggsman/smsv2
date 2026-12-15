"""Database restore from a backup made by this platform (pg_dump custom format).

How a restore runs (one at a time, platform SUPER_ADMIN only):

1. validate   the file is a pg_dump archive of this application (alembic_version,
              schools and users tables) whose schema version this code knows.
2. snapshot   a safety backup of the current database (kind PRE_RESTORE). After a
              successful restore it waits in the backups list, so the restore can be
              undone by restoring it.
3. restore    every other connection to the database is closed and, in ONE
              transaction, the public schema is dropped, recreated and loaded from
              the archive (pg_restore -> psql --single-transaction). Any error rolls
              the whole transaction back: the database is then exactly as before.
4. migrate    an older backup is brought up to the current schema (alembic upgrade).
              If that fails the safety backup is restored automatically.
5. finalize   the backups list and schedule kept on this server are carried over,
              backup rows whose files no longer exist are closed, the restore is
              audited and platform administrators are notified.

While it runs the API answers 503 MAINTENANCE_MODE to everyone (see
``restore_gate``), so nothing writes to the database being replaced; only the
status endpoint, which reads no database, keeps answering.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.modules.backups import service
from app.modules.backups.service import BackupError, backup_dir, connection_args, pg_tool
from app.modules.maintenance import service as maintenance

logger = logging.getLogger(__name__)

EVENT = "restore:updated"
STATUS_FILE = "restore-status.json"
SNAPSHOT_PREFIX = "pre-restore-"
UPLOAD_PREFIX = "restore-upload-"
REQUIRED_TABLES = ("alembic_version", "schools", "users")
STEPS = (
    ("validate", "Checking the backup file"),
    ("snapshot", "Saving a safety backup of the current data"),
    ("restore", "Restoring the data"),
    ("migrate", "Updating the database structure"),
    ("finalize", "Finishing"),
)
COUNTED_TABLES = ("schools", "users", "students")
BACKEND_DIR = Path(__file__).resolve().parents[3]

_lock = asyncio.Lock()
_tasks: set[asyncio.Task] = set()


class RestoreError(RuntimeError):
    pass




def _now() -> datetime:
    return datetime.now(timezone.utc)


def target_database_url() -> str:
    """The database a restore replaces (tests point this at a throwaway database)."""
    return settings.DATABASE_URL


def _sync_url(url: str) -> str:
    return make_url(url).set(drivername="postgresql+psycopg").render_as_string(hide_password=False)


# --- Status (kept in memory and in the backup folder, so a page reload sees the result) ---


@dataclass
class RestoreStatus:
    id: Optional[str] = None
    state: str = "idle"  # idle | running | done | failed
    step: Optional[str] = None
    steps: list[dict] = field(default_factory=list)
    source: Optional[dict] = None
    started_by: Optional[int] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    message: Optional[str] = None
    error: Optional[str] = None
    rolled_back: bool = False
    database_changed: bool = False
    summary: Optional[dict] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "state": self.state,
            "step": self.step,
            "steps": self.steps,
            "source": self.source,
            "started_by": self.started_by,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "message": self.message,
            "error": self.error,
            "rolled_back": self.rolled_back,
            "database_changed": self.database_changed,
            "summary": self.summary,
            "running": self.state == "running",
        }


_status: Optional[RestoreStatus] = None


def _status_path() -> Path:
    return backup_dir() / STATUS_FILE


def _save() -> None:
    if _status is None:
        return
    try:
        _status_path().write_text(json.dumps(_status.to_dict()), encoding="utf-8")
    except OSError as exc:
        logger.warning("Could not save the restore status: %s", exc)


def current_status() -> RestoreStatus:
    """The last restore, loaded from disk once; a restore cut short by a restart is failed."""
    global _status
    if _status is None:
        _status = RestoreStatus()
        try:
            data = json.loads(_status_path().read_text(encoding="utf-8"))
            data.pop("running", None)
            _status = RestoreStatus(**data)
        except (OSError, ValueError, TypeError):
            pass
        if _status.state == "running" and not _lock.locked():
            _status.state = "failed"
            _status.error = "The restore was interrupted by a server restart."
            _status.message = (
                "The restore was interrupted. Check the data; if anything is wrong, restore the "
                "safety backup taken before it."
            )
            _status.finished_at = _now().isoformat()
            _save()
    return _status


def is_running() -> bool:
    return _lock.locked() or current_status().state == "running"


def _set_step(key: str, state: str) -> None:
    status = current_status()
    for step in status.steps:
        if step["key"] == key:
            step["status"] = state
            if state == "running":
                step["started_at"] = _now().isoformat()
            elif state in ("done", "failed", "skipped"):
                step["finished_at"] = _now().isoformat()
    if state == "running":
        status.step = key
    _save()


async def _broadcast(admin_ids: list[int]) -> None:
    try:
        from app.modules.notifications.socket_server import sio

        payload = current_status().to_dict()
        for user_id in admin_ids:
            await sio.emit(EVENT, payload, room=f"user_{user_id}")
    except Exception as exc:
        logger.info("Restore update not broadcast: %s", exc)


# --- Archive checks ---------------------------------------------------------------------------


@dataclass
class ArchiveInfo:
    tables: list[str]
    entries: int
    created_at: Optional[str]
    dumped_from: Optional[str]
    revision: Optional[str]


def _run(command: list[str], env: dict, timeout: int) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(command, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RestoreError(f"{Path(command[0]).stem} took too long and was stopped")
    except OSError as exc:
        raise RestoreError(f"{Path(command[0]).stem} could not be started: {exc}")


def _last_error(stderr: str, fallback: str) -> str:
    lines = [line.strip() for line in (stderr or "").splitlines() if line.strip()]
    errors = [line for line in lines if "ERROR" in line or "error:" in line or "FATAL" in line]
    return (errors[0] if errors else (lines[-1] if lines else fallback))[:1000]


def inspect_archive(path: Path) -> ArchiveInfo:
    """Blocking: read the archive's table of contents. Raises RestoreError when unusable."""
    try:
        tool = pg_tool("pg_restore")
    except BackupError as exc:
        raise RestoreError(str(exc))
    listing = _run([tool, "--list", str(path)], env=dict(os.environ), timeout=300)
    if listing.returncode != 0:
        detail = _last_error(listing.stderr, "unreadable file")
        if "unsupported version" in detail:
            raise RestoreError(
                "This backup was made by a newer PostgreSQL version than the server's restore tool."
            )
        raise RestoreError("This file is not a database backup made by EduSphere (pg_dump custom format).")

    tables = sorted(set(re.findall(r"^\d+; \d+ \d+ TABLE public (\S+) ", listing.stdout, re.MULTILINE)))
    missing = [name for name in REQUIRED_TABLES if name not in tables]
    if missing:
        raise RestoreError("This backup is not an EduSphere database backup (tables missing: " + ", ".join(missing) + ").")
    created = re.search(r"^;\s+Archive created at (.+)$", listing.stdout, re.MULTILINE)
    source = re.search(r"^;\s+Dumped from database version: (.+)$", listing.stdout, re.MULTILINE)
    entries = re.search(r"^;\s+TOC Entries: (\d+)$", listing.stdout, re.MULTILINE)

    data = _run(
        [tool, "--data-only", "--table=alembic_version", "--file=-", str(path)],
        env=dict(os.environ),
        timeout=300,
    )
    match = re.search(r"^COPY public\.alembic_version .*?;\n(\w+)\n", data.stdout or "", re.MULTILINE)
    return ArchiveInfo(
        tables=tables,
        entries=int(entries.group(1)) if entries else len(tables),
        created_at=created.group(1).strip() if created else None,
        dumped_from=source.group(1).strip() if source else None,
        revision=match.group(1) if match else None,
    )


def _script_directory():
    from alembic.script import ScriptDirectory

    return ScriptDirectory(str(BACKEND_DIR / "alembic"))


def check_revision(revision: Optional[str]) -> None:
    if not revision:
        raise RestoreError("This backup has no schema version (alembic_version is empty).")
    try:
        found = _script_directory().get_revision(revision)
    except Exception:
        found = None
    if found is None:
        raise RestoreError(
            f"This backup comes from a newer version of EduSphere (schema {revision}). "
            "Update the platform before restoring it."
        )


def validate_file(path: Path) -> ArchiveInfo:
    """Blocking: everything the restore needs to know before touching the database."""
    info = inspect_archive(path)
    check_revision(info.revision)
    return info


# --- Steps -----------------------------------------------------------------------------------


def _load_archive(archive: Path, database_url: str) -> None:
    """Blocking: replace the public schema with the archive, all or nothing.

    psql runs, in one transaction: drop and recreate the schema, then the SQL that
    pg_restore makes from the archive. pg_restore writes the final COMMIT only once
    it has read the whole archive, and psql stops at the first error; in every
    other case the connection closes without COMMIT and PostgreSQL rolls back,
    including the drop. The database is then exactly as before.
    """
    args, env = connection_args(database_url)
    # Fail instead of waiting forever if something still holds a table.
    env["PGOPTIONS"] = "-c lock_timeout=60000 -c statement_timeout=0 -c client_min_messages=error"
    psql = [pg_tool("psql"), *args, "--no-psqlrc", "--quiet", "--set", "ON_ERROR_STOP=1", "--file", "-"]
    producer_command = [
        pg_tool("pg_restore"), "--single-transaction", "--exit-on-error",
        "--no-owner", "--no-privileges", "--file=-", str(archive),
    ]
    prefix = (
        b"BEGIN;\n"
        b"DROP SCHEMA IF EXISTS public CASCADE;\n"
        b"CREATE SCHEMA public;\n"
        b"GRANT USAGE ON SCHEMA public TO PUBLIC;\n"
    )
    deadline = time.monotonic() + settings.BACKUP_TIMEOUT_SECONDS
    with tempfile.TemporaryFile() as psql_errors, tempfile.TemporaryFile() as restore_errors:
        consumer = subprocess.Popen(psql, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=psql_errors, env=env)
        producer = subprocess.Popen(producer_command, stdout=subprocess.PIPE, stderr=restore_errors)
        timed_out = False
        try:
            consumer.stdin.write(prefix)
            while True:
                chunk = producer.stdout.read(1024 * 1024)
                if not chunk:
                    break
                consumer.stdin.write(chunk)
                if time.monotonic() > deadline:
                    timed_out = True
                    break
        except (BrokenPipeError, OSError):
            pass  # psql stopped on an error: reported below
        finally:
            if timed_out:
                producer.kill()
                consumer.kill()
            producer.stdout.close()
            producer.wait()
            try:
                consumer.stdin.close()
            except OSError:
                pass
            try:
                consumer.wait(timeout=max(60, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                consumer.kill()
                consumer.wait()
                timed_out = True
        psql_errors.seek(0)
        restore_errors.seek(0)
        psql_stderr = psql_errors.read().decode("utf-8", "replace")
        producer_stderr = restore_errors.read().decode("utf-8", "replace")
    if timed_out:
        raise RestoreError("The restore took too long and was stopped. Nothing was changed.")
    if producer.returncode != 0:
        raise RestoreError("The backup file could not be read to the end: " + _last_error(producer_stderr, "pg_restore failed"))
    if consumer.returncode != 0:
        raise RestoreError(_last_error(psql_stderr, "psql failed"))


def _migrate(database_url: str) -> None:
    """Blocking: alembic upgrade head against the restored database."""
    env = dict(os.environ, DATABASE_URL=database_url, DATABASE_SYNC_URL=_sync_url(database_url))
    result = _run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, timeout=settings.BACKUP_TIMEOUT_SECONDS)
    if result.returncode != 0:
        raise RestoreError(_last_error(result.stderr, "alembic upgrade failed"))


@dataclass
class _Kept:
    """What belongs to this server rather than to the data, carried over the restore."""

    waiting: list[dict]
    schedule: Optional[dict]
    admin_ids: list[int]
    revision: Optional[str]


BACKUP_COLUMNS = (
    "kind", "status", "filename", "storage_key", "size_bytes", "sha256", "error", "created_by",
    "created_at", "started_at", "completed_at", "downloaded_at", "downloaded_by", "deleted_at",
)
SCHEDULE_COLUMNS = (
    "enabled", "frequency", "time_of_day", "weekday", "day_of_month", "timezone", "keep_count",
    "last_run_at", "updated_by", "updated_at",
)


async def _read_kept(engine) -> _Kept:
    waiting: list[dict] = []
    schedule = None
    admin_ids: list[int] = []
    revision = None
    async with engine.connect() as conn:
        for query, apply in (
            (
                "SELECT " + ", ".join(BACKUP_COLUMNS) + " FROM database_backups WHERE status = 'READY'",
                lambda rows: waiting.extend(dict(row._mapping) for row in rows),
            ),
            ("SELECT " + ", ".join(SCHEDULE_COLUMNS) + " FROM backup_schedules WHERE id = 1", None),
            (
                "SELECT id FROM users WHERE user_type = 'PLATFORM' AND role = 'SUPER_ADMIN' AND status = 'ACTIVE'",
                lambda rows: admin_ids.extend(row[0] for row in rows),
            ),
            ("SELECT version_num FROM alembic_version", None),
        ):
            try:
                async with conn.begin():
                    rows = (await conn.execute(text(query))).all()
            except Exception:
                continue  # table missing (an empty or very old database)
            if query.startswith("SELECT version_num"):
                revision = rows[0][0] if rows else None
            elif "backup_schedules" in query:
                schedule = dict(rows[0]._mapping) if rows else None
            else:
                apply(rows)
    return _Kept(waiting=waiting, schedule=schedule, admin_ids=admin_ids, revision=revision)


async def _close_other_connections(engine, is_main: bool) -> int:
    if is_main:
        from app.core.database import engine as main_engine

        await main_engine.dispose()
    try:
        async with engine.begin() as conn:
            result = await conn.execute(
                text(
                    "SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND pid <> pg_backend_pid()"
                )
            )
            return int(result.scalar() or 0)
    except Exception as exc:  # not allowed to: the lock timeout still protects the restore
        logger.warning("Could not close other database connections: %s", exc)
        return 0


async def _finalize(engine, kept: _Kept, snapshot: Optional[dict], user_id: Optional[int], reason: Optional[str], source: dict) -> dict:
    """Carry the server's own backup bookkeeping over the restored data; returns counts."""
    now = _now()
    async with engine.begin() as conn:
        users = set((await conn.execute(text("SELECT id FROM users"))).scalars().all())

        def person(value):
            return value if value in users else None

        # Backup rows from the restored data describe files of that time.
        kept_keys = {row["storage_key"] for row in kept.waiting if row.get("storage_key")}
        if kept_keys:
            await conn.execute(
                text("DELETE FROM database_backups WHERE storage_key = ANY(:keys)"), {"keys": list(kept_keys)}
            )
        restored = (
            await conn.execute(
                text("SELECT id, status, storage_key, filename FROM database_backups WHERE status IN ('READY', 'PENDING', 'RUNNING')")
            )
        ).all()
        for row_id, status, key, filename in restored:
            exists = bool(key) and (backup_dir() / key).exists() and status == "READY"
            if exists:
                continue
            if status != "READY" and source.get("kind") == "upload" and filename and filename == source.get("filename"):
                # The backup being restored: it was running inside its own dump, but it
                # finished and its file was downloaded (it was just uploaded).
                await conn.execute(
                    text(
                        "UPDATE database_backups SET status = 'DOWNLOADED', storage_key = NULL, error = NULL, "
                        "completed_at = COALESCE(completed_at, started_at, :now), downloaded_at = COALESCE(downloaded_at, :now), "
                        "deleted_at = :now WHERE id = :id"
                    ),
                    {"now": now, "id": row_id},
                )
                continue
            await conn.execute(
                text(
                    "UPDATE database_backups SET status = :status, storage_key = NULL, deleted_at = :now, "
                    "completed_at = COALESCE(completed_at, :now), error = COALESCE(error, :error) WHERE id = :id"
                ),
                {
                    "status": "EXPIRED" if status == "READY" else "FAILED",
                    "now": now,
                    "error": None if status == "READY" else "Was still running when the restored backup was taken",
                    "id": row_id,
                },
            )

        insert = text(
            "INSERT INTO database_backups (" + ", ".join(BACKUP_COLUMNS) + ") VALUES ("
            + ", ".join(":" + column for column in BACKUP_COLUMNS) + ") RETURNING id"
        )
        for row in kept.waiting:
            values = dict(row, created_by=person(row.get("created_by")), downloaded_by=person(row.get("downloaded_by")))
            await conn.execute(insert, values)

        safety = None
        if snapshot:
            safety_id = (
                await conn.execute(
                    insert,
                    {
                        "kind": "PRE_RESTORE",
                        "status": "READY",
                        "filename": snapshot["filename"],
                        "storage_key": snapshot["storage_key"],
                        "size_bytes": snapshot["size_bytes"],
                        "sha256": snapshot["sha256"],
                        "error": None,
                        "created_by": person(user_id),
                        "created_at": snapshot["created_at"],
                        "started_at": snapshot["created_at"],
                        "completed_at": snapshot["completed_at"],
                        "downloaded_at": None,
                        "downloaded_by": None,
                        "deleted_at": None,
                    },
                )
            ).scalar()
            safety = {"id": safety_id, "filename": snapshot["filename"], "size_bytes": snapshot["size_bytes"]}

        # The schedule is this server's setting, not part of the data.
        if kept.schedule:
            from app.db.models.backups import BackupSchedule

            schedule = BackupSchedule(id=1, **kept.schedule)
            next_at = service.next_run(schedule, now)
            values = dict(kept.schedule, updated_by=person(kept.schedule.get("updated_by")), next_run_at=next_at)
            assignments = ", ".join(f"{column} = :{column}" for column in values)
            changed = await conn.execute(text(f"UPDATE backup_schedules SET {assignments} WHERE id = 1"), values)
            if changed.rowcount == 0:
                columns = ", ".join(values)
                await conn.execute(
                    text(f"INSERT INTO backup_schedules (id, {columns}) VALUES (1, " + ", ".join(":" + c for c in values) + ")"),
                    values,
                )

        await conn.execute(
            text(
                "INSERT INTO authorization_audit_logs (actor_id, action, entity_type, entity_id, new_value, reason) "
                "VALUES (:actor, 'PLATFORM_DATABASE_RESTORE', 'database', :entity, CAST(:value AS JSONB), :reason)"
            ),
            {
                "actor": person(user_id),
                "entity": str(source.get("backup_id") or source.get("filename") or "upload")[:100],
                "value": json.dumps({"source": source, "safety_backup": safety}),
                "reason": reason,
            },
        )

        counts = {}
        for table in COUNTED_TABLES:
            try:
                async with conn.begin_nested():
                    counts[table] = int((await conn.execute(text(f"SELECT count(*) FROM {table}"))).scalar() or 0)
            except Exception:
                counts[table] = None
        maintenance_on = (
            await conn.execute(text("SELECT value FROM platform_settings WHERE key = 'maintenance_mode'"))
        ).scalar()
    return {"counts": counts, "safety_backup": safety, "maintenance_mode": (maintenance_on or "").lower() == "true"}


async def _notify(engine, title: str, body: str, data: dict) -> None:
    """Platform notification in the restored database (in-app, plus email per settings)."""
    if engine is not None and target_database_url() != settings.DATABASE_URL:
        return  # a test database: no notifications
    try:
        from app.core.database import AsyncSessionLocal
        from app.modules.invitations.service import create_platform_notifications, emit_platform_notifications

        async with AsyncSessionLocal() as db:
            rows = await create_platform_notifications(
                db, event_type="DATABASE_RESTORED", title=title, body=body, data=data, system_event=True
            )
            await db.commit()
            await emit_platform_notifications(rows)
    except Exception:
        logger.exception("Could not notify platform administrators about the restore")


# --- The job ------------------------------------------------------------------------------------


def _snapshot(database_url: str) -> dict:
    stamp = _now()
    key = f"{SNAPSHOT_PREFIX}{uuid.uuid4().hex}.dump"
    target = backup_dir() / key
    partial = target.with_suffix(".part")
    try:
        service._run_pg_dump(partial, database_url)
    except BackupError as exc:
        partial.unlink(missing_ok=True)
        raise RestoreError(f"The safety backup could not be made: {exc}")
    sha = service._checksum(partial)
    partial.replace(target)
    return {
        "storage_key": key,
        "filename": f"edusphere-db-before-restore-{stamp:%Y%m%d-%H%M%S}.dump",
        "size_bytes": target.stat().st_size,
        "sha256": sha,
        "created_at": stamp,
        "completed_at": _now(),
    }


def _remove(path: Optional[Path]) -> None:
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("Could not delete %s: %s", path.name, exc)


async def start_restore(
    archive: Path,
    *,
    info: ArchiveInfo,
    source: dict,
    user_id: int,
    reason: Optional[str],
    delete_archive: bool,
) -> RestoreStatus:
    """Begin a restore in the background. The archive has been validated already."""
    global _status
    if is_running():
        raise RestoreError("A restore is already running.")
    await _lock.acquire()
    _status = RestoreStatus(
        id=uuid.uuid4().hex,
        state="running",
        steps=[{"key": key, "label": label, "status": "pending"} for key, label in STEPS],
        source={**source, "archive_created_at": info.created_at, "revision": info.revision, "tables": len(info.tables)},
        started_by=user_id,
        started_at=_now().isoformat(),
        message="Restore started.",
    )
    _set_step("validate", "done")
    task = asyncio.create_task(_run_restore(archive, info, user_id, reason, delete_archive))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return _status


async def _run_restore(archive: Path, info: ArchiveInfo, user_id: int, reason: Optional[str], delete_archive: bool) -> None:
    status = current_status()
    url = target_database_url()
    is_main = url == settings.DATABASE_URL
    engine = create_async_engine(url, poolclass=NullPool)
    started = time.monotonic()
    snapshot: Optional[dict] = None
    kept = _Kept(waiting=[], schedule=None, admin_ids=[user_id], revision=None)
    loaded = False
    try:
        kept = await _read_kept(engine)
        if user_id not in kept.admin_ids:
            kept.admin_ids.append(user_id)

        maintenance.set_restore_in_progress(True)
        await maintenance.broadcast_state(maintenance.MaintenanceState(True, maintenance.RESTORE_MESSAGE))
        await _broadcast(kept.admin_ids)

        _set_step("snapshot", "running")
        await _broadcast(kept.admin_ids)
        snapshot = await asyncio.to_thread(_snapshot, url)
        _set_step("snapshot", "done")

        _set_step("restore", "running")
        await _broadcast(kept.admin_ids)
        closed = await _close_other_connections(engine, is_main)
        if closed:
            logger.info("Closed %s database connection(s) before the restore", closed)
        await asyncio.to_thread(_load_archive, archive, url)
        loaded = True
        status.database_changed = True
        _set_step("restore", "done")

        head = _script_directory().get_current_head()
        if info.revision == head:
            _set_step("migrate", "skipped")
        else:
            _set_step("migrate", "running")
            await _broadcast(kept.admin_ids)
            await asyncio.to_thread(_migrate, url)
            _set_step("migrate", "done")

        _set_step("finalize", "running")
        await _broadcast(kept.admin_ids)
        result = await _finalize(engine, kept, snapshot, user_id, reason, status.source or {})
        snapshot = None  # now owned by its PRE_RESTORE row
        _set_step("finalize", "done")

        status.state = "done"
        status.summary = {
            "duration_seconds": round(time.monotonic() - started, 1),
            "tables": len(info.tables),
            "archive_created_at": info.created_at,
            "dumped_from": info.dumped_from,
            "revision_before": kept.revision,
            "revision_restored": info.revision,
            "revision_now": head,
            "migrated": info.revision != head,
            "counts": result["counts"],
            "safety_backup": result["safety_backup"],
            "maintenance_mode": result["maintenance_mode"],
        }
        status.message = "The database was restored successfully."
    except Exception as exc:
        logger.exception("Database restore failed")
        error = str(exc) if isinstance(exc, (RestoreError, BackupError)) else "Unexpected error. See the server log."
        status.state = "failed"
        status.error = error[:1000]
        if status.step:
            _set_step(status.step, "failed")
        if not loaded:
            status.message = "The restore failed. Nothing was changed: the data is exactly as before."
            status.database_changed = False
        elif snapshot:
            # Restored but not usable (migration or bookkeeping failed): put the old data back.
            try:
                await asyncio.to_thread(_load_archive, backup_dir() / snapshot["storage_key"], url)
                status.rolled_back = True
                status.database_changed = False
                status.message = "The restore failed and was undone: the data is exactly as before."
            except Exception as rollback_error:
                logger.exception("Rolling back the restore failed")
                status.message = (
                    "The restore failed and the previous data could not be put back automatically "
                    f"({rollback_error}). Restore the safety backup {snapshot['filename']} "
                    f"(kept on the server as {snapshot['storage_key']})."
                )
                snapshot["keep"] = True
        if snapshot and not snapshot.get("keep"):
            _remove(backup_dir() / snapshot["storage_key"])
    finally:
        status.finished_at = _now().isoformat()
        status.step = None if status.state == "done" else status.step
        _save()
        await engine.dispose()
        if is_main:
            from app.core.database import engine as main_engine

            await main_engine.dispose()
        maintenance.set_restore_in_progress(False)
        if delete_archive:
            _remove(archive)
        _lock.release()
        await _broadcast(kept.admin_ids)
        try:
            from app.core.database import AsyncSessionLocal

            async with AsyncSessionLocal() as db:
                await maintenance.broadcast_state(await maintenance.maintenance_state(db, fresh=True))
        except Exception:
            logger.info("Maintenance state not broadcast after the restore")
        if status.state == "done":
            safety = (status.summary or {}).get("safety_backup") or {}
            await _notify(
                engine,
                "Database restored",
                f"The database was restored from {(status.source or {}).get('filename') or 'a backup'}. "
                f"A safety backup of the previous data ({safety.get('filename', 'not available')}) is waiting "
                "in Platform > Database backups.",
                {"link": "/platform/backups"},
            )
        elif status.database_changed:
            await _notify(engine, "Database restore failed", status.message or "", {"link": "/platform/backups"})


# --- Uploads ----------------------------------------------------------------------------------


def upload_path() -> Path:
    return backup_dir() / f"{UPLOAD_PREFIX}{uuid.uuid4().hex}.dump"
