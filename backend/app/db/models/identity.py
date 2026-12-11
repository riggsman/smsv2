"""SQLAlchemy models - Identity & Tenancy."""

from datetime import datetime
from typing import Optional, List
from sqlalchemy import String, Text, DateTime, ForeignKey, Integer, Boolean, Index, UniqueConstraint, CheckConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.db.base import Base


class InstitutionType(Base):
    __tablename__ = "institution_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False, server_default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("idx_institution_types_status", "status"),)

    schools = relationship("School", back_populates="institution_type", foreign_keys="School.institution_type_id")


class School(Base):
    __tablename__ = "schools"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    section: Mapped[str] = mapped_column(String(20), nullable=False)  # FR | EN | BILINGUAL
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    logo: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")  # ACTIVE | SUSPENDED | CLOSED
    institution_type_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("institution_types.id", ondelete="SET NULL"),
        nullable=True,
    )
    code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, unique=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    motto: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    language: Mapped[str] = mapped_column(String(5), default="FR", server_default="FR", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Douala", server_default="Africa/Douala", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_schools_status", "status"),
        Index("idx_schools_institution_type_id", "institution_type_id"),
    )

    institution_type = relationship("InstitutionType", back_populates="schools", foreign_keys=[institution_type_id])
    memberships = relationship("InstitutionMembership", back_populates="school", passive_deletes=True)
    users = relationship("User", back_populates="school", foreign_keys="User.school_id")
    teachers = relationship("Teacher", back_populates="school", foreign_keys="Teacher.school_id")
    students = relationship("Student", back_populates="school", foreign_keys="Student.school_id")
    parents = relationship("Parent", back_populates="school", foreign_keys="Parent.school_id")
    classes = relationship("Class", back_populates="school", foreign_keys="Class.school_id")
    streams = relationship("Stream", back_populates="school", foreign_keys="Stream.school_id")
    classrooms = relationship("Classroom", back_populates="school", foreign_keys="Classroom.school_id")
    subjects = relationship("Subject", back_populates="school", foreign_keys="Subject.school_id")
    fee_structures = relationship("FeeStructure", back_populates="school", foreign_keys="FeeStructure.school_id")
    promotion_rules = relationship("PromotionRule", back_populates="school", foreign_keys="PromotionRule.school_id")
    remark_rules = relationship("RemarkRule", back_populates="school", foreign_keys="RemarkRule.school_id")
    audit_logs = relationship("AuditLog", back_populates="school", foreign_keys="AuditLog.school_id")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=True)
    user_type: Mapped[str] = mapped_column(String(20), default="TENANT", server_default="TENANT", nullable=False)  # PLATFORM | TENANT
    role: Mapped[str] = mapped_column(String(30), nullable=False)  # SUPER_ADMIN | SCHOOL_ADMIN | PRINCIPAL | VICE_PRINCIPAL | BURSAR | PROPRIETOR | TEACHER | STUDENT | PARENT
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")  # ACTIVE | INACTIVE | DEACTIVATED
    language: Mapped[str] = mapped_column(String(5), default="FR")  # FR | EN - User preferred language
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_users_school_id", "school_id"),
        Index("idx_users_user_type", "user_type"),
        Index("idx_users_role", "role"),
        Index("idx_users_email", "email"),
        CheckConstraint(
            "(user_type = 'PLATFORM' AND school_id IS NULL) OR (user_type = 'TENANT' AND school_id IS NOT NULL)",
            name="ck_users_type_school",
        ),
    )

    school = relationship("School", back_populates="users", foreign_keys="User.school_id")
    memberships = relationship("InstitutionMembership", back_populates="user", passive_deletes=True)
    teacher = relationship("Teacher", back_populates="user", foreign_keys="Teacher.user_id")
    student = relationship("Student", back_populates="user", foreign_keys="Student.user_id")
    parent = relationship("Parent", back_populates="user", foreign_keys="Parent.user_id")


class InstitutionMembership(Base):
    __tablename__ = "institution_memberships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", server_default="ACTIVE", nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("school_id", "user_id", name="institution_memberships_school_user_unique"),
        Index("idx_institution_memberships_school_id", "school_id"),
        Index("idx_institution_memberships_user_id", "user_id"),
        Index("idx_institution_memberships_status", "status"),
    )

    school = relationship("School", back_populates="memberships", foreign_keys=[school_id])
    user = relationship("User", back_populates="memberships", foreign_keys=[user_id])


class Teacher(Base):
    __tablename__ = "teachers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, unique=True)
    specialty: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")  # ACTIVE | SUSPENDED | DEACTIVATED
    
    # New fields per SRS v1.5
    grade: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)       # e.g. "P1", "P2", "Grade A", "Senior Teacher"
    qualification: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # e.g. "DIPES II", "B.Ed", "Master's"
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    contract_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    
    suspension_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    suspended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("idx_teachers_school_id", "school_id"),)

    school = relationship("School", back_populates="teachers", foreign_keys="Teacher.school_id")
    user = relationship("User", back_populates="teacher", foreign_keys="Teacher.user_id")
    assignments = relationship("TeacherAssignment", back_populates="teacher", foreign_keys="TeacherAssignment.teacher_id")
    form_master_of = relationship("FormMaster", back_populates="teacher", foreign_keys="FormMaster.teacher_id")
    suspended_by_user = relationship("User", foreign_keys="Teacher.suspended_by")


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    dob: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # M | F | OTHER
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")  # ACTIVE | INACTIVE | TRANSFERRED | GRADUATED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("idx_students_school_id", "school_id"),)

    school = relationship("School", back_populates="students", foreign_keys="Student.school_id")
    user = relationship("User", back_populates="student", foreign_keys="Student.user_id")
    enrollments = relationship("Enrollment", back_populates="student", foreign_keys="Enrollment.student_id")
    grades = relationship("Grade", back_populates="student", foreign_keys="Grade.student_id")
    attendance = relationship("StudentAttendance", back_populates="student", foreign_keys="StudentAttendance.student_id")
    invoices = relationship("Invoice", back_populates="student", foreign_keys="Invoice.student_id")
    links = relationship("ParentLink", back_populates="student", foreign_keys="ParentLink.student_id")


class Parent(Base):
    __tablename__ = "parents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("idx_parents_school_id", "school_id"),)

    school = relationship("School", back_populates="parents", foreign_keys="Parent.school_id")
    user = relationship("User", back_populates="parent", foreign_keys="Parent.user_id")
    links = relationship("ParentLink", back_populates="parent", foreign_keys="ParentLink.parent_id")


class ParentLink(Base):
    __tablename__ = "parent_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    parent_id: Mapped[int] = mapped_column(Integer, ForeignKey("parents.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(30), nullable=False)  # FATHER | MOTHER | GUARDIAN | OTHER
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_parent_links_school_id", "school_id"),
        Index("idx_parent_links_parent_id", "parent_id"),
        Index("idx_parent_links_student_id", "student_id"),
        UniqueConstraint("parent_id", "student_id", name="parent_links_parent_student_unique"),
    )

    school = relationship("School", foreign_keys="ParentLink.school_id")
    parent = relationship("Parent", back_populates="links", foreign_keys="ParentLink.parent_id")
    student = relationship("Student", back_populates="links", foreign_keys="ParentLink.student_id")