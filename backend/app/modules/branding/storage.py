"""Logo storage: MinIO first, local upload folder as a fallback, then sync back.

A stored logo is referenced by a location string kept in the database:
- ``s3:<key>``     object in the MinIO bucket (normal case)
- ``local:<path>`` file under uploads/, written while MinIO was unreachable

``sync_local_logos`` moves every ``local:`` file into MinIO once it answers
again, rewrites the location in the database and removes the local copy.
Older values (data URIs, absolute paths) are still readable.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path
from typing import Optional

import boto3
from botocore.client import Config
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models.identity import School
from app.db.models.platform_settings import PlatformSetting

logger = logging.getLogger(__name__)

UPLOAD_ROOT = Path(__file__).resolve().parents[3] / "uploads"
LOCAL_DIR = "branding"
PLATFORM_LOGO_KEY = "platform_logo"
MAX_BYTES = 1_000_000
SYNC_INTERVAL_SECONDS = 60

# Magic bytes -> (content type, extension). SVG is refused: it can carry scripts.
SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"RIFF", "image/webp", "webp"),
)
CONTENT_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


class LogoError(ValueError):
    pass


def sniff(data: bytes) -> tuple[str, str]:
    """(content type, extension) from the bytes themselves, never from the client."""
    if not data:
        raise LogoError("The logo file is empty")
    if len(data) > MAX_BYTES:
        raise LogoError("The logo must be 1 MB or smaller")
    for signature, content_type, ext in SIGNATURES:
        if data.startswith(signature):
            if ext == "webp" and data[8:12] != b"WEBP":
                break
            return content_type, ext
    raise LogoError("The logo must be a PNG, JPEG or WebP image")


def decode_data_uri(value: str) -> bytes:
    """Bytes of a base64 image data URI, validated like an uploaded file."""
    import base64
    import binascii

    text = (value or "").strip()
    if not text.startswith("data:image/") or ";base64," not in text:
        raise LogoError("The logo must be an image file")
    try:
        data = base64.b64decode(text.split(",", 1)[1], validate=True)
    except (binascii.Error, ValueError):
        raise LogoError("The logo file could not be read")
    sniff(data)
    return data


def _client():
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name="us-east-1",
        config=Config(retries={"max_attempts": 1}, connect_timeout=3, read_timeout=5),
    )


def _ensure_bucket(client) -> None:
    try:
        client.head_bucket(Bucket=settings.S3_BUCKET)
    except Exception:
        client.create_bucket(Bucket=settings.S3_BUCKET)


def _s3_put(key: str, data: bytes, content_type: str) -> None:
    client = _client()
    _ensure_bucket(client)
    client.put_object(Bucket=settings.S3_BUCKET, Key=key, Body=data, ContentType=content_type)


def _s3_get(key: str) -> bytes:
    response = _client().get_object(Bucket=settings.S3_BUCKET, Key=key)
    return response["Body"].read()


def _s3_delete(key: str) -> None:
    _client().delete_object(Bucket=settings.S3_BUCKET, Key=key)


def _s3_available() -> bool:
    try:
        _ensure_bucket(_client())
        return True
    except Exception:
        return False


def _local_path(relative: str) -> Path:
    path = (UPLOAD_ROOT / relative).resolve()
    if UPLOAD_ROOT.resolve() not in path.parents:
        raise LogoError("Invalid logo path")
    return path


async def save_logo(owner: str, data: bytes) -> str:
    """Store the image and return its location string. MinIO first, local fallback."""
    content_type, ext = sniff(data)
    key = f"{LOCAL_DIR}/{owner}/{uuid.uuid4().hex}.{ext}"
    try:
        await asyncio.to_thread(_s3_put, key, data, content_type)
        return f"s3:{key}"
    except Exception as exc:  # MinIO down or misconfigured: keep the upload locally
        logger.warning("MinIO unavailable, logo kept in the upload folder until it returns: %s", exc)
    path = _local_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    await asyncio.to_thread(path.write_bytes, data)
    return f"local:{key}"


async def read_logo(location: Optional[str]) -> Optional[bytes]:
    text = (location or "").strip()
    if not text:
        return None
    try:
        if text.startswith("s3:"):
            return await asyncio.to_thread(_s3_get, text[3:])
        if text.startswith("local:"):
            path = _local_path(text[6:])
            return await asyncio.to_thread(path.read_bytes) if path.is_file() else None
    except Exception as exc:
        logger.warning("Could not read logo %s: %s", text[:80], exc)
        return None
    from app.modules.class_list.workbook import logo_bytes  # data URI or legacy file path

    return logo_bytes(text)


async def delete_logo(location: Optional[str]) -> None:
    """Best effort: a stale object is harmless, a failed request must not be."""
    text = (location or "").strip()
    try:
        if text.startswith("s3:"):
            await asyncio.to_thread(_s3_delete, text[3:])
        elif text.startswith("local:"):
            path = _local_path(text[6:])
            if path.is_file():
                path.unlink()
    except Exception as exc:
        logger.info("Logo %s not removed: %s", text[:80], exc)


def content_type_of(data: bytes) -> str:
    try:
        return sniff(data)[0]
    except LogoError:
        return "application/octet-stream"


# --- Platform logo setting -------------------------------------------------------------


async def platform_logo_row(db: AsyncSession) -> Optional[PlatformSetting]:
    return await db.scalar(select(PlatformSetting).where(PlatformSetting.key == PLATFORM_LOGO_KEY))


async def platform_logo_location(db: AsyncSession) -> Optional[str]:
    row = await platform_logo_row(db)
    return row.value if row and row.value else None


async def logo_for_school(db: AsyncSession, school: Optional[School]) -> Optional[bytes]:
    """The school's own logo, else the platform logo."""
    if school is not None and school.logo:
        data = await read_logo(school.logo)
        if data:
            return data
    return await read_logo(await platform_logo_location(db))


