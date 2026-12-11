"""Users response schemas."""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class UserResponse(BaseModel):
    id: int
    school_id: int
    role: str
    name: str
    phone: Optional[str]
    email: Optional[str]
    status: str
    language: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserListResponse(BaseModel):
    id: int
    role: str
    name: str
    email: Optional[str]
    status: str

    model_config = {"from_attributes": True}
