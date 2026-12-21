"""Inventory and operational expenditure for Test School, 2026-2027.

Stock categories and operating categories match the proprietor inventory page.
Each approved purchase records the item, quantity, supplier, date, unit cost,
total cost and the principal who approved it. The bursar records the purchase.
Receipts and issues are linked to that purchase, and quantity on hand is the
receipts minus the issues. A purchase still waiting for approval does not
change stock and is not counted as expenditure.

Amounts are whole FCFA, the same unit as the fee seed.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.db.models.academic_structure import Class
from app.db.models.identity import School, User
from app.db.models.inventory import (
    InventoryItem,
    InventoryMovement,
    InventoryPurchase,
    InventorySupplier,
    OperationalExpense,
)
from app.db.models.promotion import AuditLog

SCHOOL_ID = 5
YEAR = "2026-2027"
PRINCIPAL_USER_ID = 3490
BURSAR_USER_ID = 3492
FORM_ONE = "Form 1"
UPPER_SIXTH = "Upper Sixth"
PURCHASED_ON = date(2026, 9, 10)
ISSUED_ON = date(2026, 10, 6)
PENDING_ON = date(2026, 11, 2)

# code, name, category, unit, minimum, supplier, buy qty, unit cost, issue qty, issue class
ITEMS = (
    ("TM-CHALK", "White chalk", "Teaching materials", "box", 10, "Librairie Bonaberi", 20, 500, 16, FORM_ONE),
    ("TM-BOOKS", "Exercise books", "Teaching materials", "piece", 20, "Librairie Bonaberi", 100, 200, 20, FORM_ONE),
    ("OS-PAPER", "A4 paper", "Office supplies", "ream", 10, "Librairie Bonaberi", 30, 1500, 5, None),
    ("LAB-HCL", "Dilute hydrochloric acid", "Laboratory", "litre", 2, "LabChem Douala", 8, 2500, 2, UPPER_SIXTH),
    ("ICT-MOUSE", "Computer mouse", "ICT", "piece", 5, "Campus ICT Douala", 10, 2000, 10, None),
    ("SP-BALL", "Football", "Sports", "piece", 4, "Stade Bonaberi", 8, 5000, 0, None),
    ("MN-PAINT", "Emulsion paint", "Maintenance supplies", "tin", 5, "CleanWell Douala", 6, 4000, 4, None),
    ("CL-DET", "Detergent", "Cleaning", "litre", 6, "CleanWell Douala", 15, 1000, 3, None),
)

SUPPLIERS = (
    ("Librairie Bonaberi", "233440011"),
    ("LabChem Douala", "233440022"),
    ("Campus ICT Douala", "233440033"),
    ("Stade Bonaberi", "233440044"),
    ("CleanWell Douala", "233440055"),
)

# category, amount FCFA
EXPENSES = (
    ("Staff salaries", 80000, "Demonstration salary provision for 2026-2027"),
    ("Utilities", 18000, "Electricity and water for 2026-2027"),
    ("Maintenance", 12000, "Building upkeep outside stock purchases"),
    ("Transportation", 8000, "Staff and school-run transport"),
    ("Infrastructure", 15000, "Small works on classrooms"),
    ("Administrative expenses", 6000, "Office administration"),
    ("Other operations", 4000, "Miscellaneous approved operating costs"),
)


def at(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, 9, 0, tzinfo=timezone.utc)


async def main() -> None:
    created: list[str] = []
    async with AsyncSessionLocal() as session:
        school = await session.get(School, SCHOOL_ID)
        if school is None or school.name != "Test School":
            raise SystemExit("Refusing to seed: school 5 is not Test School.")
        bursar = await session.get(User, BURSAR_USER_ID)
        principal = await session.get(User, PRINCIPAL_USER_ID)
        if bursar is None or principal is None or bursar.school_id != SCHOOL_ID or principal.school_id != SCHOOL_ID:
            raise SystemExit("Principal or bursar is not a Test School user.")

        classes: dict[str, Class] = {}
        for name in (FORM_ONE, UPPER_SIXTH):
            row = await session.scalar(
                select(Class).where(Class.school_id == SCHOOL_ID, Class.name == name, Class.level == "SECONDARY", Class.branch_id.is_(None))
            )
            if row is None:
                raise SystemExit(f"{name} is missing. Run the academic-year seed first.")
            classes[name] = row

        suppliers: dict[str, InventorySupplier] = {}
        for name, phone in SUPPLIERS:
            row = await session.scalar(
                select(InventorySupplier).where(
                    InventorySupplier.school_id == SCHOOL_ID, InventorySupplier.name == name
                )
            )
            if row is None:
                row = InventorySupplier(school_id=SCHOOL_ID, name=name, phone=phone)
                session.add(row)
                await session.flush()
                created.append(f"supplier {name}")
            suppliers[name] = row

        items: dict[str, InventoryItem] = {}
        purchases: dict[str, InventoryPurchase] = {}
        for index, spec in enumerate(ITEMS, start=1):
            code, name, category, unit, minimum, supplier_name, buy_qty, unit_cost, issue_qty, issue_class = spec
            item = await session.scalar(
                select(InventoryItem).where(InventoryItem.school_id == SCHOOL_ID, InventoryItem.code == code)
            )
            if item is None:
                item = InventoryItem(
                    school_id=SCHOOL_ID,
                    code=code,
                    name=name,
                    category=category,
                    unit=unit,
                    quantity_on_hand=0,
                    minimum_stock=minimum,
                    unit_cost=unit_cost,
                )
                session.add(item)
                await session.flush()
                created.append(f"item {code} {name}")
            else:
                item.name = name
                item.category = category
                item.unit = unit
                item.minimum_stock = minimum
                item.unit_cost = unit_cost
            items[code] = item

            reference = f"PO-2026-{index:05d}"
            purchase = await session.scalar(
                select(InventoryPurchase).where(
                    InventoryPurchase.school_id == SCHOOL_ID, InventoryPurchase.reference == reference
                )
            )
            total = buy_qty * unit_cost
            if purchase is None:
                purchase = InventoryPurchase(
                    school_id=SCHOOL_ID,
                    academic_year=YEAR,
                    reference=reference,
                    supplier_id=suppliers[supplier_name].id,
                    item_id=item.id,
                    quantity=buy_qty,
                    unit_cost=unit_cost,
                    total_cost=total,
                    purchased_on=PURCHASED_ON,
                    status="APPROVED",
                    recorded_by=bursar.id,
                    approved_by=principal.id,
                    approved_at=at(PURCHASED_ON),
                )
                session.add(purchase)
                await session.flush()
                created.append(f"purchase {reference} {name} {total} FCFA")
            purchases[code] = purchase

            receipt_ref = f"MV-2026-R-{index:05d}"
            receipt = await session.scalar(
                select(InventoryMovement).where(
                    InventoryMovement.school_id == SCHOOL_ID, InventoryMovement.reference == receipt_ref
                )
            )
            if receipt is None:
                session.add(
                    InventoryMovement(
                        school_id=SCHOOL_ID,
                        academic_year=YEAR,
                        reference=receipt_ref,
                        item_id=item.id,
                        purchase_id=purchase.id,
                        movement_type="RECEIPT",
                        quantity=buy_qty,
                        occurred_on=PURCHASED_ON,
                        recorded_by=bursar.id,
                        note=f"Received {reference} from {supplier_name}",
                    )
                )
                created.append(f"receipt {receipt_ref}")

            if issue_qty:
                issue_ref = f"MV-2026-I-{index:05d}"
                issue = await session.scalar(
                    select(InventoryMovement).where(
                        InventoryMovement.school_id == SCHOOL_ID, InventoryMovement.reference == issue_ref
                    )
                )
                if issue is None:
                    class_id = classes[issue_class].id if issue_class else None
                    note = f"Issued to {issue_class}" if issue_class else "Issued for school use"
                    session.add(
                        InventoryMovement(
                            school_id=SCHOOL_ID,
                            academic_year=YEAR,
                            reference=issue_ref,
                            item_id=item.id,
                            purchase_id=purchase.id,
                            class_id=class_id,
                            movement_type="ISSUE",
                            quantity=issue_qty,
                            occurred_on=ISSUED_ON,
                            recorded_by=bursar.id,
                            note=note,
                        )
                    )
                    created.append(f"issue {issue_ref} {issue_qty} {unit}")

        pending_ref = "PO-2026-00009"
        pending = await session.scalar(
            select(InventoryPurchase).where(
                InventoryPurchase.school_id == SCHOOL_ID, InventoryPurchase.reference == pending_ref
            )
        )
        chalk = items["TM-CHALK"]
        if pending is None:
            pending = InventoryPurchase(
                school_id=SCHOOL_ID,
                academic_year=YEAR,
                reference=pending_ref,
                supplier_id=suppliers["Librairie Bonaberi"].id,
                item_id=chalk.id,
                quantity=20,
                unit_cost=500,
                total_cost=10000,
                purchased_on=PENDING_ON,
                status="PENDING",
                recorded_by=bursar.id,
            )
            session.add(pending)
            await session.flush()
            created.append("purchase PO-2026-00009 awaiting approval")

        await session.flush()
        movements = list(
            (
                await session.scalars(
                    select(InventoryMovement).where(
                        InventoryMovement.school_id == SCHOOL_ID,
                        InventoryMovement.item_id.in_([item.id for item in items.values()]),
                    )
                )
            ).all()
        )
        for item in items.values():
            received = sum(row.quantity for row in movements if row.item_id == item.id and row.movement_type == "RECEIPT")
            issued = sum(row.quantity for row in movements if row.item_id == item.id and row.movement_type == "ISSUE")
            item.quantity_on_hand = received - issued

        for category, amount, description in EXPENSES:
            expense = await session.scalar(
                select(OperationalExpense).where(
                    OperationalExpense.school_id == SCHOOL_ID,
                    OperationalExpense.academic_year == YEAR,
                    OperationalExpense.category == category,
                )
            )
            if expense is None:
                session.add(
                    OperationalExpense(
                        school_id=SCHOOL_ID,
                        academic_year=YEAR,
                        category=category,
                        amount=amount,
                        status="APPROVED",
                        description=description,
                        recorded_by=bursar.id,
                        approved_by=principal.id,
                        approved_at=at(PURCHASED_ON),
                    )
                )
                created.append(f"expense {category} {amount} FCFA")

        audits = [
            (
                "CREATE",
                "inventory_purchase",
                purchase.reference,
                principal.id,
                {
                    "status": purchase.status,
                    "total_cost": purchase.total_cost,
                    "item_id": purchase.item_id,
                    "approved_by": principal.id,
                },
            )
            for purchase in purchases.values()
        ]
        audits.append(
            (
                "CREATE",
                "inventory_purchase",
                pending_ref,
                bursar.id,
                {"status": "PENDING", "total_cost": 10000, "item_id": chalk.id},
            )
        )
        audits.extend(
            (
                "CREATE",
                "operational_expense",
                category,
                principal.id,
                {"amount": amount, "status": "APPROVED", "year": YEAR},
            )
            for category, amount, _description in EXPENSES
        )
        for action, entity, entity_id, user_id, new_value in audits:
            exists = await session.scalar(
                select(AuditLog).where(
                    AuditLog.school_id == SCHOOL_ID,
                    AuditLog.action == action,
                    AuditLog.entity == entity,
                    AuditLog.entity_id == entity_id,
                    AuditLog.academic_year == YEAR,
                )
            )
            if exists is None:
                session.add(
                    AuditLog(
                        school_id=SCHOOL_ID,
                        user_id=user_id,
                        action=action,
                        entity=entity,
                        entity_id=entity_id,
                        new_value=new_value,
                        academic_year=YEAR,
                    )
                )

        await session.commit()

        low = [item.code for item in items.values() if 0 < item.quantity_on_hand <= item.minimum_stock]
        empty = [item.code for item in items.values() if item.quantity_on_hand == 0]
        approved_total = sum(purchase.total_cost for purchase in purchases.values() if purchase.status == "APPROVED")
        expense_total = sum(amount for _category, amount, _description in EXPENSES)

    print(f"items: {len(items)}")
    print("low stock: " + ", ".join(low))
    print("out of stock: " + ", ".join(empty))
    print(f"approved purchases: {approved_total} FCFA")
    print("awaiting approval: PO-2026-00009 10000 FCFA")
    print(f"operational expenses: {expense_total} FCFA")
    print("\n".join(created) if created else "already seeded")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
