import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.models.customer.enums import LedgerStatus
from app.models.order.enums import OrderStatus

LedgerView = Literal["credit", "payments", "outstanding"]


class ProfitabilitySummary(BaseModel):
    gross_sales: Decimal
    item_discounts: Decimal
    order_discounts: Decimal
    net_sales: Decimal
    cogs: Decimal
    gross_profit: Decimal
    gross_profit_margin: Decimal


class LedgerSummary(BaseModel):
    total_credit_sales: Decimal
    ledger_payments_received: Decimal
    outstanding_ledger: Decimal


class GrossProfitSummary(BaseModel):
    date_from: date
    date_to: date
    profitability: ProfitabilitySummary
    ledger: LedgerSummary


class GrossProfitOrderOut(BaseModel):
    id: uuid.UUID
    order_number: str
    order_date: date
    gross_sales: Decimal
    item_discounts: Decimal
    order_discounts: Decimal
    net_sales: Decimal
    cogs: Decimal
    gross_profit: Decimal


class GrossProfitOrderPage(BaseModel):
    items: list[GrossProfitOrderOut]
    total: int
    page: int
    page_size: int


class GrossProfitLineOut(BaseModel):
    id: uuid.UUID
    product_name: str
    sku: str
    unit_name: str
    quantity: Decimal
    unit_price: Decimal
    discount_amount: Decimal
    subtotal: Decimal
    total: Decimal


class GrossProfitCostLineOut(BaseModel):
    id: uuid.UUID
    product_name: str
    sku: str | None
    quantity: Decimal
    unit_cost: Decimal
    total_cost: Decimal


class GrossProfitLedgerOut(BaseModel):
    order_amount: Decimal
    amount_paid: Decimal
    outstanding_amount: Decimal
    status: LedgerStatus


class GrossProfitOrderDetail(GrossProfitOrderOut):
    status: OrderStatus
    customer_id: uuid.UUID | None
    customer_name: str | None
    gross_profit_margin: Decimal
    lines: list[GrossProfitLineOut]
    cost_lines: list[GrossProfitCostLineOut]
    ledger: GrossProfitLedgerOut | None


class LedgerDetailOut(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    order_id: uuid.UUID
    order_number: str
    order_date: date
    order_amount: Decimal
    amount_paid: Decimal
    outstanding_amount: Decimal


class LedgerDetailPage(BaseModel):
    items: list[LedgerDetailOut]
    total: int
    page: int
    page_size: int
    view: LedgerView
    amount_total: Decimal
