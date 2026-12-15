"""Tenant subscription API schemas."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.modules.subscriptions.access import RENEWAL_URL


class SubscriptionPlanResponse(BaseModel):
    id: int
    code: str
    name: str
    description: Optional[str] = None
    price_xaf: int
    billing_period: str
    duration_days: int
    is_active: bool
    max_students: Optional[int] = None
    max_users: Optional[int] = None
    sort_order: int = 0

    model_config = {"from_attributes": True}


class SubscriptionPlanCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None
    price_xaf: int = Field(..., ge=0)
    billing_period: str = Field(default="MONTHLY", pattern="^(MONTHLY|QUARTERLY|ANNUAL)$")
    duration_days: int = Field(..., gt=0)
    is_active: bool = True
    max_students: Optional[int] = Field(default=None, ge=0)
    max_users: Optional[int] = Field(default=None, ge=0)
    sort_order: int = 0


class SubscriptionPlanUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    description: Optional[str] = None
    price_xaf: Optional[int] = Field(default=None, ge=0)
    billing_period: Optional[str] = Field(
        default=None, pattern="^(MONTHLY|QUARTERLY|ANNUAL)$"
    )
    duration_days: Optional[int] = Field(default=None, gt=0)
    is_active: Optional[bool] = None
    max_students: Optional[int] = Field(default=None, ge=0)
    max_users: Optional[int] = Field(default=None, ge=0)
    sort_order: Optional[int] = None


class SubscriptionAccessResponse(BaseModel):
    id: Optional[int] = None
    state: str
    expires_at: Optional[str] = None
    hard_block_at: Optional[str] = None
    allow_login: bool
    allow_downloads: bool
    plan: Optional[str] = None
    plan_details: Optional[dict[str, Any]] = None
    renewal_url: str = RENEWAL_URL
    message: Optional[str] = None
    school_id: Optional[int] = None
    subscription_id: Optional[int] = None
    status: Optional[str] = None


class SubscriptionCurrentResponse(BaseModel):
    access: SubscriptionAccessResponse
    school_id: int
    starts_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    last_payment_id: Optional[int] = None
    # The institution's actual subscription: price paid, billing period, real length.
    details: Optional[dict[str, Any]] = None


class SubscriptionCheckoutRequest(BaseModel):
    plan_id: int
    action: str = Field(default="RENEWAL", pattern="^(NEW|RENEWAL|UPGRADE)$")
    method: str = Field(default="MOMO", pattern="^(MOMO|ORANGE|CASH|BANK)$")
    phone_number: Optional[str] = None


class SubscriptionCheckoutResponse(BaseModel):
    payment_id: int
    invoice_id: int
    amount: int
    status: str
    purpose: str
    method: str
    provider_reference: Optional[str] = None
    provider: str
    phone_number: Optional[str] = None
    expires_at: str
    expiresAt: str
    message: str


class SubscriptionPaymentResponse(BaseModel):
    id: int
    invoice_id: int
    amount: int
    method: str
    purpose: str
    status: str
    plan_id: Optional[int] = None
    provider_reference: Optional[str] = None
    failure_reason: Optional[str] = None
    confirmed_at: Optional[datetime] = None
    receipt_id: Optional[int] = None
    receipt_number: Optional[str] = None
    receipt_pdf_url: Optional[str] = None


class SubscriptionAdjustRequest(BaseModel):
    plan_id: Optional[int] = None
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|CANCELLED)$")
    starts_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class PlatformSubscriptionResponse(BaseModel):
    id: int
    school_id: int
    school_name: Optional[str] = None
    plan_id: int
    plan_code: Optional[str] = None
    plan_name: Optional[str] = None
    status: str
    starts_at: datetime
    expires_at: datetime
    cancelled_at: Optional[datetime] = None
    last_payment_id: Optional[int] = None
    access_state: Optional[str] = None

    model_config = {"from_attributes": True}


class SubscriptionPolicyResponse(BaseModel):
    grace_days: int
    reminder_lead_days: list[int]
    reminders_enabled: bool
    reminder_check_hours: int
    renewal_url: str = RENEWAL_URL
    support_email: str

    model_config = {"from_attributes": True}
