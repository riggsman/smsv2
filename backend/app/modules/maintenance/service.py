"""Platform maintenance mode.

While ``maintenance_mode`` is on, only platform administrators can sign in or call
the API; everyone else gets HTTP 503 with the code ``MAINTENANCE_MODE``. Turning it
on emails every tenant administrator and student, and open browsers are told
through Socket.IO so they switch to the maintenance screen without a refresh.
"""

from __future__ import annotations

import asyncio
import html
import logging
import time
from dataclasses import dataclass
from typing import Any, Iterable, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.email import EmailAdapter
from app.core.config import settings
from app.db.models.identity import User
from app.db.models.platform_settings import PlatformSetting

logger = logging.getLogger(__name__)

MODE_KEY = "maintenance_mode"
MESSAGE_KEY = "maintenance_message"
DEFAULT_MESSAGE = "EduSphere is undergoing scheduled maintenance. Please try again shortly."
ERROR_CODE = "MAINTENANCE_MODE"
EVENT = "maintenance:updated"
CACHE_SECONDS = 5.0
# Who is told by email when maintenance starts.
NOTIFIED_ROLES = ("SCHOOL_ADMIN", "INSTITUTION_ADMIN", "STUDENT")
EMAIL_CONCURRENCY = 4


@dataclass(frozen=True)
class MaintenanceState:
    enabled: bool
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {"enabled": self.enabled, "message": self.message}


_cache: tuple[float, MaintenanceState] | None = None
_tasks: set[asyncio.Task] = set()


def forget_cached_state() -> None:
    global _cache
    _cache = None


# Set while the database is being restored: everyone but platform administrators
# is refused without reading the database (which is being replaced), and no
# maintenance emails are sent.
_restore_message: Optional[str] = None
RESTORE_MESSAGE = "EduSphere is restoring its data. Please try again in a few minutes."


def set_restore_in_progress(active: bool) -> None:
    global _restore_message
    _restore_message = RESTORE_MESSAGE if active else None
    forget_cached_state()


def restore_in_progress() -> bool:
    return _restore_message is not None


async def maintenance_state(db: AsyncSession, *, fresh: bool = False) -> MaintenanceState:
    """The current state, re-read from the database at most every few seconds."""
    global _cache
    if _restore_message is not None:
        return MaintenanceState(enabled=True, message=_restore_message)
    now = time.monotonic()
    if not fresh and _cache is not None and now - _cache[0] < CACHE_SECONDS:
        return _cache[1]
    rows = dict(
        (
            await db.execute(
                select(PlatformSetting.key, PlatformSetting.value).where(
                    PlatformSetting.key.in_((MODE_KEY, MESSAGE_KEY))
                )
            )
        ).all()
    )
    state = MaintenanceState(
        enabled=(rows.get(MODE_KEY) or "").strip().lower() == "true",
        message=(rows.get(MESSAGE_KEY) or "").strip() or DEFAULT_MESSAGE,
    )
    _cache = (now, state)
    return state


def is_platform_admin(user_type: Optional[str], role: Optional[str]) -> bool:
    return user_type == "PLATFORM" and role == "SUPER_ADMIN"


def maintenance_error(state: MaintenanceState) -> HTTPException:
    return HTTPException(
        status_code=503,
        detail={"code": ERROR_CODE, "message": state.message, "details": {"maintenance": True}},
        headers={"Retry-After": "300"},
    )


async def refuse_during_maintenance(
    db: AsyncSession, user_type: Optional[str] = None, role: Optional[str] = None
) -> None:
    """Raise 503 unless maintenance is off or the caller is a platform administrator."""
    state = await maintenance_state(db)
    if state.enabled and not is_platform_admin(user_type, role):
        raise maintenance_error(state)


# --- Change handling -----------------------------------------------------------------


async def broadcast_state(state: MaintenanceState) -> None:
    try:
        from app.modules.notifications.socket_server import sio

        await sio.emit(EVENT, state.to_dict())
    except Exception as exc:  # browsers still learn on their next request
        logger.info("Maintenance change not broadcast: %s", exc)


