from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, unique=True)
    registration_number: Mapped[str] = mapped_column(String(50), nullable=False)
    # The number the student had before the switch to the coded format.
    previous_registration_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    branch_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("school_branches.id", ondelete="SET NULL"), nullable=True
    )
    academic_unit_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("academic_units.id", ondelete="SET NULL"), nullable=True
    )
    birth_place: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    institution_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    student_category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    previous_school: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    guardian_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    guardian_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    guardian_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    guardian_relationship: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    guardian_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    emergency_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    emergency_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    emergency_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    emergency_relationship: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    emergency_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    application_status: Mapped[str] = mapped_column(String(30), default="SUBMITTED", server_default="SUBMITTED", nullable=False)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_student_profiles_school_id", "school_id"),
        Index("idx_student_profiles_registration_number", "registration_number"),
        UniqueConstraint("school_id", "registration_number", name="student_profiles_school_registration_unique"),
    )


class AdmissionDocument(Base):
    __tablename__ = "admission_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    document_type: Mapped[str] = mapped_column(String(50), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    uploaded_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_admission_documents_school_id", "school_id"),
        Index("idx_admission_documents_student_id", "student_id"),
    )
