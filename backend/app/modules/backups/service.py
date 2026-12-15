"""Database backups: run pg_dump, keep the file until it is downloaded, then delete it.

On-demand (MANUAL) backups are downloaded by the browser that asked for them as
soon as they are ready; the browser then confirms and the file is deleted. If
nobody downloads it, it is removed after BACKUP_MANUAL_TTL_HOURS.

SCHEDULED backups run on the configured schedule even when nobody is signed in.
Platform administrators get a platform notification (in-app, kept until they
sign in, plus email per the platform communication settings). The file stays
until an administrator downloads it and marks it as downloaded; only the newest
`keep_count` waiting backups are kept so the disk does not fill up.
"""

from __future__ import annotations

import asyncio
import glob
import hashlib
import logging
import os
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.db.models.backups import BackupSchedule, DatabaseBackup
from app.db.models.identity import User

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = ("PENDING", "RUNNING")
SCHEDULER_INTERVAL_SECONDS = 60
EVENT = "backup:updated"
_tasks: set[asyncio.Task] = set()
_notify_tasks: set[asyncio.Task] = set()


class BackupError(RuntimeError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message, "details": None})


# --- Files -------------------------------------------------------------------------------


def backup_dir() -> Path:
    path = Path(settings.BACKUP_DIR)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[3] / path  # relative to the backend folder
    path.mkdir(parents=True, exist_ok=True)
    return path


def file_path(backup: DatabaseBackup) -> Optional[Path]:
    if not backup.storage_key:
        return None
    root = backup_dir().resolve()
    path = (root / backup.storage_key).resolve()
    if path.parent != root:  # never leave the backup folder
        return None
    return path


def _delete_file(backup: DatabaseBackup) -> None:
    path = file_path(backup)
    try:
        if path and path.exists():
            path.unlink()
    except OSError as exc:
        logger.warning("Could not delete backup file %s: %s", backup.storage_key, exc)


def disk_usage() -> dict:
    try:
        usage = shutil.disk_usage(backup_dir())
        return {"total_bytes": usage.total, "free_bytes": usage.free}
    except OSError:
        return {"total_bytes": None, "free_bytes": None}


# --- pg_dump -----------------------------------------------------------------------------


def pg_tool(name: str) -> str:
    """Path of a PostgreSQL client program (pg_dump, pg_restore)."""
    if name == "pg_dump" and settings.PG_DUMP_PATH:
        return settings.PG_DUMP_PATH
    if settings.PG_DUMP_PATH:  # same folder as the configured pg_dump
        sibling = Path(settings.PG_DUMP_PATH).with_name(name + Path(settings.PG_DUMP_PATH).suffix)
        if sibling.exists():
            return str(sibling)
    found = shutil.which(name)
    if found:
        return found
    if sys.platform == "win32":  # development machines: the PostgreSQL installer does not add it to PATH
        candidates = glob.glob(rf"C:\Program Files\PostgreSQL\*\bin\{name}.exe")
        if candidates:
            return max(candidates, key=lambda item: int(Path(item).parents[1].name) if Path(item).parents[1].name.isdigit() else 0)
    raise BackupError(f"{name} is not installed on the server")


def pg_dump_binary() -> str:
    return pg_tool("pg_dump")


def connection_args(database_url: Optional[str] = None) -> tuple[list[str], dict]:
    """Command-line connection options and environment (password) for a database URL."""
    url = make_url(database_url or settings.DATABASE_URL)
    args = [
        "--host", url.host or "localhost",
        "--port", str(url.port or 5432),
        "--username", url.username or "postgres",
        "--dbname", url.database,
    ]
    return args, dict(os.environ, PGPASSWORD=url.password or "")


