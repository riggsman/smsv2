"""Platform settings request schemas."""

from typing import Dict

from pydantic import BaseModel


class PlatformSettingsUpdateRequest(BaseModel):
    values: Dict[str, str]


class PlatformSettingsResetRequest(BaseModel):
    pass
