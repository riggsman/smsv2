"""Database backups (platform SUPER_ADMIN only), mounted at /api/v1/platform/backups.

    GET    /backups                     recent backups, waiting downloads, schedule, disk space
    POST   /backups                     start an on-demand backup (202; poll GET /backups/{id})
    GET    /backups/{id}                one backup's status
    GET    /backups/{id}/download       the file (READY only)
    POST   /backups/{id}/downloaded     confirm the download: the file is deleted from the server
    DELETE /backups/{id}                discard without downloading: the file is deleted
    GET    /backups/schedule            scheduled backup settings
    PUT    /backups/schedule            change them
"""

from __future__ import annotations

import re
from typing import Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.backups import DatabaseBackup
from app.modules.access.service import record_authorization_audit
from app.modules.backups import service

router = APIRouter()


def require_platform_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user.get("user_type") != "PLATFORM" or current_user.get("role") != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Platform administrator access required")
    return current_user


async def _audit(db: AsyncSession, user: dict, action: str, backup: Optional[DatabaseBackup] = None, new: Optional[dict] = None) -> None:
    await record_authorization_audit(
        db,
        actor_id=int(user["id"]),
        action=action,
        entity_type="database_backup" if backup else "backup_schedule",
        entity_id=str(backup.id) if backup else "1",
        new_value=new or ({"filename": backup.filename, "kind": backup.kind} if backup else None),
    )


async def _backup(db: AsyncSession, backup_id: int) -> DatabaseBackup:
    backup = await db.get(DatabaseBackup, backup_id)
    if backup is None:
        raise HTTPException(status_code=404, detail="Backup not found")
    return backup


def _schedule_payload(schedule) -> dict:
    return {
        "enabled": schedule.enabled,
        "frequency": schedule.frequency,
        "time_of_day": schedule.time_of_day,
        "weekday": schedule.weekday,
        "day_of_month": schedule.day_of_month,
        "timezone": schedule.timezone,
        "keep_count": schedule.keep_count,
        "next_run_at": service._aware(schedule.next_run_at).isoformat() if schedule.next_run_at else None,
        "last_run_at": service._aware(schedule.last_run_at).isoformat() if schedule.last_run_at else None,
    }


@router.get("/backups", tags=["Database Backups"])
async def list_backups(
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_platform_admin),
):
    rows = (
        await db.scalars(select(DatabaseBackup).order_by(DatabaseBackup.created_at.desc(), DatabaseBackup.id.desc()).limit(limit))
    ).all()
    waiting = (
        await db.scalars(
            select(DatabaseBackup).where(DatabaseBackup.status == "READY").order_by(DatabaseBackup.completed_at.desc())
        )
    ).all()
    schedule = await service.get_schedule(db)
    await db.commit()
    try:
        tool = service.pg_dump_binary()
        tool_error = None
    except service.BackupError as exc:
        tool, tool_error = None, str(exc)
    return {
        "items": [service.serialize(row) for row in rows],
        "waiting": [service.serialize(row) for row in waiting],
        "schedule": _schedule_payload(schedule),
        "disk": service.disk_usage(),
        "available": tool is not None,
        "unavailable_reason": tool_error,
    }


@router.post("/backups", status_code=202, tags=["Database Backups"])
async def create_backup(db: AsyncSession = Depends(get_db), admin: dict = Depends(require_platform_admin)):
    try:
        service.pg_dump_binary()
    except service.BackupError as exc:
        raise HTTPException(status_code=503, detail={"code": "BACKUP_UNAVAILABLE", "message": str(exc), "details": None})
    backup = await service.start_backup(db, "MANUAL", int(admin["id"]))
    await _audit(db, admin, "PLATFORM_BACKUP_CREATE", backup)
    await db.commit()
    return service.serialize(backup)


class ScheduleRequest(BaseModel):
    enabled: bool
    frequency: Literal["DAILY", "WEEKLY", "MONTHLY"] = "DAILY"
    time_of_day: str = Field("02:00", description="HH:MM, 24-hour, in the schedule's time zone")
    weekday: int = Field(0, ge=0, le=6, description="Monday = 0 (weekly)")
    day_of_month: int = Field(1, ge=1, le=28, description="monthly")
    timezone: str = "Africa/Douala"
    keep_count: int = Field(3, ge=1, le=30, description="scheduled backups kept while waiting for download")

    @field_validator("time_of_day")
    @classmethod
    def _time(cls, value: str) -> str:
        match = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", value.strip())
        if not match:
            raise ValueError("Use HH:MM (24-hour)")
        return match.group(0)

    @field_validator("timezone")
    @classmethod
    def _zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Unknown time zone")
        return value