def _run_pg_dump(target: Path, database_url: Optional[str] = None) -> None:
    """Blocking: write a compressed custom-format dump (restore with pg_restore)."""
    args, env = connection_args(database_url)
    command = [
        pg_dump_binary(),
        *args,
        "--format", "custom",
        "--no-owner",
        "--no-privileges",
        "--file", str(target),
    ]
    try:
        result = subprocess.run(
            command, env=env, capture_output=True, text=True, timeout=settings.BACKUP_TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired:
        raise BackupError("The backup took too long and was stopped")
    except OSError as exc:
        raise BackupError(f"pg_dump could not be started: {exc}")
    if result.returncode != 0:
        message = (result.stderr or "").strip().splitlines()
        raise BackupError(message[-1] if message else f"pg_dump failed (exit {result.returncode})")


def _checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# --- Running a backup --------------------------------------------------------------------


def backup_running() -> bool:
    """A backup task of this process is still running."""
    return any(not task.done() for task in _tasks)


def _restoring() -> bool:
    from app.modules.maintenance.service import restore_in_progress

    return restore_in_progress()


async def start_backup(db: AsyncSession, kind: str, user_id: Optional[int]) -> DatabaseBackup:
    """Create the record and run pg_dump in the background. One backup at a time."""
    if _restoring():
        raise _error(409, "RESTORE_IN_PROGRESS", "The database is being restored. Try again when it is finished.")
    running = await db.scalar(select(DatabaseBackup.id).where(DatabaseBackup.status.in_(ACTIVE_STATUSES)).limit(1))
    if running:
        raise _error(409, "BACKUP_IN_PROGRESS", "A backup is already being prepared. Try again when it is finished.")
    backup = DatabaseBackup(kind=kind, status="PENDING", created_by=user_id)
    db.add(backup)
    await db.flush()
    await db.commit()
    task = asyncio.create_task(run_backup(backup.id))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return backup


async def run_backup(backup_id: int) -> None:
    async with AsyncSessionLocal() as db:
        backup = await db.get(DatabaseBackup, backup_id)
        if backup is None or backup.status != "PENDING":
            return
        stamp = _now()
        backup.status = "RUNNING"
        backup.started_at = stamp
        backup.filename = f"edusphere-db-{stamp:%Y%m%d-%H%M%S}.dump"
        backup.storage_key = f"{uuid.uuid4().hex}.dump"
        await db.commit()
        await broadcast(db, backup)

        target = file_path(backup)
        partial = target.with_suffix(".part")
        try:
            await asyncio.to_thread(_run_pg_dump, partial)
            backup.sha256 = await asyncio.to_thread(_checksum, partial)
            partial.replace(target)
            backup.size_bytes = target.stat().st_size
            backup.status = "READY"
        except Exception as exc:
            logger.exception("Database backup %s failed", backup_id)
            backup.status = "FAILED"
            backup.error = str(exc)[:1000] if isinstance(exc, BackupError) else "The backup failed. See the server log."
            backup.storage_key = None
            try:
                partial.unlink(missing_ok=True)
            except OSError:
                pass
        backup.completed_at = _now()
        await db.commit()
        await broadcast(db, backup)

        if backup.kind == "SCHEDULED" and backup.status == "READY":
            await enforce_keep_count(db)
        notify_backup_event(backup.id, backup.status if backup.status in ("READY", "FAILED") else "FAILED", backup.created_by)


# --- Lifecycle -----------------------------------------------------------------------------


async def mark_downloaded(db: AsyncSession, backup: DatabaseBackup, user_id: int) -> None:
    _delete_file(backup)
    now = _now()
    backup.status = "DOWNLOADED"
    backup.downloaded_at = backup.downloaded_at or now
    backup.downloaded_by = user_id
    backup.deleted_at = now
    backup.storage_key = None


async def discard(db: AsyncSession, backup: DatabaseBackup, status: str = "DISCARDED") -> None:
    _delete_file(backup)
    backup.status = status if backup.status == "READY" else backup.status
    backup.deleted_at = _now()
    backup.storage_key = None


async def enforce_keep_count(db: AsyncSession) -> None:
    """Only the newest keep_count scheduled backups wait for download; older ones are removed."""
    schedule = await get_schedule(db)
    waiting = (
        await db.scalars(
            select(DatabaseBackup)
            .where(DatabaseBackup.kind == "SCHEDULED", DatabaseBackup.status == "READY")
            .order_by(DatabaseBackup.completed_at.desc(), DatabaseBackup.id.desc())
        )
    ).all()
    removed = waiting[max(1, schedule.keep_count):]
    for old in removed:
        await discard(db, old, "EXPIRED")
    await db.commit()
    for old in removed:
        notify_backup_event(old.id, "EXPIRED")


async def expire_stale(db: AsyncSession) -> int:
    """On-demand backups nobody downloaded in time are removed."""
    cutoff = _now() - timedelta(hours=settings.BACKUP_MANUAL_TTL_HOURS)
    stale = (
        await db.scalars(
            select(DatabaseBackup).where(
                DatabaseBackup.kind == "MANUAL",
                DatabaseBackup.status == "READY",
                DatabaseBackup.completed_at < cutoff,
            )
        )
    ).all()
    for backup in stale:
        await discard(db, backup, "EXPIRED")
    await db.commit()
    for backup in stale:
        notify_backup_event(backup.id, "EXPIRED")
    return len(stale)


async def sweep_orphans(db: AsyncSession, min_age: timedelta = timedelta(hours=1)) -> int:
    """Delete files in the backup folder that no waiting or running backup owns."""
    owned = set(
        (
            await db.scalars(
                select(DatabaseBackup.storage_key).where(
                    DatabaseBackup.storage_key.is_not(None),
                    DatabaseBackup.status.in_(("READY",) + ACTIVE_STATUSES),
                )
            )
        ).all()
    )
    owned |= {Path(key).with_suffix(".part").name for key in owned}
    cutoff = (_now() - min_age).timestamp()
    removed = 0
    for path in backup_dir().iterdir():
        if path.suffix not in (".dump", ".part") or path.name in owned:
            continue
        if path.name.startswith(("pre-restore-", "restore-upload-")) and _restoring():
            continue  # in use by the running restore
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
                removed += 1
        except OSError:
            pass
    return removed


async def fail_interrupted(db: AsyncSession) -> None:
    """Backups that were running when the server stopped will never finish."""
    rows = (await db.scalars(select(DatabaseBackup).where(DatabaseBackup.status.in_(ACTIVE_STATUSES)))).all()
    for backup in rows:
        _delete_file(backup)
        path = file_path(backup)
        if path:
            try:
                path.with_suffix(".part").unlink(missing_ok=True)
            except OSError:
                pass
        backup.status = "FAILED"
        backup.error = "Interrupted by a server restart"
        backup.storage_key = None
        backup.completed_at = _now()
    await db.commit()


# --- Schedule ------------------------------------------------------------------------------


async def get_schedule(db: AsyncSession) -> BackupSchedule:
    schedule = await db.get(BackupSchedule, 1)
    if schedule is None:
        schedule = BackupSchedule(id=1)
        db.add(schedule)
        await db.flush()
    return schedule


def next_run(schedule: BackupSchedule, after: datetime) -> Optional[datetime]:
    """Next time the schedule fires strictly after `after` (UTC), or None when disabled."""
    if not schedule.enabled:
        return None
    zone = ZoneInfo(schedule.timezone or "UTC")
    hour, minute = (int(part) for part in (schedule.time_of_day or "02:00").split(":"))
    local = after.astimezone(zone)
    candidate = local.replace(hour=hour, minute=minute, second=0, microsecond=0)

    if schedule.frequency == "WEEKLY":
        candidate += timedelta(days=(schedule.weekday - candidate.weekday()) % 7)
        if candidate <= local:
            candidate += timedelta(days=7)
    elif schedule.frequency == "MONTHLY":
        day = max(1, min(28, schedule.day_of_month))  # 28: exists in every month
        candidate = candidate.replace(day=day)
        if candidate <= local:
            month = candidate.month % 12 + 1
            year = candidate.year + (1 if candidate.month == 12 else 0)
            candidate = candidate.replace(year=year, month=month)
    else:  # DAILY
        if candidate <= local:
            candidate += timedelta(days=1)
    # Rebuild with the zone so a daylight-saving change between now and then is respected.
    candidate = candidate.replace(tzinfo=None).replace(tzinfo=zone)
    return candidate.astimezone(timezone.utc)


async def run_due_schedule() -> Optional[int]:
    """Start the scheduled backup if it is due. Returns the backup id when one was started."""
    async with AsyncSessionLocal() as db:
        schedule = await db.get(BackupSchedule, 1)
        if schedule is None or not schedule.enabled or schedule.next_run_at is None:
            return None
        now = _now()
        due = _aware(schedule.next_run_at)
        if due > now:
            return None
        # Claim this run: only the process whose update matches starts it.
        claimed = await db.execute(
            update(BackupSchedule)
            .where(BackupSchedule.id == 1, BackupSchedule.next_run_at == schedule.next_run_at)
            .values(next_run_at=next_run(schedule, now), last_run_at=now)
        )
        await db.commit()
        if claimed.rowcount != 1:
            return None
        try:
            backup = await start_backup(db, "SCHEDULED", None)
        except HTTPException:
            logger.info("Scheduled backup skipped: another backup is running")
            return None
        return backup.id


async def _seconds_until_next_check() -> float:
    """Wake at the scheduled minute itself (not up to a minute late), at least once a minute."""
    try:
        async with AsyncSessionLocal() as db:
            schedule = await db.get(BackupSchedule, 1)
            due = _aware(schedule.next_run_at) if schedule and schedule.enabled else None
    except Exception:
        return SCHEDULER_INTERVAL_SECONDS
    if due is None:
        return SCHEDULER_INTERVAL_SECONDS
    return max(1.0, min(SCHEDULER_INTERVAL_SECONDS, (due - _now()).total_seconds() + 0.5))


async def _scheduler_loop(stop: asyncio.Event) -> None:
    try:
        async with AsyncSessionLocal() as db:
            await fail_interrupted(db)
    except Exception:
        logger.exception("Could not tidy interrupted backups")
    while not stop.is_set():
        try:
            if _restoring():  # the database is being replaced: check again shortly
                await asyncio.wait_for(stop.wait(), timeout=5)
                continue
        except asyncio.TimeoutError:
            continue
        try:
            await run_due_schedule()
            async with AsyncSessionLocal() as db:
                await expire_stale(db)
                await sweep_orphans(db)
        except Exception:
            logger.exception("Backup scheduler iteration failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=await _seconds_until_next_check())
        except asyncio.TimeoutError:
            pass


def start_backup_scheduler() -> tuple[asyncio.Task, asyncio.Event]:
    stop = asyncio.Event()
    return asyncio.create_task(_scheduler_loop(stop)), stop


async def stop_backup_scheduler(task: asyncio.Task, stop: asyncio.Event) -> None:
    stop.set()
    try:
        await asyncio.wait_for(task, timeout=10)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        task.cancel()


# --- Notifications -------------------------------------------------------------------------


def serialize(backup: DatabaseBackup) -> dict:
    return {
        "id": backup.id,
        "kind": backup.kind,
        "status": backup.status,
        "filename": backup.filename,
        "size_bytes": backup.size_bytes,
        "sha256": backup.sha256,
        "error": backup.error,
        "created_by": backup.created_by,
        "created_at": _aware(backup.created_at).isoformat() if backup.created_at else None,
        "started_at": _aware(backup.started_at).isoformat() if backup.started_at else None,
        "completed_at": _aware(backup.completed_at).isoformat() if backup.completed_at else None,
        "downloaded_at": _aware(backup.downloaded_at).isoformat() if backup.downloaded_at else None,
        "deleted_at": _aware(backup.deleted_at).isoformat() if backup.deleted_at else None,
        "available": backup.status == "READY",
    }


async def _platform_admin_ids(db: AsyncSession) -> list[int]:
    return list(
        (
            await db.scalars(
                select(User.id).where(User.user_type == "PLATFORM", User.role == "SUPER_ADMIN", User.status == "ACTIVE")
            )
        ).all()
    )


async def broadcast(db: AsyncSession, backup: DatabaseBackup) -> None:
    """Live update for platform administrators' open pages."""
    try:
        from app.modules.notifications.socket_server import sio

        payload = {"id": backup.id, "kind": backup.kind, "status": backup.status}
        for user_id in await _platform_admin_ids(db):
            await sio.emit(EVENT, payload, room=f"user_{user_id}")
    except Exception as exc:
        logger.info("Backup update not broadcast: %s", exc)


def _size(size: Optional[int]) -> str:
    value = float(size or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


BACKUP_EVENTS = {
    # event: (notification type, title)
    "READY": ("BACKUP_READY", "Database backup ready to download"),
    "FAILED": ("BACKUP_FAILED", "Database backup failed"),
    "DOWNLOADED": ("BACKUP_DELETED", "Database backup downloaded and deleted from the server"),
    "DISCARDED": ("BACKUP_DELETED", "Database backup deleted without download"),
    "EXPIRED": ("BACKUP_DELETED", "Database backup removed from the server"),
}


def _local_time(value: Optional[datetime]) -> str:
    if value is None:
        return "-"
    try:
        zone = ZoneInfo("Africa/Douala")
    except Exception:
        zone = timezone.utc
    return _aware(value).astimezone(zone).strftime("%d %b %Y, %H:%M (%Z)")


def _event_text(backup: DatabaseBackup, event: str, actor: Optional[str]) -> tuple[str, list[tuple[str, str]]]:
    kind = {"MANUAL": "on-demand", "SCHEDULED": "scheduled", "PRE_RESTORE": "safety (before restore)"}.get(backup.kind, backup.kind.lower())
    name = backup.filename or f"backup #{backup.id}"
    if event == "READY":
        body = (
            f"The {kind} backup {name} ({_size(backup.size_bytes)}) is ready.\n\n"
            "Open Platform > Database backups to download it, then mark it as downloaded so it is "
            "deleted from the server."
        )
    elif event == "FAILED":
        body = f"The {kind} backup could not be made: {backup.error or 'unknown error'}."
    elif event == "DOWNLOADED":
        body = (
            f"The {kind} backup {name} was downloaded"
            + (f" by {actor}" if actor else "")
            + " and confirmed, so it was deleted from the server. Keep the downloaded file in a safe place."
        )
    elif event == "DISCARDED":
        body = f"The {kind} backup {name} was deleted from the server without being downloaded" + (f" by {actor}." if actor else ".")
    else:  # EXPIRED
        body = (
            f"The {kind} backup {name} was removed from the server automatically because it was not downloaded in time "
            "or newer scheduled backups replaced it."
        )
    details = [
        ("Backup", name),
        ("Type", kind.capitalize()),
        ("Size", _size(backup.size_bytes) if backup.size_bytes else "-"),
        ("Made at", _local_time(backup.completed_at or backup.created_at)),
    ]
    if event == "DOWNLOADED":
        details.append(("Deleted at", _local_time(backup.deleted_at)))
    if backup.sha256 and event in ("READY", "DOWNLOADED"):
        details.append(("SHA-256", backup.sha256))
    return body, details


async def _notify_backup_event(backup_id: int, event: str, actor_id: Optional[int]) -> None:
    try:
        from app.modules.invitations.service import create_platform_notifications, emit_platform_notifications

        async with AsyncSessionLocal() as db:
            backup = await db.get(DatabaseBackup, backup_id)
            if backup is None or event not in BACKUP_EVENTS:
                return
            actor = await db.get(User, actor_id) if actor_id else None
            notification_type, title = BACKUP_EVENTS[event]
            body, details = _event_text(backup, event, actor.name if actor else None)
            rows = await create_platform_notifications(
                db,
                event_type=notification_type,
                title=title,
                body=body,
                data={"backup_id": backup.id, "event": event, "link": "/platform/backups"},
                system_event=True,
                details=details,
            )
            await db.commit()
            await emit_platform_notifications(rows)
    except Exception:
        logger.exception("Could not notify about backup %s (%s)", backup_id, event)


def notify_backup_event(backup_id: int, event: str, actor_id: Optional[int] = None) -> None:
    """In-app notification and email (administrators + Notification emails), in the background."""
    task = asyncio.create_task(_notify_backup_event(backup_id, event, actor_id))
    _notify_tasks.add(task)
    task.add_done_callback(_notify_tasks.discard)
