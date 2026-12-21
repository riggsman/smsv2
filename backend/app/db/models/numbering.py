"""Admission (matricule) numbering: institution codes, branches, academic units, counters.

A number is built from parts that are all read from the database::

    {institution code}{branch code?}{year code}{unit code?}{serial}
    TS 26 0001          -> TS260001       (primary / secondary)
    TS K 26 0001        -> TSK260001      (secondary, Kumba branch)
    TS 26 ENG 0001      -> TS26ENG0001    (university)
    TS K 26 ENG 0001    -> TSK26ENG0001   (university, Kumba branch)

The year code lives on ``academic_calendars.year_code``.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class InstitutionCode(Base):
    """The letters that open every admission number of an institution (TS)."""

    __tablename__ = "institution_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    code: Mapped[str] = mapped_column(String(6), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SchoolBranch(Base):
    """A campus of an institution, such as Kumba (K) or Buea (B)."""

    __tablename__ = "school_branches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(3), nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("school_id", "code", name="school_branches_school_code_unique"),
        UniqueConstraint("school_id", "name", name="school_branches_school_name_unique"),
        Index("idx_school_branches_school_id", "school_id"),
    )


class AcademicUnit(Base):
    """A university school or faculty (Engineering = ENG).

    Rows with ``school_id`` NULL form the system list that institutions pick from.
    """

    __tablename__ = "academic_units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(4), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("school_id", "code", name="academic_units_school_code_unique"),
        Index(
            "academic_units_system_code_unique",
            "code",
            unique=True,
            postgresql_where=text("school_id IS NULL"),
        ),
        Index("idx_academic_units_school_id", "school_id"),
    )


class RegistrationSequence(Base):
    """Last serial issued for one institution + branch + year + unit.

    ``branch_id`` and ``unit_id`` are 0 when the number has no branch or unit, so the
    unique key works with ``INSERT ... ON CONFLICT``.
    """

    __tablename__ = "registration_sequences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False
    )
    branch_id: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    unit_id: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_value: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "school_id", "branch_id", "academic_year", "unit_id",
            name="registration_sequences_scope_unique",
        ),
    )


class UserBranchScope(Base):
    """Limits a staff member to some branches of their school (branch administrator).
    A user without rows sees every branch."""

    __tablename__ = "user_branch_scopes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    branch_id: Mapped[int] = mapped_column(Integer, ForeignKey("school_branches.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (UniqueConstraint("user_id", "branch_id", name="user_branch_scopes_unique"),)
