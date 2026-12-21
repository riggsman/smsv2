"""SQLAlchemy models - Course catalogue and offerings."""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    credit_value: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    credit_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    course_type: Mapped[str] = mapped_column(String(30), nullable=False, default="CORE", server_default="CORE")
    department: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    level: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    semester: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE", server_default="ACTIVE")
    is_active_for_registration: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    legacy_subject_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_courses_school_id", "school_id"),
        UniqueConstraint("school_id", "code", name="courses_school_code_unique"),
    )


class CourseOffering(Base):
    __tablename__ = "course_offerings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    course_id: Mapped[int] = mapped_column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    stream_id: Mapped[int] = mapped_column(Integer, ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    semester: Mapped[str] = mapped_column(String(20), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=30, server_default="30")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT", server_default="DRAFT")
    lifecycle_stage: Mapped[str] = mapped_column(
        String(20), nullable=False, default="DRAFT", server_default="DRAFT"
    )
    primary_teacher_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_course_offerings_school_id", "school_id"),
        Index("idx_course_offerings_course_id", "course_id"),
        UniqueConstraint("school_id", "code", name="course_offerings_school_code_unique"),
        UniqueConstraint(
            "school_id",
            "course_id",
            "academic_year",
            "semester",
            "class_id",
            "stream_id",
            name="course_offerings_school_course_period_group_unique",
        ),
    )


class OfferingTeacher(Base):
    """A lecturer on an offering. At most one active PRIMARY (partial unique index); an offering
    needs exactly one to become ACTIVE. Ending or replacing keeps the row as history."""

    __tablename__ = "offering_teachers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    offering_id: Mapped[int] = mapped_column(Integer, ForeignKey("course_offerings.id", ondelete="CASCADE"), nullable=False)
    teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # PRIMARY | ASSISTANT | SUPPORTING
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE", server_default="ACTIVE")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    end_reason: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)

    __table_args__ = (
        Index("idx_offering_teachers_offering", "offering_id"),
        Index("offering_teachers_one_primary", "offering_id", unique=True,
              postgresql_where=text("role = 'PRIMARY' AND status = 'ACTIVE'")),
    )


class CoursePrerequisite(Base):
    """A course that must be passed before registering for another (no cycles)."""

    __tablename__ = "course_prerequisites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    course_id: Mapped[int] = mapped_column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    requires_course_id: Mapped[int] = mapped_column(Integer, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)

    __table_args__ = (UniqueConstraint("course_id", "requires_course_id", name="course_prerequisites_pair_unique"),)
