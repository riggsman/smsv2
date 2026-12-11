"""Download events. The file itself is never stored."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class DownloadEvent(Base):
    """One requested download. Used later for quotas, paid exports, and blocks.

    Rows record who asked, which report, and whether it was delivered or refused.
    They do not store the file, a path, or the file bytes.
    """

    __tablename__ = "download_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    resource: Mapped[str] = mapped_column(String(40), nullable=False)
    resource_key: Mapped[str] = mapped_column(String(64), nullable=False)
    file_format: Mapped[str] = mapped_column(String(10), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    academic_year: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    term: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)  # DELIVERED | BLOCKED
    block_code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    subscription_state: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    subscription_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_download_events_school_created", "school_id", "created_at"),
        Index("idx_download_events_school_outcome", "school_id", "resource", "outcome"),
    )

    school = relationship("School")
    user = relationship("User")