def _email_text(language: str, name: str, message: str) -> tuple[str, str, str]:
    login_url = f"{settings.FRONTEND_URL.rstrip('/')}/login"
    if language == "FR":
        subject = "Maintenance de la plateforme"
        lines = [
            f"Bonjour {name},",
            "",
            "La plateforme est en maintenance. L'accès est suspendu jusqu'à la fin des travaux.",
            "",
            message,
            "",
            f"Vous pourrez vous reconnecter dès la fin de la maintenance : {login_url}",
        ]
    else:
        subject = "Platform maintenance"
        lines = [
            f"Hello {name},",
            "",
            "The platform is undergoing maintenance. Access is paused until the work is finished.",
            "",
            message,
            "",
            f"You can sign in again as soon as maintenance ends: {login_url}",
        ]
    text = "\n".join(lines)
    body_html = "<html><body>" + "".join(
        f"<p>{html.escape(line)}</p>" for line in lines if line
    ) + "</body></html>"
    return subject, text, body_html


async def recipients(db: AsyncSession) -> list[tuple[str, str, str]]:
    """(email, name, language) of active tenant administrators and students, one per address."""
    rows = (
        await db.execute(
            select(User.email, User.name, User.language)
            .where(
                User.user_type == "TENANT",
                User.status == "ACTIVE",
                User.role.in_(NOTIFIED_ROLES),
                User.email.is_not(None),
                User.email != "",
            )
            .order_by(User.id)
        )
    ).all()
    seen: set[str] = set()
    result = []
    for email, name, language in rows:
        key = email.strip().lower()
        if key in seen:
            continue
        seen.add(key)
        result.append((email.strip(), name or "", "FR" if (language or "").upper() == "FR" else "EN"))
    return result


def _adapter() -> EmailAdapter:
    return EmailAdapter(
        smtp_host=settings.SMTP_HOST,
        smtp_port=settings.SMTP_PORT,
        smtp_username=settings.SMTP_USERNAME,
        smtp_password=settings.SMTP_PASSWORD,
        smtp_use_tls=settings.SMTP_USE_TLS,
        from_email=settings.SMTP_FROM_EMAIL,
        from_name=settings.SMTP_FROM_NAME,
    )


async def send_maintenance_emails(people: Iterable[tuple[str, str, str]], message: str) -> dict[str, int]:
    """Email everyone in ``people``; returns counts. Never raises."""
    people = list(people)
    if not settings.SMTP_USERNAME or not settings.SMTP_PASSWORD:
        logger.warning("Maintenance emails skipped: SMTP credentials are not configured")
        return {"sent": 0, "failed": 0, "skipped": len(people)}
    adapter = _adapter()
    gate = asyncio.Semaphore(EMAIL_CONCURRENCY)
    counts = {"sent": 0, "failed": 0, "skipped": 0}

    async def one(email: str, name: str, language: str) -> None:
        subject, text, body_html = _email_text(language, name, message)
        async with gate:
            try:
                ok = await asyncio.to_thread(adapter.send, email, subject, text, body_html)
            except Exception:  # pragma: no cover - adapter already logs
                ok = False
        counts["sent" if ok else "failed"] += 1

    await asyncio.gather(*(one(*person) for person in people))
    logger.info("Maintenance emails: %s", counts)
    return counts


async def notify_maintenance_started(message: str) -> None:
    """Background task: look up recipients with a fresh session and email them."""
    from app.core.database import AsyncSessionLocal

    try:
        async with AsyncSessionLocal() as db:
            people = await recipients(db)
        await send_maintenance_emails(people, message)
    except Exception:
        logger.exception("Maintenance emails failed")


async def on_settings_changed(db: AsyncSession, previous: MaintenanceState) -> Optional[MaintenanceState]:
    """Call after platform settings are saved. Returns the new state when it changed."""
    forget_cached_state()
    current = await maintenance_state(db, fresh=True)
    if current == previous:
        return None
    await broadcast_state(current)
    if current.enabled and not previous.enabled:
        task = asyncio.create_task(notify_maintenance_started(current.message))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
    return current
