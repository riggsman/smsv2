"""Inventory and expenditure responses."""

from datetime import date
from typing import Optional

from pydantic import BaseModel


class InventoryItemResponse(BaseModel):
    id: int
    code: str
    name: str
    category: str
    unit: str
    quantity_on_hand: int
    minimum_stock: int
    unit_cost: int


class InventoryPurchaseResponse(BaseModel):
    id: int
    academic_year: str
    reference: str
    category: str
    item_name: str
    supplier_name: str
    quantity: int
    unit_cost: int
    total_cost: int
    purchased_on: date
    status: str


class OperationalExpenseResponse(BaseModel):
    id: int
    academic_year: str
    category: str
    amount: int
    status: str
    description: Optional[str] = None


class InventorySummaryResponse(BaseModel):
    items: list[InventoryItemResponse]
    purchases: list[InventoryPurchaseResponse]
    expenses: list[OperationalExpenseResponse]
