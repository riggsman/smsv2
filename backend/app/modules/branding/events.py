"""Tell open browsers a logo changed so they reload it without a page refresh."""

from __future__ import annotations

import hashlib
import logging
from typing import Optional

logger = logging.getLogger(__name__)

EVENT = "branding:updated"


def version_of(location: Optional[str]) -> str:
    """Changes whenever a new file is uploaded (each upload gets a new key)."""
    if not location:
        return "none"
    key = location.split(":", 1)[-1]
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


async def broadcast_branding_change(school_id: Optional[int], version: str = "") -> None:
    """school_id None: the platform logo changed, everyone is told (it is every tenant's fallback)."""
    try:
        from app.modules.notifications.socket_server import sio

        payload = {"scope": "platform" if school_id is None else "school", "school_id": school_id, "version": version}
        # Everyone: a platform logo is every tenant's fallback, and platform
        # administrators viewing a school refresh too. Clients ignore other schools.
        await sio.emit(EVENT, payload)
    except Exception as exc:  # a missed push only delays the update until the next load
        logger.info("Branding change not broadcast: %s", exc)


INSTITUTION_EVENT = "institution:updated"


async def broadcast_institution_change(school_id: Optional[int]) -> None:
    """An institution's details (name, code, status...) changed.

    Sent to everyone connected: the payload only names the school, and platform
    administrators viewing that school refresh too. Clients reload what they show.
    """
    if not school_id:
        return
    try:
        from app.modules.notifications.socket_server import sio

        await sio.emit(INSTITUTION_EVENT, {"school_id": int(school_id)})
    except Exception as exc:
        logger.info("Institution change not broadcast: %s", exc)
