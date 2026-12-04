import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.customer.enums import LedgerStatus
from app.models.order.enums import OrderStatus


class LedgerOrderIn(BaseModel):
    order_id: uuid.UUID
    amount_paid: Decimal = Decimal("0")


class PaymentIn(BaseModel):
    amount: Decimal = Field(gt=0)


class CustomerLedgerOut(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    order_id: uuid.UUID
    order_number: str
    order_date: date
    order_amount: Decimal
    amount_paid: Decimal
    remaining_balance: Decimal
    status: LedgerStatus
    created_at: datetime
    updated_at: datetime


class PendingLedgerOut(CustomerLedgerOut):
    customer_name: str
    customer_phone: str | None


class PendingLedgerPage(BaseModel):
    items: list[PendingLedgerOut]
    total: int
    page: int
    page_size: int
    order_amount_total: Decimal
    amount_paid_total: Decimal
    remaining_total: Decimal


class CustomerLedgerList(BaseModel):
    items: list[CustomerLedgerOut]
    outstanding_balance: Decimal
    unpaid_count: int
    partially_paid_count: int
    paid_count: int


class AvailableOrderOut(BaseModel):
    id: uuid.UUID
    order_number: str
    order_date: date
    grand_total: Decimal
    payable_total: Decimal
    status: OrderStatus
