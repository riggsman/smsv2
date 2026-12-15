"""Academic year calendar defaults and institution overrides."""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def year_code_for(academic_year: Optional[str]) -> Optional[str]:
    """26 for 2026-2027; None when the text is not YYYY-YYYY."""
    text_value = (academic_year or "").strip()
    head = text_value[:4]
    return head[2:] if len(text_value) == 9 and head.isdigit() else None


def _default_year_code(context) -> Optional[str]:
    return year_code_for(context.get_current_parameters().get("academic_year"))


class AcademicCalendar(Base):
    __tablename__ = "academic_calendars"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=True
    )
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    # Two digits used in admission numbers: 26 for 2026-2027.
    year_code: Mapped[Optional[str]] = mapped_column(
        String(4), nullable=True, default=_default_year_code
    )
    academic_year_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    academic_year_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    term_1_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    term_1_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    term_2_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    term_2_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    term_3_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    term_3_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    semester_1_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    semester_1_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    semester_2_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    semester_2_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "school_id", "academic_year", name="academic_calendars_school_year_unique"
        ),
        Index(
            "academic_calendars_platform_year_unique",
            "academic_year",
            unique=True,
            postgresql_where=text("school_id IS NULL"),
        ),
        Index("idx_academic_calendars_school_id", "school_id"),
        Index("idx_academic_calendars_academic_year", "academic_year"),
    )
