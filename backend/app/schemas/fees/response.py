"""Fees response schemas."""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel


class FeeStructureResponse(BaseModel):
    id: int
    school_id: int
    academic_year: str
    class_id: int
    fee_type: str
    amount: int
    description: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InvoiceResponse(BaseModel):
    id: int
    school_id: int
    student_id: Optional[int] = None
    academic_year: str
    total_amount: int
    # Fees before adjustments and the net of approved adjustments (total = gross - adjustment).
    gross_amount: Optional[int] = None
    adjustment_amount: int = 0
    paid_amount: int
    balance: int
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InvoiceItemResponse(BaseModel):
    fee_type: str
    amount: int


class InvoiceDetailResponse(BaseModel):
    id: int
    student_id: Optional[int] = None
    student_name: str
    class_display: str
    academic_year: str
    total_amount: int
    gross_amount: Optional[int] = None
    adjustment_amount: int = 0
    paid_amount: int
    balance: int
    status: str
    items: list[InvoiceItemResponse]
    adjustments: list[dict] = []
    created_at: datetime


class PaymentResponse(BaseModel):
    id: int
    invoice_id: int
    student_id: Optional[int] = None
    amount: int
    method: str
    purpose: str
    received_at: Optional[date]
    notes: Optional[str]
    status: str
    momo_transaction_id: Optional[str]
    receipt_number: Optional[str]
    receipt_pdf_url: Optional[str]
    created_by: int
    confirmed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PaymentInitiateResponse(BaseModel):
    payment_id: int
    status: str
    provider: str
    phone_number: str
    amount: int
    expires_at: str
    expiresAt: str
    message: str


class ReceiptResponse(BaseModel):
    id: int
    school_id: int
    payment_id: int
    receipt_number: str
    pdf_url: Optional[str]
    downloaded_at: Optional[datetime]
    downloaded_by: Optional[int]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
