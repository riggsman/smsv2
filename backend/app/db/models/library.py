"""SQLAlchemy models - Library: catalogue, copies, loans and reservations."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LibraryTitle(Base):
    __tablename__ = "library_titles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    isbn: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    authors: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    publisher: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    subject_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("idx_library_titles_school", "school_id"),)


class LibraryCopy(Base):
    """A physical copy with a barcode. AVAILABLE | ON_LOAN | RESERVED | LOST | WITHDRAWN."""

    __tablename__ = "library_copies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    title_id: Mapped[int] = mapped_column(Integer, ForeignKey("library_titles.id", ondelete="RESTRICT"), nullable=False)
    barcode: Mapped[str] = mapped_column(String(40), nullable=False)
    shelf: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="AVAILABLE", server_default="AVAILABLE")
    reserved_for: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("library_reservations.id", ondelete="SET NULL", use_alter=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("school_id", "barcode", name="library_copies_barcode_unique"),
        Index("idx_library_copies_title", "title_id"),
    )


class LibraryLoan(Base):
    """A copy lent to a student or a staff member. ON_LOAN | RETURNED | LOST."""

    __tablename__ = "library_loans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    copy_id: Mapped[int] = mapped_column(Integer, ForeignKey("library_copies.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=True)
    staff_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    returned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    renewals: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ON_LOAN", server_default="ON_LOAN")
    fine_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    fine_adjustment_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("fee_adjustments.id", ondelete="SET NULL"), nullable=True
    )
    issued_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    returned_to: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    __table_args__ = (
        Index("idx_library_loans_school_status", "school_id", "status"),
        Index("idx_library_loans_student", "student_id"),
    )


class LibraryReservation(Base):
    """A hold on a title. WAITING -> READY (a copy is held) -> FULFILLED, or CANCELLED."""

    __tablename__ = "library_reservations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    title_id: Mapped[int] = mapped_column(Integer, ForeignKey("library_titles.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=True)
    staff_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="WAITING", server_default="WAITING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ready_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (Index("idx_library_reservations_title", "title_id", "status"),)
