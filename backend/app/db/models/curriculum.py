from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.academic_structure import Subject


class GceCourse(Base):
    __tablename__ = "gce_courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    board_code: Mapped[str] = mapped_column(String(10), nullable=False)
    exam_level: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    is_compulsory: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    has_practical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_gce_courses_exam_level", "exam_level"),
        UniqueConstraint("board_code", name="gce_courses_board_code_unique"),
    )

    series_links: Mapped[list["GceSeriesCourse"]] = relationship("GceSeriesCourse", back_populates="course")
    school_links: Mapped[list["SchoolCurriculumCourse"]] = relationship("SchoolCurriculumCourse", back_populates="gce_course")


class GceSeries(Base):
    __tablename__ = "gce_series"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(10), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    track: Mapped[str] = mapped_column(String(30), nullable=False)
    exam_level: Mapped[str] = mapped_column(String(20), nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False, default="GCE_BOARD", server_default="GCE_BOARD")
    legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_gce_series_track", "track"),
        UniqueConstraint("code", name="gce_series_code_unique"),
    )

    course_links: Mapped[list["GceSeriesCourse"]] = relationship("GceSeriesCourse", back_populates="series")
    school_links: Mapped[list["SchoolCurriculumSeries"]] = relationship("SchoolCurriculumSeries", back_populates="gce_series")


class GceSeriesCourse(Base):
    __tablename__ = "gce_series_courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    series_id: Mapped[int] = mapped_column(Integer, ForeignKey("gce_series.id", ondelete="CASCADE"), nullable=False)
    course_id: Mapped[int] = mapped_column(Integer, ForeignKey("gce_courses.id", ondelete="CASCADE"), nullable=False)
    requirement_type: Mapped[str] = mapped_column(String(20), nullable=False, default="CORE", server_default="CORE")
    choice_group: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_gce_series_courses_series_id", "series_id"),
        UniqueConstraint("series_id", "course_id", name="gce_series_courses_unique"),
    )

    series: Mapped[GceSeries] = relationship("GceSeries", back_populates="course_links")
    course: Mapped[GceCourse] = relationship("GceCourse", back_populates="series_links")


class SchoolCurriculumCourse(Base):
    __tablename__ = "school_curriculum_courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False)
    gce_course_id: Mapped[int] = mapped_column(Integer, ForeignKey("gce_courses.id", ondelete="CASCADE"), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_school_curriculum_courses_school_id", "school_id"),
        UniqueConstraint("school_id", "gce_course_id", name="school_curriculum_courses_gce_unique"),
        UniqueConstraint("school_id", "subject_id", name="school_curriculum_courses_subject_unique"),
    )

    gce_course: Mapped[GceCourse] = relationship("GceCourse", back_populates="school_links")
    subject: Mapped["Subject"] = relationship("Subject")


class SchoolCurriculumSeries(Base):
    __tablename__ = "school_curriculum_series"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False)
    gce_series_id: Mapped[int] = mapped_column(Integer, ForeignKey("gce_series.id", ondelete="CASCADE"), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_school_curriculum_series_school_id", "school_id"),
        UniqueConstraint("school_id", "gce_series_id", name="school_curriculum_series_unique"),
    )

    gce_series: Mapped[GceSeries] = relationship("GceSeries", back_populates="school_links")
