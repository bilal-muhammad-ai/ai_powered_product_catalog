import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.delivery.enums import DeliveryPaymentStatus


class DeliveryCalcItemIn(BaseModel):
    product_id: uuid.UUID
    quantity: Decimal
    unit_id: uuid.UUID


class DeliveryCalcIn(BaseModel):
    order_items: list[DeliveryCalcItemIn] = Field(min_length=1)


class DeliveryCalcItemOut(BaseModel):
    product_id: uuid.UUID
    product_name: str | None = None
    quantity: Decimal
    unit_id: uuid.UUID
    unit_symbol: str | None = None
    delivery_fee_per_unit: Decimal | None = None
    total_delivery_fee: Decimal
    included: bool
    reason: str | None = None


class DeliveryCalcOut(BaseModel):
    items: list[DeliveryCalcItemOut]
    total_delivery_fee: Decimal
    excluded_items: list[DeliveryCalcItemOut]
    currency: str = "PKR"


class OrderDeliveryWrite(BaseModel):
    delivery_boy_id: uuid.UUID
    final_delivery_fee: Decimal | None = Field(default=None, ge=0)
    override_reason: str | None = None
    apply_override: bool = False

    def cleaned_reason(self) -> str | None:
        if self.override_reason is None:
            return None
        stripped = self.override_reason.strip()
        return stripped or None


class BulkOrderIds(BaseModel):
    order_ids: list[uuid.UUID] = Field(min_length=1)


class RecordPaymentIn(BaseModel):
    order_ids: list[uuid.UUID] = Field(min_length=1)
    amount: Decimal = Field(gt=0)


class OrderDeliveryOut(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    order_number: str
    order_date: date
    customer_name: str | None
    delivery_boy_id: uuid.UUID
    delivery_boy_name: str
    calculated_delivery_fee: Decimal
    final_delivery_fee: Decimal
    is_fee_overridden: bool
    override_reason: str | None
    amount_paid: Decimal
    outstanding_amount: Decimal
    payment_status: DeliveryPaymentStatus
    calculation_breakdown: DeliveryCalcOut | None
    created_at: datetime
    updated_at: datetime


class PaymentAllocationOut(BaseModel):
    order_id: uuid.UUID
    order_number: str
    applied: Decimal
    amount_paid: Decimal
    outstanding_amount: Decimal
    payment_status: DeliveryPaymentStatus


class RecordPaymentOut(BaseModel):
    amount: Decimal
    allocations: list[PaymentAllocationOut]
