"""School invitations, public registration requests and platform notifications."""

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class SchoolRegistrationRequest(Base):
    __tablename__ = "school_registration_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_name: Mapped[str] = mapped_column(String(255), nullable=False)
    institution_type_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    section: Mapped[str] = mapped_column(String(20), default="FR", nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    admin_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    whatsapp: Mapped[str] = mapped_column(String(50), nullable=False)
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("idx_school_registration_requests_status", "status"),
        Index("idx_school_registration_requests_email", "email"),
        Index("idx_school_registration_requests_created_at", "created_at"),
    )


class SchoolInvitation(Base):
    __tablename__ = "school_invitations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    registration_request_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("school_registration_requests.id", ondelete="SET NULL"),
        nullable=True,
    )
    school_name: Mapped[str] = mapped_column(String(255), nullable=False)
    institution_type_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    section: Mapped[str] = mapped_column(String(20), default="FR", nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    admin_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    whatsapp: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivery: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default="[]")
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("idx_school_invitations_status", "status"),
        Index("idx_school_invitations_email", "email"),
        Index("idx_school_invitations_expires_at", "expires_at"),
        Index("idx_school_invitations_created_at", "created_at"),
    )

    registration_request = relationship("SchoolRegistrationRequest")


class PlatformNotification(Base):
    __tablename__ = "platform_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    delivery: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default="[]")
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_platform_notifications_user_id", "user_id"),
        Index("idx_platform_notifications_read_at", "read_at"),
        Index("idx_platform_notifications_created_at", "created_at"),
    )

    user = relationship("User")
