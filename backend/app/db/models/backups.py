"""Database backups made from the platform administration."""

from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DatabaseBackup(Base):
    """One pg_dump file.

    kind: MANUAL (asked for from the UI, downloaded straight away) or SCHEDULED.
    status: PENDING -> RUNNING -> READY -> DOWNLOADED (file deleted)
            or FAILED, EXPIRED / DISCARDED (file deleted without a confirmed download).
    """

    __tablename__ = "database_backups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    storage_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    downloaded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    downloaded_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("idx_database_backups_status", "status"),
        Index("idx_database_backups_created_at", "created_at"),
    )


class BackupSchedule(Base):
    """The single scheduled-backup configuration (row id 1)."""

    __tablename__ = "backup_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    frequency: Mapped[str] = mapped_column(String(10), nullable=False, default="DAILY", server_default="DAILY")
    time_of_day: Mapped[str] = mapped_column(String(5), nullable=False, default="02:00", server_default="02:00")
    weekday: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")  # Monday = 0
    day_of_month: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Africa/Douala", server_default="Africa/Douala")
    keep_count: Mapped[int] = mapped_column(Integer, nullable=False, default=3, server_default="3")
    next_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
