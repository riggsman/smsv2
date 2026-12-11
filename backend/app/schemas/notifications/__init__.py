"""Notifications schemas __init__ (SRS v1.1)."""

from app.schemas.notifications.request import (
    NotificationSettingsRequest,
    NotificationTemplateRequest,
    NotificationSendRequest,
    NotificationLogsFilterRequest,
)
from app.schemas.notifications.response import (
    NotificationSettingsResponse,
    NotificationTemplateResponse,
    NotificationSendResponse,
    NotificationLogResponse,
    NotificationLogListResponse,
)

__all__ = [
    "NotificationSettingsRequest",
    "NotificationTemplateRequest",
    "NotificationSendRequest",
    "NotificationLogsFilterRequest",
    "NotificationSettingsResponse",
    "NotificationTemplateResponse",
    "NotificationSendResponse",
    "NotificationLogResponse",
    "NotificationLogListResponse",
]
