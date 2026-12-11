"""Notifications module."""

from app.modules.notifications.platform_router import (
    router as platform_router,
)
from app.modules.notifications.router import router

__all__ = ["router", "platform_router"]
