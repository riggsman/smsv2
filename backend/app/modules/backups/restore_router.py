"""Database restore (platform SUPER_ADMIN only), mounted at /api/v1/platform.

    GET  /backups/restore/status   progress and result of the last restore (reads no database)
    POST /backups/restore          restore from an uploaded backup file (multipart: file, confirm, reason)
    POST /backups/{id}/restore     restore from a backup waiting on the server (JSON: confirm, reason)

``confirm`` must be the word RESTORE. The request returns 202 once the file has been
checked; the restore itself runs in the background (see restore.py).
"""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_token
from app.db.models.backups import DatabaseBackup
from app.modules.access.service import record_authorization_audit
from app.modules.backups import restore, service
from app.modules.backups.router import require_platform_admin

router = APIRouter()
CONFIRM_WORD = "RESTORE"


def _error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message, "details": None})


def _check_confirm(confirm: Optional[str]) -> None:
    if (confirm or "").strip() != CONFIRM_WORD:
        raise _error(400, "RESTORE_NOT_CONFIRMED", f"Type {CONFIRM_WORD} to confirm the restore.")


def _refuse_if_busy() -> None:
    if restore.is_running():
        raise _error(409, "RESTORE_IN_PROGRESS", "A restore is already running.")
    if service.backup_running():
        raise _error(409, "BACKUP_IN_PROGRESS", "Wait until the running backup is finished.")


def _tools_available() -> None:
    try:
        for tool in ("pg_dump", "pg_restore", "psql"):
            service.pg_tool(tool)
    except service.BackupError as exc:
        raise _error(503, "RESTORE_UNAVAILABLE", str(exc))


@router.get("/backups/restore/status", tags=["Database Backups"])
async def restore_status(request: Request):
    """Answered from memory: it keeps working while the database is being replaced."""
    header = request.headers.get("authorization") or ""
    token = header[7:] if header.lower().startswith("bearer ") else ""
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    claims = decode_token(token)
    if claims.get("type") == "refresh" or claims.get("user_type") != "PLATFORM" or claims.get("role") != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Platform administrator access required")
    return JSONResponse(restore.current_status().to_dict(), headers={"Cache-Control": "no-store"})


async def _begin(db: AsyncSession, admin: dict, archive: Path, source: dict, reason: Optional[str], delete_archive: bool):
    try:
        info = await asyncio.to_thread(restore.validate_file, archive)
    except restore.RestoreError as exc:
        if delete_archive:
            archive.unlink(missing_ok=True)
        raise _error(400, "RESTORE_INVALID_FILE", str(exc))
    await record_authorization_audit(
        db,
        actor_id=int(admin["id"]),
        action="PLATFORM_DATABASE_RESTORE_START",
        entity_type="database",
        entity_id=str(source.get("backup_id") or "upload"),
        new_value={**source, "revision": info.revision, "archive_created_at": info.created_at},
        reason=reason,
    )
    await db.commit()
    await db.close()  # nothing of this request may hold a connection during the restore
    try:
        status = await restore.start_restore(
            archive, info=info, source=source, user_id=int(admin["id"]), reason=reason, delete_archive=delete_archive
        )
    except restore.RestoreError as exc:
        if delete_archive:
            archive.unlink(missing_ok=True)
        raise _error(409, "RESTORE_IN_PROGRESS", str(exc))
    return JSONResponse(status.to_dict(), status_code=202)


def _save_upload(upload: UploadFile, target: Path, limit: int) -> int:
    written = 0
    with target.open("wb") as handle:
        while True:
            chunk = upload.file.read(1024 * 1024)
            if not chunk:
                break
            written += len(chunk)
            if written > limit:
                raise ValueError("too large")
            handle.write(chunk)
    return written


@router.post("/backups/restore", status_code=202, tags=["Database Backups"])
async def restore_from_upload(
    file: UploadFile = File(...),
    confirm: str = Form(""),
    reason: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_platform_admin),
):
    _check_confirm(confirm)
    _tools_available()
    _refuse_if_busy()
    limit = settings.RESTORE_MAX_UPLOAD_MB * 1024 * 1024
    target = restore.upload_path()
    try:
        size = await asyncio.to_thread(_save_upload, file, target, limit)
    except ValueError:
        target.unlink(missing_ok=True)
        raise _error(413, "RESTORE_FILE_TOO_LARGE", f"The file is larger than {settings.RESTORE_MAX_UPLOAD_MB} MB.")
    except OSError as exc:
        target.unlink(missing_ok=True)
        raise _error(507, "RESTORE_NO_SPACE", f"The file could not be saved on the server: {exc}")
    finally:
        await file.close()
    if size == 0:
        target.unlink(missing_ok=True)
        raise _error(400, "RESTORE_INVALID_FILE", "The file is empty.")
    source = {"kind": "upload", "filename": Path(file.filename or "backup.dump").name[:200], "size_bytes": size}
    return await _begin(db, admin, target, source, (reason or "").strip()[:500] or None, delete_archive=True)


class RestoreRequest(BaseModel):
    confirm: str = ""
    reason: Optional[str] = Field(None, max_length=500)


@router.post("/backups/{backup_id}/restore", status_code=202, tags=["Database Backups"])
async def restore_from_backup(
    backup_id: int,
    payload: RestoreRequest,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_platform_admin),
):
    _check_confirm(payload.confirm)
    _tools_available()
    _refuse_if_busy()
    backup = await db.get(DatabaseBackup, backup_id)
    if backup is None:
        raise HTTPException(status_code=404, detail="Backup not found")
    path = service.file_path(backup)
    if backup.status != "READY" or path is None or not path.exists():
        raise _error(410, "BACKUP_GONE", "This backup is no longer on the server.")
    source = {
        "kind": "backup",
        "backup_id": backup.id,
        "backup_kind": backup.kind,
        "filename": backup.filename,
        "size_bytes": backup.size_bytes,
    }
    # The backup stays in the list afterwards (it is carried over the restore).
    return await _begin(db, admin, path, source, (payload.reason or "").strip() or None, delete_archive=False)
