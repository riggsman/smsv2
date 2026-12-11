"""SQLAlchemy models - Promotion & Audit."""

from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey, Index, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PromotionRule(Base):
    __tablename__ = "promotion_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    level: Mapped[str] = mapped_column(String(30), nullable=False)
    class_from: Mapped[str] = mapped_column(String(50), nullable=False)
    min_average: Mapped[float] = mapped_column(Float, nullable=False)
    max_failed_subjects: Mapped[int] = mapped_column(Integer, nullable=False)
    min_attendance: Mapped[float] = mapped_column(Float, nullable=False)
    fees_must_be_paid: Mapped[bool] = mapped_column(Boolean, default=False)
    exam_required: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    repeat_limit: Mapped[int] = mapped_column(Integer, default=2)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_promotion_rules_school_id", "school_id"),
        Index("idx_promotion_rules_year_level", "academic_year", "level"),
    )

    school = relationship("School")


class PromotionResult(Base):
    __tablename__ = "promotion_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False)
    year_from: Mapped[str] = mapped_column(String(20), nullable=False)
    year_to: Mapped[str] = mapped_column(String(20), nullable=False)
    class_from: Mapped[str] = mapped_column(String(50), nullable=False)
    class_to: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    average: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)  # PROMOTED | REPEAT | COUNCIL | BLOCKED | GRADUATED
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    approved_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_promotion_results_school_id", "school_id"),
        Index("idx_promotion_results_student_year", "student_id", "year_from"),
        Index("idx_promotion_results_decision", "decision"),
    )

    school = relationship("School")
    student = relationship("Student")
    approver = relationship("User")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)  # CREATE | UPDATE | DELETE | LOGIN | LOGOUT | PAYMENT | PROMOTION | GRADE_CHANGE
    entity: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    old_value: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    new_value: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    ip: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    academic_year: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_audit_logs_school_id", "school_id"),
        Index("idx_audit_logs_user_id", "user_id"),
        Index("idx_audit_logs_entity", "entity", "entity_id"),
        Index("idx_audit_logs_at", "at"),
        Index("idx_audit_logs_academic_year", "academic_year"),
    )

    school = relationship("School")
    user = relationship("User")
