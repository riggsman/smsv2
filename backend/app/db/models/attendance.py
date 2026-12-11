"""SQLAlchemy models - Attendance & Timetable."""

from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, String, Integer, DateTime, ForeignKey, Index, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class StudentAttendance(Base):
    __tablename__ = "student_attendance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    stream_id: Mapped[int] = mapped_column(Integer, ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False)
    teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # PRESENT | ABSENT | LATE | EXCUSED
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_student_attendance_school_id", "school_id"),
        Index("idx_student_attendance_student_date", "student_id", "date"),
        Index("idx_student_attendance_class_stream_date", "class_id", "stream_id", "date"),
    )

    school = relationship("School")
    student = relationship("Student", back_populates="attendance")
    class_obj = relationship("Class", back_populates="student_attendance")
    stream = relationship("Stream", back_populates="student_attendance")
    subject = relationship("Subject", back_populates="student_attendance")
    teacher = relationship("Teacher")


class TeacherAttendance(Base):
    __tablename__ = "teacher_attendance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # PRESENT | ABSENT | LATE | ON_LEAVE
    check_in: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    check_out: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    taught_periods: Mapped[int] = mapped_column(Integer, default=0)
    missed_periods: Mapped[int] = mapped_column(Integer, default=0)
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_teacher_attendance_school_id", "school_id"),
        Index("idx_teacher_attendance_teacher_date", "teacher_id", "date"),
    )

    school = relationship("School")
    teacher = relationship("Teacher")


class Timetable(Base):
    __tablename__ = "timetable"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    day: Mapped[int] = mapped_column(Integer, nullable=False)  # 1=Mon .. 5=Fri
    period: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..N
    start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    stream_id: Mapped[int] = mapped_column(Integer, ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False)
    teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    classroom_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("classrooms.id", ondelete="RESTRICT"), nullable=True)
    course_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # For university courses not tied to class/stream
    swapped: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_timetable_school_id", "school_id"),
        Index("idx_timetable_year", "academic_year"),
        Index("idx_timetable_day_period", "day", "period"),
        Index("idx_timetable_course_id", "course_id"),
        UniqueConstraint("school_id", "academic_year", "day", "period", "class_id", "stream_id", name="timetable_class_stream_slot_unique"),
        UniqueConstraint("school_id", "academic_year", "day", "period", "teacher_id", name="timetable_teacher_slot_unique"),
        UniqueConstraint("school_id", "academic_year", "day", "period", "classroom_id", name="timetable_classroom_slot_unique"),
    )

    school = relationship("School")
    class_obj = relationship("Class", back_populates="timetable")
    stream = relationship("Stream", back_populates="timetable")
    subject = relationship("Subject", back_populates="timetable")
    teacher = relationship("Teacher")
    classroom = relationship("Classroom")


class TimetableSettings(Base):
    __tablename__ = "timetable_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    school_days: Mapped[list] = mapped_column(JSON, default=[1, 2, 3, 4, 5])  # 1=Mon .. 5=Fri
    periods_per_day: Mapped[int] = mapped_column(Integer, default=7)
    start_time: Mapped[str] = mapped_column(String(10), default="08:00")
    end_time: Mapped[str] = mapped_column(String(10), default="15:30")
    break_time: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    lunch_time: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_timetable_settings_school_id", "school_id"),
        UniqueConstraint("school_id", "academic_year", name="timetable_settings_school_year_unique"),
    )

    school = relationship("School")


class UniversityCourseEnrollment(Base):
    __tablename__ = "university_course_enrollments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False)
    course_id: Mapped[str] = mapped_column(String(100), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    term: Mapped[int] = mapped_column(Integer, nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", server_default="ACTIVE")

    __table_args__ = (
        Index("idx_university_course_enrollments_school_id", "school_id"),
        Index("idx_university_course_enrollments_student_id", "student_id"),
        Index("idx_university_course_enrollments_year_term", "academic_year", "term"),
        UniqueConstraint("school_id", "student_id", "course_id", "academic_year", "term", name="university_course_enrollments_unique"),
    )

    school = relationship("School")
    student = relationship("Student")


class TimetableSlotSwap(Base):
    """A teacher asks another teacher to exchange two existing lesson slots."""

    __tablename__ = "timetable_slot_swaps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    requester_entry_id: Mapped[int] = mapped_column(Integer, ForeignKey("timetable.id", ondelete="RESTRICT"), nullable=False)
    counterpart_entry_id: Mapped[int] = mapped_column(Integer, ForeignKey("timetable.id", ondelete="RESTRICT"), nullable=False)
    requester_teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    counterpart_teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING", server_default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("idx_timetable_slot_swaps_school", "school_id", "status"),
        Index("idx_timetable_slot_swaps_counterpart", "counterpart_teacher_id", "status"),
    )

    school = relationship("School")
