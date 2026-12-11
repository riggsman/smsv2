"""Validation tests for the cash payment request schema (no database required)."""

from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.fees.request import CashPaymentCreateRequest


def _body(**overrides):
    values = {
        "invoice_id": 1,
        "amount": 1000,
        "method": "CASH",
        "received_at": "2026-11-15",
    }
    values.update(overrides)
    return values


def test_received_at_is_parsed_as_date():
    request = CashPaymentCreateRequest(**_body())
    assert request.received_at == date(2026, 11, 15)


def test_purpose_defaults_to_tuition():
    assert CashPaymentCreateRequest(**_body()).purpose == "TUITION"


@pytest.mark.parametrize("value", ["15/11/2026", "2026-02-30", "yesterday"])
def test_invalid_received_at_is_rejected(value):
    with pytest.raises(ValidationError):
        CashPaymentCreateRequest(**_body(received_at=value))


def test_notes_are_length_limited():
    with pytest.raises(ValidationError):
        CashPaymentCreateRequest(**_body(notes="x" * 501))
