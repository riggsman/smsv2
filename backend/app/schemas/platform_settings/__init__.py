"""Platform settings schemas."""

from app.schemas.platform_settings.request import (
    PlatformSettingsResetRequest,
    PlatformSettingsUpdateRequest,
)
from app.schemas.platform_settings.response import (
    PlatformSettingResponse,
    PlatformSettingsResponse,
)

__all__ = [
    "PlatformSettingsResetRequest",
    "PlatformSettingsUpdateRequest",
    "PlatformSettingResponse",
    "PlatformSettingsResponse",
]
