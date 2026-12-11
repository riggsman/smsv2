"""Notifications request schemas (SRS v1.1 multi-channel engine)."""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any


class NotificationSettingsRequest(BaseModel):
    mode: str = Field(default="ordered_fallback", description="ordered_fallback | broadcast")
    channel_order: List[str] = Field(default=["whatsapp", "sms", "email", "inapp"])
    activated_channels: List[str] = Field(default=["sms", "inapp"])
    whatsapp_enabled: bool = Field(default=False)
    sms_enabled: bool = Field(default=True)
    email_enabled: bool = Field(default=False)
    inapp_enabled: bool = Field(default=True)
    quiet_hours_start: Optional[str] = Field(default=None, description="HH:MM")
    quiet_hours_end: Optional[str] = Field(default=None, description="HH:MM")
    # Email SMTP settings
    smtp_host: Optional[str] = Field(default=None, description="SMTP server host")
    smtp_port: Optional[int] = Field(default=587, description="SMTP server port")
    smtp_username: Optional[str] = Field(default=None, description="SMTP username")
    smtp_password: Optional[str] = Field(default=None, description="SMTP password")
    smtp_use_tls: bool = Field(default=True, description="Use TLS for SMTP")
    smtp_from_email: Optional[str] = Field(default=None, description="From email address")
    smtp_from_name: Optional[str] = Field(default="CBS School Management", description="From name")
    sms_webhook_url: Optional[str] = Field(default=None, description="HTTPS webhook that accepts SMS payloads")
    sms_webhook_token: Optional[str] = Field(default=None, description="Bearer token for the SMS webhook")
    whatsapp_webhook_url: Optional[str] = Field(default=None, description="HTTPS webhook that accepts WhatsApp payloads")
    whatsapp_webhook_token: Optional[str] = Field(default=None, description="Bearer token for the WhatsApp webhook")


class NotificationTemplateRequest(BaseModel):
    event_type: str = Field(..., description="absence, payment_confirmed, results_published, promotion_decision, timetable_changed, registration_approved, etc.")
    channel: str = Field(..., description="whatsapp | sms | email | inapp")
    language: str = Field(default="FR", description="FR | EN")
    template_text: str = Field(..., description="Message template with {{variables}}")
    is_active: bool = Field(default=True)


class NotificationSendRequest(BaseModel):
    event_type: str
    recipients: List[Dict[str, Any]]
    variables: Optional[Dict[str, Any]] = Field(default=None, description="Template variables {{studentName}}, {{amount}}, etc.")
    mode: Optional[str] = Field(default=None, description="Override school mode: ordered_fallback | broadcast")
    priority: str = Field(default="normal", description="low | normal | high")


class NotificationLogsFilterRequest(BaseModel):
    school_id: Optional[int] = None
    event_type: Optional[str] = None
    channel: Optional[str] = None
    status: Optional[str] = Field(default=None, description="sent | failed | skipped")
    from_date: Optional[str] = None
    to_date: Optional[str] = None
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)
