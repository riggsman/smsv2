"""Fee adjustments for Test School, 2026-2027.

Student 626 (Form 1) holds an approved 20 % academic merit scholarship on tuition
(50,000 → 10,000 off), so the invoice is 73,000 gross, 63,000 due, 30,000 paid and
33,000 outstanding. A 5,000 sibling discount for the same student waits for approval
and changes nothing until approved. Student 1016 has no adjustment (fully paid).

Idempotent. Run inside the api container from /app:

    python -m scripts.seed_fee_adjustments

or as part of `python seeder.py demo`.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.db.models.fees import FeeAdjustment, Invoice
from app.db.models.identity import School
from app.modules.fees.adjustments import adjustment_base, amount_for, decide, recalculate_invoice

SCHOOL_ID = 5
YEAR = "2026-2027"
BURSAR_USER_ID = 3492
PRINCIPAL_USER_ID = 3490

ADJUSTMENTS = (
    # student, kind, fee type, mode, value, reason, reference, status
    (626, "SCHOLARSHIP", "TUITION", "PERCENT", Decimal("20"), "Academic merit scholarship", "SCH-2026-001", "APPROVED"),
    (626, "DISCOUNT", None, "AMOUNT", Decimal("5000"), "Sibling discount", None, "PENDING"),
)


async def main() -> None:
    notes: list[str] = []
    async with AsyncSessionLocal() as session:
        school = await session.get(School, SCHOOL_ID)
        if school is None or school.name != "Test School":
            raise SystemExit("Refusing to seed: school 5 is not Test School.")
        for student_id, kind, fee_type, mode, value, reason, reference, status in ADJUSTMENTS:
            invoice = await session.scalar(
                select(Invoice).where(
                    Invoice.school_id == SCHOOL_ID, Invoice.student_id == student_id, Invoice.academic_year == YEAR
                )
            )
            if invoice is None:
                raise SystemExit(f"Student {student_id} has no {YEAR} invoice; run seed_academic_year first.")
            existing = await session.scalar(
                select(FeeAdjustment).where(
                    FeeAdjustment.invoice_id == invoice.id, FeeAdjustment.kind == kind, FeeAdjustment.reason == reason
                )
            )
            if existing is None:
                base = await adjustment_base(session, invoice, fee_type)
                existing = FeeAdjustment(
                    school_id=SCHOOL_ID,
                    student_id=student_id,
                    invoice_id=invoice.id,
                    academic_year=YEAR,
                    kind=kind,
                    fee_type=fee_type,
                    mode=mode,
                    value=value,
                    amount=amount_for(mode, value, base),
                    reason=reason,
                    reference=reference,
                    status="PENDING",
                    requested_by=BURSAR_USER_ID,
                )
                session.add(existing)
                await session.flush()
                notes.append(f"{kind.lower()} for student {student_id}")
            if status == "APPROVED" and existing.status == "PENDING":
                decide(existing, "APPROVED", PRINCIPAL_USER_ID, "Approved for the demonstration")
                await session.flush()
            await recalculate_invoice(session, invoice)
        await session.commit()
    print("Test School fee adjustments:", ", ".join(notes) if notes else "already up to date")


async def _run() -> None:
    try:
        await main()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
