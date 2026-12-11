"""Read inventory stock, approved purchases and operational expenditure."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.inventory import InventoryItem, InventoryPurchase, InventorySupplier, OperationalExpense
from app.schemas.inventory import (
    InventoryItemResponse,
    InventoryPurchaseResponse,
    InventorySummaryResponse,
    OperationalExpenseResponse,
)

router = APIRouter()

_READ_ROLES = {
    "SUPER_ADMIN",
    "SCHOOL_ADMIN",
    "PRINCIPAL",
    "VICE_PRINCIPAL",
    "INSTITUTION_ADMIN",
    "BURSAR",
    "PROPRIETOR",
}


@router.get("/summary", response_model=InventorySummaryResponse)
async def inventory_summary(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
):
    """Stock, purchases and operating costs for the signed-in school."""
    if current_user.get("role") not in _READ_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    school_id = tenant["school_id"]
    items = (
        await db.scalars(
            select(InventoryItem)
            .where(InventoryItem.school_id == school_id)
            .order_by(InventoryItem.category, InventoryItem.name)
        )
    ).all()
    purchases = (
        await db.execute(
            select(InventoryPurchase, InventoryItem, InventorySupplier)
            .join(InventoryItem, InventoryItem.id == InventoryPurchase.item_id)
            .join(InventorySupplier, InventorySupplier.id == InventoryPurchase.supplier_id)
            .where(InventoryPurchase.school_id == school_id)
            .order_by(InventoryPurchase.purchased_on, InventoryPurchase.reference)
        )
    ).all()
    expenses = (
        await db.scalars(
            select(OperationalExpense)
            .where(OperationalExpense.school_id == school_id)
            .order_by(OperationalExpense.academic_year, OperationalExpense.category)
        )
    ).all()
    return InventorySummaryResponse(
        items=[InventoryItemResponse.model_validate(item, from_attributes=True) for item in items],
        purchases=[
            InventoryPurchaseResponse(
                id=purchase.id,
                academic_year=purchase.academic_year,
                reference=purchase.reference,
                category=item.category,
                item_name=item.name,
                supplier_name=supplier.name,
                quantity=purchase.quantity,
                unit_cost=purchase.unit_cost,
                total_cost=purchase.total_cost,
                purchased_on=purchase.purchased_on,
                status=purchase.status,
            )
            for purchase, item, supplier in purchases
        ],
        expenses=[OperationalExpenseResponse.model_validate(expense, from_attributes=True) for expense in expenses],
    )
