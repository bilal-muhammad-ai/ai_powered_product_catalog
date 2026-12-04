import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class DeliveryFeeSettingWrite(BaseModel):
    product_id: uuid.UUID
    big_unit_delivery_fee: Decimal = Field(ge=0)
    small_unit_delivery_fee: Decimal | None = Field(default=None, ge=0)


class DeliveryFeeSettingUpdate(BaseModel):
    big_unit_delivery_fee: Decimal = Field(ge=0)
    small_unit_delivery_fee: Decimal | None = Field(default=None, ge=0)


class DeliveryFeeSettingStatusUpdate(BaseModel):
    is_active: bool


class DeliveryFeeSettingOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    big_unit_id: uuid.UUID
    big_unit_name: str
    big_unit_symbol: str
    big_unit_delivery_fee: Decimal
    small_unit_id: uuid.UUID | None
    small_unit_name: str | None
    small_unit_symbol: str | None
    small_unit_delivery_fee: Decimal | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
