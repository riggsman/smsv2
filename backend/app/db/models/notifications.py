"""SQLAlchemy models - Notifications (SRS v1.1 Multi-Channel Engine).

New tables only — no existing models modified.
- notification_settings: per-school notification mode, channel order, quiet hours
- notification_templates: per-school/event/channel/language message templates
- notification_logs: immutable audit of every notification attempt
"""

from datetime import datetime
from typing import Any, List, Optional
from sqlalchemy import String, Integer, DateTime, ForeignKey, Index, Boolean, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class NotificationSetting(Base):
    __tablename__ = "notification_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    mode: Mapped[str] = mapped_column(String(30), default="ordered_fallback", server_default="ordered_fallback")  # ordered_fallback | broadcast
    channel_order: Mapped[List[str]] = mapped_column(JSONB, default=["whatsapp", "sms", "email", "inapp"], server_default='["whatsapp", "sms", "email", "inapp"]')
    activated_channels: Mapped[List[str]] = mapped_column(JSONB, default=["sms", "inapp"], server_default='["sms", "inapp"]')
    whatsapp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    sms_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    inapp_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    quiet_hours_start: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # HH:MM
    quiet_hours_end: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # HH:MM
    smtp_host: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    smtp_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=587, server_default="587")
    smtp_username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    smtp_password: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    smtp_use_tls: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    smtp_from_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    smtp_from_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sms_webhook_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sms_webhook_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    whatsapp_webhook_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    whatsapp_webhook_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_notification_settings_school_id", "school_id"),
        Index("idx_notification_settings_mode", "mode"),
    )

    school = relationship("School")


class NotificationTemplate(Base):
    __tablename__ = "notification_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)  # absence_recorded, payment_confirmed, etc.
    channel: Mapped[str] = mapped_column(String(30), nullable=False)  # whatsapp | sms | email | inapp
    language: Mapped[str] = mapped_column(String(5), default="FR", server_default="FR")  # FR | EN
    template_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_notification_templates_school_id", "school_id"),
        Index("idx_notification_templates_event_channel", "event_type", "channel"),
        Index("idx_notification_templates_active", "is_active"),
    )

    school = relationship("School")


class InAppNotification(Base):
    """A message shown inside the school to one user."""

    __tablename__ = "in_app_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_in_app_notifications_user", "user_id", "school_id"),
        Index("idx_in_app_notifications_created", "created_at"),
    )

    school = relationship("School")
    user = relationship("User")


class NotificationLog(Base):
    __tablename__ = "notification_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    recipient_type: Mapped[str] = mapped_column(String(30), nullable=False)  # parent | student | teacher | bursar | principal
    recipient_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    channel: Mapped[str] = mapped_column(String(30), nullable=False)  # whatsapp | sms | email | inapp
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # sent | failed | skipped
    provider_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_notification_logs_school_id", "school_id"),
        Index("idx_notification_logs_event_type", "event_type"),
        Index("idx_notification_logs_channel", "channel"),
        Index("idx_notification_logs_status", "status"),
        Index("idx_notification_logs_created_at", "created_at"),
    )

    school = relationship("School")
