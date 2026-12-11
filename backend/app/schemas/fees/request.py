"""Fees request schemas."""

from datetime import date

from pydantic import BaseModel, Field
from typing import Literal, Optional


class FeeStructureCreateRequest(BaseModel):
    academic_year: str
    class_id: int
    fee_type: str = Field(..., description="TUITION | REGISTRATION | UNIFORM | PTA | OTHER")
    amount: int = Field(..., gt=0, description="Amount in XAF cents")
    description: Optional[str] = None


class FeeStructureUpdateRequest(BaseModel):
    fee_type: Optional[str] = None
    amount: Optional[int] = Field(default=None, gt=0)
    description: Optional[str] = None


PaymentPurpose = Literal["TUITION", "REGISTRATION", "UNIFORM", "PTA", "EXAM", "OTHER"]


class CashPaymentCreateRequest(BaseModel):
    invoice_id: int
    amount: int = Field(..., gt=0, description="Amount in XAF cents")
    method: str = Field(..., description="CASH | BANK")
    purpose: PaymentPurpose = Field(default="TUITION", description="What the payment is for")
    received_at: date = Field(..., description="Date the money was received (YYYY-MM-DD)")
    notes: Optional[str] = Field(default=None, max_length=500)


class MoMoOtpRequest(BaseModel):
    invoice_id: int
    admission_number: str = Field(..., min_length=1, max_length=50)
    amount: int = Field(..., gt=0)
    provider: str = Field(..., description="MTN | ORANGE")
    phone_number: str = Field(..., min_length=8)


class MoMoOtpVerifyRequest(BaseModel):
    challenge_id: int
    code: str = Field(..., min_length=4, max_length=8)


class MoMoInitiateRequest(BaseModel):
    invoice_id: int
    admission_number: str = Field(..., min_length=1, max_length=50, description="Child admission number")
    amount: int = Field(..., gt=0, description="Amount in XAF cents")
    provider: str = Field(..., description="MTN | ORANGE")
    phone_number: str = Field(..., description="Phone number E.164 without +")
    idempotency_key: str
    otp_token: str = Field(..., min_length=10)


class PaymentReversalRequest(BaseModel):
    reason: str = Field(..., description="Reason for reversal request")
