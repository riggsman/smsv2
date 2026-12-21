"""Library: lending rules, late returns charged to the invoice, reservations and labels."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token

BASE = "/api/v1/library"
TITLE = "Acceptance Library Title"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _h(user_id, role, school_id):
    return {"Authorization": "Bearer " + create_access_token(
        {"sub": str(user_id), "role": role, "school_id": school_id, "user_type": "TENANT"})}


@pytest.fixture
def env():
    engine = _engine()
    with engine.begin() as conn:
        found = conn.execute(text(
            """
            SELECT i.school_id, i.id AS invoice_id, i.student_id, s.user_id AS student_user, a.id AS admin_id,
                   i.total_amount, coalesce(i.gross_amount, i.total_amount) AS gross, i.adjustment_amount, i.status
            FROM invoices i
            JOIN students s ON s.id = i.student_id AND s.user_id IS NOT NULL
            JOIN users su ON su.id = s.user_id AND su.status = 'ACTIVE' AND su.role = 'STUDENT'
            JOIN users a ON a.school_id = i.school_id AND a.role IN ('SCHOOL_ADMIN', 'PRINCIPAL') AND a.status = 'ACTIVE'
            WHERE i.owner_type <> 'TENANT_SUBSCRIPTION'
              AND NOT EXISTS (SELECT 1 FROM library_loans l WHERE l.student_id = i.student_id AND l.status = 'ON_LOAN'
                              AND l.due_at < now())
            ORDER BY i.id DESC LIMIT 1
            """
        )).mappings().first()
        if found is None:
            pytest.skip("needs a student with an invoice and no overdue library loan, and an admin")
        found = dict(found)
        settings_row = conn.execute(text(
            "SELECT value FROM institution_settings WHERE school_id = :s AND key = 'library_settings'"), {"s": found["school_id"]}).scalar()
    yield {**found, "engine": engine}
    with engine.begin() as conn:
        loans = "SELECT l.id FROM library_loans l JOIN library_copies c ON c.id = l.copy_id JOIN library_titles t ON t.id = c.title_id WHERE t.title = :t"
        conn.execute(text(f"DELETE FROM fee_adjustments WHERE reference IN (SELECT 'LOAN-' || id FROM ({loans}) x)"), {"t": TITLE})
        conn.execute(text(f"DELETE FROM library_loans WHERE id IN ({loans})"), {"t": TITLE})
        conn.execute(text("DELETE FROM library_reservations WHERE title_id IN (SELECT id FROM library_titles WHERE title = :t)"), {"t": TITLE})
        conn.execute(text("DELETE FROM library_copies WHERE title_id IN (SELECT id FROM library_titles WHERE title = :t)"), {"t": TITLE})
        conn.execute(text("DELETE FROM library_titles WHERE title = :t"), {"t": TITLE})
        conn.execute(text("UPDATE invoices SET total_amount = :t, adjustment_amount = :a, balance = :t - paid_amount, status = :st WHERE id = :i"),
                     {"t": found["total_amount"], "a": found["adjustment_amount"], "st": found["status"], "i": found["invoice_id"]})
        conn.execute(text("DELETE FROM institution_settings WHERE school_id = :s AND key = 'library_settings'"), {"s": found["school_id"]})
        if settings_row:
            conn.execute(text("INSERT INTO institution_settings (school_id, key, value) VALUES (:s, 'library_settings', :v)"),
                         {"s": found["school_id"], "v": settings_row})
    engine.dispose()


def test_library_circulation(client, env):
    school, student_id = env["school_id"], env["student_id"]
    admin = _h(env["admin_id"], "SCHOOL_ADMIN", school)
    student = _h(env["student_user"], "STUDENT", school)

    assert client.post(f"{BASE}/titles", headers=student, json={"title": TITLE}).status_code == 403
    client.put(f"{BASE}/settings", headers=admin, json={"loan_days_student": 14, "loan_days_staff": 30, "max_loans_student": 5,
                                                         "max_loans_staff": 5, "max_renewals": 1, "fine_per_day": 100,
                                                         "reservation_hold_days": 3})
    title = client.post(f"{BASE}/titles", headers=admin, json={"title": TITLE, "authors": "Test"}).json()
    barcodes = client.post(f"{BASE}/titles/{title['id']}/copies", headers=admin, json={"count": 2, "shelf": "T-1"}).json()["barcodes"]
    assert len(barcodes) == 2 and barcodes[0] != barcodes[1]

    loan = client.post(f"{BASE}/loans", headers=admin, json={"barcode": barcodes[0], "student_id": student_id})
    assert loan.status_code == 201, loan.text
    assert client.post(f"{BASE}/loans", headers=admin, json={"barcode": barcodes[0], "student_id": student_id}).status_code == 409

    # Make the first loan 5 days overdue; a new loan is then refused.
    with env["engine"].begin() as conn:
        conn.execute(text("UPDATE library_loans SET due_at = :d WHERE id = :i"),
                     {"d": datetime.now(timezone.utc) - timedelta(days=5), "i": loan.json()["id"]})
    assert client.post(f"{BASE}/loans", headers=admin, json={"barcode": barcodes[1], "student_id": student_id}).status_code == 409
    assert client.post(f"{BASE}/loans/{loan.json()['id']}/renew", headers=admin).status_code == 409

    # A staff member borrows the other copy; the student then reserves the title.
    other = client.post(f"{BASE}/loans", headers=admin, json={"barcode": barcodes[1], "staff_user_id": env["admin_id"]})
    assert other.status_code == 201, other.text
    reserved = client.post(f"{BASE}/reservations", headers=student, json={"title_id": title["id"]})
    assert reserved.status_code == 201 and reserved.json()["position"] == 1

    returned = client.post(f"{BASE}/loans/return", headers=admin, json={"barcode": barcodes[0]})
    assert returned.status_code == 200, returned.text
    body = returned.json()
    assert body["fine_amount"] == 500 and body["fine_on_invoice"] is True
    assert body["held_for_reservation"] == reserved.json()["id"]

    invoice = client.get(f"/api/v1/fees/invoices/{env['invoice_id']}", headers=admin).json()
    assert invoice["total_amount"] == env["total_amount"] + 500
    assert any(a["kind"] == "LIBRARY_FINE" and a["amount"] == 500 for a in invoice["adjustments"])

    mine = client.get(f"{BASE}/me", headers=student).json()
    assert any(r["status"] == "READY" for r in mine["reservations"])
    assert any(l["fine_amount"] == 500 for l in mine["loans"])

    # The held copy goes only to the reader who reserved it.
    assert client.post(f"{BASE}/loans", headers=admin, json={"barcode": barcodes[0], "staff_user_id": env["admin_id"]}).status_code == 409
    assert client.post(f"{BASE}/loans", headers=admin, json={"barcode": barcodes[0], "student_id": student_id}).status_code == 201

    labels = client.get(f"{BASE}/labels.pdf", headers=admin, params={"title_id": title["id"]})
    assert labels.status_code == 200 and labels.content.startswith(b"%PDF")
