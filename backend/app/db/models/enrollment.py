"""SQLAlchemy models - Admission & Enrollment."""

from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, ForeignKey, Integer, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Enrollment(Base):
    __tablename__ = "enrollments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    stream_id: Mapped[int] = mapped_column(Integer, ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False)
    cycle: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    track: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)  # GENERAL | ARTS | SCIENCES
    series: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # A1..A4, C, D, S1..S3
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")  # ACTIVE | TRANSFERRED | PROMOTED | REPEAT | GRADUATED | BLOCKED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_enrollments_school_id", "school_id"),
        Index("idx_enrollments_year", "academic_year"),
        Index("idx_enrollments_student", "student_id"),
        UniqueConstraint("school_id", "student_id", "academic_year", name="enrollments_student_year_unique"),
    )

    school = relationship("School")
    student = relationship("Student", back_populates="enrollments")
    class_obj = relationship("Class", back_populates="enrollments")
    stream = relationship("Stream", back_populates="enrollments")


class StudentSubjectRegistration(Base):
    """A second-cycle student registered for one subject they offer."""

    __tablename__ = "student_subject_registrations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE", server_default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint(
            "school_id",
            "student_id",
            "subject_id",
            "academic_year",
            name="student_subject_registrations_unique",
        ),
        Index("idx_student_subject_registrations_student", "student_id", "academic_year"),
    )