@router.get("/backups/schedule", tags=["Database Backups"])
async def get_schedule(db: AsyncSession = Depends(get_db), _admin: dict = Depends(require_platform_admin)):
    schedule = await service.get_schedule(db)
    await db.commit()
    return _schedule_payload(schedule)


@router.put("/backups/schedule", tags=["Database Backups"])
async def update_schedule(
    payload: ScheduleRequest,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_platform_admin),
):
    schedule = await service.get_schedule(db)
    for field, value in payload.model_dump().items():
        setattr(schedule, field, value)
    schedule.updated_by = int(admin["id"])
    schedule.next_run_at = service.next_run(schedule, service._now())
    await _audit(db, admin, "PLATFORM_BACKUP_SCHEDULE_UPDATE", new=payload.model_dump())
    await db.commit()
    if payload.enabled:
        await service.enforce_keep_count(db)
    return _schedule_payload(schedule)


@router.get("/backups/{backup_id}", tags=["Database Backups"])
async def get_backup(backup_id: int, db: AsyncSession = Depends(get_db), _admin: dict = Depends(require_platform_admin)):
    return service.serialize(await _backup(db, backup_id))


@router.get("/backups/{backup_id}/download", tags=["Database Backups"])
async def download_backup(backup_id: int, db: AsyncSession = Depends(get_db), admin: dict = Depends(require_platform_admin)):
    backup = await _backup(db, backup_id)
    path = service.file_path(backup)
    if backup.status != "READY" or path is None or not path.exists():
        raise HTTPException(
            status_code=410,
            detail={"code": "BACKUP_GONE", "message": "This backup is no longer on the server.", "details": None},
        )
    if backup.downloaded_at is None:
        backup.downloaded_at = service._now()
    backup.downloaded_by = int(admin["id"])
    await _audit(db, admin, "PLATFORM_BACKUP_DOWNLOAD", backup)
    await db.commit()
    return FileResponse(
        path,
        media_type="application/octet-stream",
        filename=backup.filename,
        headers={"Cache-Control": "no-store", "X-Content-SHA256": backup.sha256 or ""},
    )


@router.post("/backups/{backup_id}/downloaded", tags=["Database Backups"])
async def confirm_download(backup_id: int, db: AsyncSession = Depends(get_db), admin: dict = Depends(require_platform_admin)):
    backup = await _backup(db, backup_id)
    if backup.status != "READY":
        raise HTTPException(
            status_code=409,
            detail={"code": "BACKUP_NOT_READY", "message": "This backup is not waiting for download.", "details": None},
        )
    if backup.downloaded_at is None:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "BACKUP_NOT_DOWNLOADED",
                "message": "Download the backup before marking it as downloaded.",
                "details": None,
            },
        )
    await service.mark_downloaded(db, backup, int(admin["id"]))
    await _audit(db, admin, "PLATFORM_BACKUP_CONFIRM", backup)
    await db.commit()
    await service.broadcast(db, backup)
    service.notify_backup_event(backup.id, "DOWNLOADED", int(admin["id"]))
    return service.serialize(backup)


@router.delete("/backups/{backup_id}", tags=["Database Backups"])
async def discard_backup(backup_id: int, db: AsyncSession = Depends(get_db), admin: dict = Depends(require_platform_admin)):
    backup = await _backup(db, backup_id)
    if backup.status in service.ACTIVE_STATUSES:
        raise HTTPException(
            status_code=409,
            detail={"code": "BACKUP_IN_PROGRESS", "message": "Wait until the backup is finished.", "details": None},
        )
    was_waiting = backup.status == "READY"
    await service.discard(db, backup)
    await _audit(db, admin, "PLATFORM_BACKUP_DISCARD", backup)
    await db.commit()
    await service.broadcast(db, backup)
    if was_waiting:
        service.notify_backup_event(backup.id, "DISCARDED", int(admin["id"]))
    return service.serialize(backup)
