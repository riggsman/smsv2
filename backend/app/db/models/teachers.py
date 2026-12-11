"""SQLAlchemy models - Teachers."""

from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, ForeignKey, Integer, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TeacherAssignment(Base):
    __tablename__ = "teacher_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    stream_id: Mapped[int] = mapped_column(Integer, ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_teacher_assignments_school_id", "school_id"),
        Index("idx_teacher_assignments_year", "academic_year"),
        Index("idx_teacher_assignments_teacher", "teacher_id"),
        UniqueConstraint(
            "school_id", "academic_year", "teacher_id", "subject_id", "class_id", "stream_id",
            name="teacher_assignments_unique",
        ),
    )

    school = relationship("School")
    teacher = relationship("Teacher", back_populates="assignments")
    subject = relationship("Subject")
    class_obj = relationship("Class", back_populates="teacher_assignments")
    stream = relationship("Stream", back_populates="teacher_assignments")


class FormMaster(Base):
    __tablename__ = "form_masters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    stream_id: Mapped[int] = mapped_column(Integer, ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False)
    teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_form_masters_school_id", "school_id"),
        Index("idx_form_masters_year", "academic_year"),
        UniqueConstraint("school_id", "academic_year", "class_id", "stream_id", name="form_masters_unique"),
    )

    school = relationship("School")
    class_obj = relationship("Class", back_populates="form_masters")
    stream = relationship("Stream", back_populates="form_masters")
    teacher = relationship("Teacher", back_populates="form_master_of")
