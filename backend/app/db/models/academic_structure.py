"""SQLAlchemy models - Academic Structure."""

from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from sqlalchemy import String, Integer, Numeric, Text, DateTime, ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.db.base import Base


class Class(Base):
    __tablename__ = "classes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    section: Mapped[str] = mapped_column(String(20), nullable=False)  # FR | EN | BILINGUAL
    level: Mapped[str] = mapped_column(String(30), nullable=False)  # PRIMARY | SECONDARY | UNIVERSITY
    name: Mapped[str] = mapped_column(String(50), nullable=False)  # Form 1, 6e, Terminale
    cycle: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    # The campus the class runs at (school_branches); None = the main campus.
    branch_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("school_branches.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_classes_school_id", "school_id"),
        # One class of a name and level per campus.
        Index("classes_school_branch_name_level_unique", "school_id", func.coalesce(text("branch_id"), 0),
              "name", "level", unique=True),
    )

    school = relationship("School")
    stream_assignments = relationship("StreamAssignment", back_populates="class_obj")
    teacher_assignments = relationship("TeacherAssignment", back_populates="class_obj")
    form_masters = relationship("FormMaster", back_populates="class_obj")
    enrollments = relationship("Enrollment", back_populates="class_obj")
    assessments = relationship("Assessment", back_populates="class_obj")
    student_attendance = relationship("StudentAttendance", back_populates="class_obj")
    timetable = relationship("Timetable", back_populates="class_obj")
    fee_structures = relationship("FeeStructure", back_populates="class_obj")


class Stream(Base):
    __tablename__ = "streams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str] = mapped_column(String(10), nullable=False)  # A, B, C (PURE)
    capacity: Mapped[int] = mapped_column(Integer, default=45)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_streams_school_id", "school_id"),
        UniqueConstraint("school_id", "name", name="streams_school_name_unique"),
    )

    school = relationship("School")
    stream_assignments = relationship("StreamAssignment", back_populates="stream")
    teacher_assignments = relationship("TeacherAssignment", back_populates="stream")
    form_masters = relationship("FormMaster", back_populates="stream")
    enrollments = relationship("Enrollment", back_populates="stream")
    assessments = relationship("Assessment", back_populates="stream")
    student_attendance = relationship("StudentAttendance", back_populates="stream")
    timetable = relationship("Timetable", back_populates="stream")


class Classroom(Base):
    __tablename__ = "classrooms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False)  # Room 4
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    block: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    branch_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("school_branches.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("idx_classrooms_school_id", "school_id"),)

    school = relationship("School")
    stream_assignments = relationship("StreamAssignment", back_populates="classroom")
    timetable = relationship("Timetable", back_populates="classroom")


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    cycle: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    credits: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")  # GPA weight (higher education)
    coefficient: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("1"), server_default="1"
    )  # Weight of the subject in a school average (primary / secondary)
    department: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    level: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    semester: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    course_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_subjects_school_id", "school_id"),
        UniqueConstraint("school_id", "code", name="subjects_school_code_unique"),
    )

    school = relationship("School")
    teacher_assignments = relationship("TeacherAssignment", back_populates="subject")
    assessments = relationship("Assessment", back_populates="subject")
    grades = relationship("Grade", back_populates="subject")
    student_attendance = relationship("StudentAttendance", back_populates="subject")
    timetable = relationship("Timetable", back_populates="subject")


class StreamAssignment(Base):
    __tablename__ = "stream_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)  # 2026-2027
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    stream_id: Mapped[int] = mapped_column(Integer, ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False)
    classroom_id: Mapped[int] = mapped_column(Integer, ForeignKey("classrooms.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_stream_assignments_school_id", "school_id"),
        Index("idx_stream_assignments_year", "academic_year"),
        UniqueConstraint("school_id", "academic_year", "class_id", "stream_id", name="stream_assignments_unique"),
    )

    school = relationship("School")
    class_obj = relationship("Class", back_populates="stream_assignments")
    stream = relationship("Stream", back_populates="stream_assignments")
    classroom = relationship("Classroom", back_populates="stream_assignments")


class ClassSection(Base):
    """Language section catalogue set by the platform, not by a tenant."""

    __tablename__ = "class_sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False, server_default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("idx_class_sections_status", "status"),)


class ClassForm(Base):
    """Form or class name for a cycle, configured by the platform."""

    __tablename__ = "class_forms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cycle: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False, server_default="0")
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False, server_default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_class_forms_cycle_status", "cycle", "status"),
        UniqueConstraint("cycle", "name", name="class_forms_cycle_name_unique"),
    )
