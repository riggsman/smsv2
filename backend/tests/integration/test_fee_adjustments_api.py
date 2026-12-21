"""Fee adjustments: request, approve, reject and revoke, and the invoice recalculation."""

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token

BASE = "/api/v1/fees/adjustments"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _token(user_id, role, school_id):
    return {"Authorization": "Bearer " + create_access_token(
        {"sub": str(user_id), "role": role, "school_id": school_id, "user_type": "TENANT"}
    )}


@pytest.fixture
def env():
    engine = _engine()
    with engine.begin() as conn:
        found = conn.execute(text(
            """
            SELECT i.id AS invoice_id, i.student_id, i.school_id, i.academic_year,
                   coalesce(i.gross_amount, i.total_amount) AS gross, i.paid_amount, i.total_amount, i.status,
                   b.id AS bursar_id, t.id AS teacher_id
            FROM invoices i
            JOIN users b ON b.school_id = i.school_id AND b.role = 'BURSAR' AND b.status = 'ACTIVE'
            JOIN users t ON t.school_id = i.school_id AND t.role = 'TEACHER' AND t.status = 'ACTIVE'
            WHERE i.owner_type <> 'TENANT_SUBSCRIPTION' AND i.student_id IS NOT NULL
              AND coalesce(i.gross_amount, i.total_amount) >= 20000
              AND NOT EXISTS (SELECT 1 FROM fee_adjustments a WHERE a.invoice_id = i.id)
            ORDER BY i.id LIMIT 1
            """
        )).mappings().first()
        if found is None:
            pytest.skip("needs a student invoice of at least 20,000 without adjustments and a bursar")
        found = dict(found)
        audit_start = conn.execute(text("SELECT coalesce(max(id), 0) FROM audit_logs")).scalar_one()
    yield {**found, "engine": engine}
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM fee_adjustments WHERE invoice_id = :i"), {"i": found["invoice_id"]})
        conn.execute(
            text(
                "UPDATE invoices SET adjustment_amount = 0, gross_amount = :g, total_amount = :t, "
                "balance = :t - paid_amount, status = :s WHERE id = :i"
            ),
            {"g": found["gross"], "t": found["total_amount"], "s": found["status"], "i": found["invoice_id"]},
        )
        conn.execute(
            text("DELETE FROM audit_logs WHERE id > :a AND entity = 'fee_adjustment'"), {"a": audit_start}
        )
    engine.dispose()


def _invoice(client, headers, invoice_id):
    return client.get(f"/api/v1/fees/invoices/{invoice_id}", headers=headers).json()


def test_adjustment_lifecycle(client, env):
    bursar = _token(env["bursar_id"], "BURSAR", env["school_id"])
    teacher = _token(env["teacher_id"], "TEACHER", env["school_id"])
    gross, paid = env["gross"], env["paid_amount"]
    body = {"student_id": env["student_id"], "academic_year": env["academic_year"], "kind": "DISCOUNT",
            "mode": "AMOUNT", "value": 10000, "reason": "Acceptance discount"}

    assert client.post(BASE, headers=teacher, json=body).status_code == 403

    pending = client.post(BASE, headers=bursar, json=body)
    assert pending.status_code == 201, pending.text
    assert pending.json()["status"] == "PENDING"
    assert _invoice(client, bursar, env["invoice_id"])["total_amount"] == gross  # pending changes nothing

    approved = client.post(f"{BASE}/{pending.json()['id']}/approve", headers=bursar, json={})
    assert approved.status_code == 200 and approved.json()["status"] == "APPROVED"
    invoice = _invoice(client, bursar, env["invoice_id"])
    assert invoice["gross_amount"] == gross
    assert invoice["adjustment_amount"] == 10000
    assert invoice["total_amount"] == gross - 10000
    assert invoice["balance"] == gross - 10000 - paid
    assert [a["reason"] for a in invoice["adjustments"]] == ["Acceptance discount"]

    too_big = client.post(BASE, headers=bursar, json={**body, "value": gross, "approve": True})
    assert too_big.status_code == 422
    assert client.post(BASE, headers=bursar, json={**body, "mode": "PERCENT", "value": 150}).status_code == 422

    assert client.post(f"{BASE}/{pending.json()['id']}/revoke", headers=bursar, json={}).status_code == 422
    revoked = client.post(f"{BASE}/{pending.json()['id']}/revoke", headers=bursar, json={"note": "Granted in error"})
    assert revoked.status_code == 200 and revoked.json()["status"] == "REVOKED"
    assert _invoice(client, bursar, env["invoice_id"])["total_amount"] == gross
    assert client.post(f"{BASE}/{pending.json()['id']}/approve", headers=bursar, json={}).status_code == 409

    fine = client.post(BASE, headers=bursar, json={**body, "kind": "LIBRARY_FINE", "value": 1500,
                                                   "reason": "Overdue library book", "approve": True})
    assert fine.status_code == 201 and fine.json()["direction"] == "CHARGE"
    assert _invoice(client, bursar, env["invoice_id"])["total_amount"] == gross + 1500
