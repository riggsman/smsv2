"""SQLAlchemy models - Fees & Payments."""

from datetime import date, datetime
from typing import Optional
from sqlalchemy import String, Text, Integer, Date, DateTime, ForeignKey, Index, Numeric, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class FeeStructure(Base):
    __tablename__ = "fee_structures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False)
    fee_type: Mapped[str] = mapped_column(String(30), nullable=False)  # TUITION | REGISTRATION | UNIFORM | PTA | OTHER
    amount: Mapped[int] = mapped_column(Integer, nullable=False)  # XAF cents
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_fee_structures_school_id", "school_id"),
        Index("idx_fee_structures_year_class", "academic_year", "class_id"),
    )

    school = relationship("School")
    class_obj = relationship("Class", back_populates="fee_structures")


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    owner_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="STUDENT", server_default="STUDENT"
    )
    student_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=True)
    subscription_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    plan_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    period_start: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    period_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    total_amount: Mapped[int] = mapped_column(Integer, nullable=False)  # XAF cents
    # Fees before adjustments, and the net of approved adjustments (reductions minus charges).
    # total_amount = gross_amount - adjustment_amount.
    gross_amount: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    adjustment_amount: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    paid_amount: Mapped[int] = mapped_column(Integer, default=0)
    balance: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="UNPAID")  # UNPAID | PARTIAL | PAID | OVERPAID
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_invoices_school_id", "school_id"),
        Index("idx_invoices_student", "student_id"),
        Index("idx_invoices_status", "status"),
        Index("idx_invoices_owner_type", "owner_type"),
        Index("idx_invoices_subscription", "subscription_id"),
    )

    school = relationship("School")
    student = relationship("Student", back_populates="invoices")
    payments = relationship("Payment", back_populates="invoice")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    invoice_id: Mapped[int] = mapped_column(Integer, ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=True)
    subscription_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    plan_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)  # XAF cents
    method: Mapped[str] = mapped_column(String(20), nullable=False)  # CASH | BANK | MOMO | ORANGE
    purpose: Mapped[str] = mapped_column(String(50), nullable=False, default="TUITION", server_default="TUITION")  # TUITION | REGISTRATION | UNIFORM | PTA | EXAM | OTHER
    status: Mapped[str] = mapped_column(String(20), default="PENDING")  # PENDING | CONFIRMED | FAILED | MISMATCH | REVERSED
    momo_transaction_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    receipt_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    receipt_pdf_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_by: Mapped[int] = mapped_column(Integer, nullable=False)
    received_at: Mapped[Optional[date]] = mapped_column(Date, nullable=True)  # date cash/bank money was received
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    provider_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_payments_school_id", "school_id"),
        Index("idx_payments_invoice", "invoice_id"),
        Index("idx_payments_student", "student_id"),
        Index("idx_payments_method_status", "method", "status"),
        Index("idx_payments_momo_tx", "momo_transaction_id"),
        Index("idx_payments_purpose", "purpose"),
        Index("idx_payments_subscription", "subscription_id"),
        Index("idx_payments_provider_reference", "provider_reference"),
    )

    school = relationship("School")
    invoice = relationship("Invoice", back_populates="payments")
    student = relationship("Student")
    receipt = relationship("Receipt", back_populates="payment", uselist=False)


class Receipt(Base):
    __tablename__ = "receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    payment_id: Mapped[int] = mapped_column(Integer, ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False, unique=True)
    receipt_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)  # REC-YYYY-XXXXX
    student_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    amount: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    method: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    pdf_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    downloaded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    downloaded_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_receipts_school_id", "school_id"),
        Index("idx_receipts_receipt_number", "receipt_number"),
    )

    school = relationship("School")
    payment = relationship("Payment", back_populates="receipt")


class ParentPaymentGuard(Base):
    """Failed payment codes for one parent. Three failures pause payments for three days."""

    __tablename__ = "parent_payment_guards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    failed_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    suspended_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("school_id", "user_id", name="parent_payment_guards_user_unique"),
        Index("idx_parent_payment_guards_user", "school_id", "user_id"),
    )


class PaymentOtpChallenge(Base):
    """A one-time code that must be accepted before a Mobile Money payment is created."""

    __tablename__ = "payment_otp_challenges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    invoice_id: Mapped[int] = mapped_column(Integer, nullable=False)
    admission_number: Mapped[str] = mapped_column(String(50), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(30), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    token_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    channel: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    consumed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_payment_otp_user", "school_id", "user_id"),
    )


class FeeAdjustment(Base):
    """A discount, scholarship, waiver or exemption that lowers a student's fees, or a
    charge (library fine) that raises them. Only APPROVED adjustments change the invoice."""

    __tablename__ = "fee_adjustments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(Integer, ForeignKey("schools.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False)
    invoice_id: Mapped[int] = mapped_column(Integer, ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # DISCOUNT | SCHOLARSHIP | WAIVER | EXEMPTION | LIBRARY_FINE
    fee_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)  # None = whole invoice
    mode: Mapped[str] = mapped_column(String(10), nullable=False)  # PERCENT | AMOUNT
    value: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)  # XAF, worked out when requested
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING", server_default="PENDING")
    requested_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_note: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_fee_adjustments_school_student", "school_id", "student_id"),
        Index("idx_fee_adjustments_invoice", "invoice_id"),
    )
