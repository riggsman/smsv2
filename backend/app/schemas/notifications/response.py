"""Notifications response schemas (SRS v1.1 multi-channel engine)."""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List, Any


class NotificationSettingsResponse(BaseModel):
    id: int
    school_id: int
    mode: str
    channel_order: List[str]
    activated_channels: List[str]
    whatsapp_enabled: bool
    sms_enabled: bool
    email_enabled: bool
    inapp_enabled: bool
    quiet_hours_start: Optional[str]
    quiet_hours_end: Optional[str]
    smtp_host: Optional[str]
    smtp_port: Optional[int]
    smtp_username: Optional[str]
    smtp_password: Optional[str]
    smtp_use_tls: bool
    smtp_from_email: Optional[str]
    smtp_from_name: Optional[str]
    smtp_configured: bool = False
    smtp_password_configured: bool = False
    smtp_status: str = "missing"
    sms_webhook_url: Optional[str] = None
    whatsapp_webhook_url: Optional[str] = None
    sms_webhook_configured: bool = False
    whatsapp_webhook_configured: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class NotificationTemplateResponse(BaseModel):
    id: int
    school_id: int
    event_type: str
    channel: str
    language: str
    template_text: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class NotificationSendResponse(BaseModel):
    event_type: str
    status: str
    total_recipients: int
    sent_count: int
    failed_count: int
    results: List[dict]
    mode_used: str

    model_config = {"from_attributes": True}


class NotificationLogResponse(BaseModel):
    id: int
    school_id: int
    event_type: str
    recipient_type: str
    recipient_id: Optional[int]
    channel: str
    status: str  # sent | failed | skipped
    provider_id: Optional[str]
    error_message: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationLogListResponse(BaseModel):
    items: List[NotificationLogResponse]
    total: int
    page: int
    limit: int
