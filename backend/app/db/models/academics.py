"""SQLAlchemy models - Academics (assessments, grades, remark rules, report cards)."""

from datetime import date, datetime
from typing import Optional
from sqlalchemy import String, Integer, Float, Date, DateTime, ForeignKey, Boolean, Index, Text, UniqueConstraint, CheckConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    stream_id: Mapped[int] = mapped_column(Integer, ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False)
    term: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 | 2 | 3
    sequence: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-6
    type: Mapped[str] = mapped_column(String(20), nullable=False)  # SEQUENCE | EXAM | CA
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    max_mark: Mapped[float] = mapped_column(Float, nullable=False)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)  # students see only published marks
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_assessments_school_id", "school_id"),
        Index("idx_assessments_year", "academic_year"),
        Index("idx_assessments_class_stream_subject_term", "class_id", "stream_id", "subject_id", "term"),
    )

    school = relationship("School")
    class_obj = relationship("Class")
    stream = relationship("Stream")
    subject = relationship("Subject")
    grades = relationship("Grade", back_populates="assessment")


class Grade(Base):
    __tablename__ = "grades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False)
    assessment_id: Mapped[int] = mapped_column(Integer, ForeignKey("assessments.id", ondelete="RESTRICT"), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False)
    mark: Mapped[float] = mapped_column(Float, nullable=False)
    max_mark: Mapped[float] = mapped_column(Float, nullable=False)
    teacher_id: Mapped[int] = mapped_column(Integer, ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT", server_default="DRAFT")
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    entered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_grades_school_id", "school_id"),
        Index("idx_grades_student", "student_id"),
        Index("idx_grades_assessment", "assessment_id"),
        Index("idx_grades_approval_status", "approval_status"),
        UniqueConstraint("student_id", "assessment_id", name="grades_student_assessment_unique"),
        CheckConstraint("mark >= 0 AND mark <= max_mark", name="mark_range"),
    )

    school = relationship("School")
    student = relationship("Student", back_populates="grades")
    assessment = relationship("Assessment", back_populates="grades")
    subject = relationship("Subject")
    teacher = relationship("Teacher")
    history = relationship("GradeHistory", back_populates="grade")


class GradeHistory(Base):
    __tablename__ = "grade_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grade_id: Mapped[int] = mapped_column(Integer, ForeignKey("grades.id", ondelete="CASCADE"), nullable=False)
    old_mark: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    new_mark: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    changed_by: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("idx_grade_history_grade_id", "grade_id"),)

    grade = relationship("Grade", back_populates="history")


class RemarkRule(Base):
    __tablename__ = "remark_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    level: Mapped[str] = mapped_column(String(30), nullable=False)
    system: Mapped[str] = mapped_column(String(20), nullable=False)  # /20 | /100 | GPA
    min_mark: Mapped[float] = mapped_column(Float, nullable=False)
    max_mark: Mapped[float] = mapped_column(Float, nullable=False)
    grade: Mapped[str] = mapped_column(String(50), nullable=False)
    grade_point: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # GPA points for system GPA rules
    mention_fr: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    mention_en: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    remark_fr: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    remark_en: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_remark_rules_school_id", "school_id"),
        Index("idx_remark_rules_level_system_active", "level", "system", "active"),
    )

    school = relationship("School")


class ReportCard(Base):
    __tablename__ = "report_cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    term: Mapped[int] = mapped_column(Integer, nullable=False)  # period number: 1-3 for TERM, 1-2 for SEMESTER
    period_type: Mapped[str] = mapped_column(String(10), nullable=False, default="TERM", server_default="TERM")  # TERM | SEMESTER
    period_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)  # snapshot of resolved calendar
    period_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    average: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rank: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_students: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    mention: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    overall_remark: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    pdf_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")  # DRAFT | PUBLISHED | DOWNLOADED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_report_cards_school_id", "school_id"),
        Index("idx_report_cards_student_year_term", "student_id", "academic_year", "term"),
    )

    school = relationship("School")
    student = relationship("Student")


class TermLock(Base):
    """A locked term for one class, stream and subject. Grades for locked assessments cannot change."""

    __tablename__ = "term_locks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    term: Mapped[int] = mapped_column(Integer, nullable=False)  # period number, 1-3
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    stream_id: Mapped[int] = mapped_column(Integer, ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False)
    locked_by: Mapped[int] = mapped_column(Integer, nullable=False)
    locked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint(
            "school_id", "academic_year", "term", "class_id", "stream_id", "subject_id",
            name="term_locks_unique",
        ),
        Index("idx_term_locks_school_id", "school_id"),
    )


class ApprovalStage(Base):
    """One step of a school's results approval chain, in order. The default for universities is
    Head of Department -> Faculty Dean -> Examination Officer -> Academic Board / Senate."""

    __tablename__ = "approval_stages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    role_code: Mapped[str] = mapped_column(String(50), nullable=False)

    __table_args__ = (UniqueConstraint("school_id", "position", name="approval_stages_position_unique"),)


class ResultBatch(Base):
    """The marks of one subject for one class, stream and period, moving through the approval
    chain: DRAFT -> UNDER_REVIEW (stage n) -> APPROVED -> PUBLISHED; RETURNED goes back for
    correction; WITHHELD stops publication."""

    __tablename__ = "result_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    term: Mapped[int] = mapped_column(Integer, nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    stream_id: Mapped[int] = mapped_column(Integer, ForeignKey("streams.id", ondelete="RESTRICT"), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False)
    offering_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("course_offerings.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT", server_default="DRAFT")
    current_stage: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    submitted_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("school_id", "academic_year", "term", "class_id", "stream_id", "subject_id",
                         name="result_batches_group_unique"),
    )


class ResultBatchAction(Base):
    """Every step taken on a batch, with who, which stage and the comment (append-only)."""

    __tablename__ = "result_batch_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[int] = mapped_column(Integer, ForeignKey("result_batches.id", ondelete="CASCADE"), nullable=False)
    stage: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)  # SUBMIT | APPROVE | RETURN | WITHHOLD | PUBLISH | REOPEN
    actor_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("idx_result_batch_actions_batch", "batch_id"),)