# --- Sync back to MinIO ----------------------------------------------------------------


async def sync_local_logos(db: AsyncSession) -> int:
    """Move every locally stored logo into MinIO and update its location. Returns the count moved."""
    schools = list((await db.scalars(select(School).where(School.logo.like("local:%")))).all())
    platform = await platform_logo_row(db)
    pending: list = schools + ([platform] if platform and (platform.value or "").startswith("local:") else [])
    if not pending or not await asyncio.to_thread(_s3_available):
        return 0

    moved = 0
    for row in pending:
        location = row.logo if isinstance(row, School) else row.value
        key = location[6:]
        try:
            path = _local_path(key)
            if not path.is_file():
                continue
            data = await asyncio.to_thread(path.read_bytes)
            await asyncio.to_thread(_s3_put, key, data, content_type_of(data))
        except Exception as exc:
            logger.warning("Logo sync stopped, MinIO refused %s: %s", key, exc)
            break
        if isinstance(row, School):
            row.logo = f"s3:{key}"
        else:
            row.value = f"s3:{key}"
        await db.commit()
        try:
            path.unlink()
        except OSError:
            pass
        moved += 1
    if moved:
        # Same bytes, new home: screens showing the logo need no refresh.
        logger.info("Moved %s logo(s) from the upload folder to MinIO", moved)
    return moved


async def _sync_loop(stop: asyncio.Event) -> None:
    from app.core.database import AsyncSessionLocal

    while not stop.is_set():
        try:
            async with AsyncSessionLocal() as db:
                await sync_local_logos(db)
        except Exception as exc:  # never let the loop die
            logger.warning("Logo sync failed: %s", exc)
        try:
            await asyncio.wait_for(stop.wait(), timeout=SYNC_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            pass


def start_logo_sync() -> tuple[asyncio.Task, asyncio.Event]:
    stop = asyncio.Event()
    return asyncio.create_task(_sync_loop(stop)), stop


async def stop_logo_sync(task: asyncio.Task, stop: asyncio.Event) -> None:
    stop.set()
    try:
        await asyncio.wait_for(task, timeout=5)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        task.cancel()
