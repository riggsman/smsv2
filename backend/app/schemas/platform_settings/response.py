"""Platform settings request and response schemas."""

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel


class PlatformSettingsUpdateRequest(BaseModel):
    values: Dict[str, str]


class PlatformSettingResponse(BaseModel):
    key: str
    value: Optional[str]
    description: Optional[str]
    updated_by: Optional[int]
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}


class PlatformSettingsResponse(BaseModel):
    items: List[PlatformSettingResponse]
    last_updated_at: Optional[datetime] = None
