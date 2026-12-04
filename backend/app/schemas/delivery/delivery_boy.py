import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


def _required_text(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("This field is required")
    return stripped


class DeliveryBoyWrite(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=1, max_length=40)

    @field_validator("name", "phone")
    @classmethod
    def strip_required(cls, value: str) -> str:
        return _required_text(value)


class DeliveryBoyUpdate(DeliveryBoyWrite):
    pass


class DeliveryBoyStatusUpdate(BaseModel):
    is_active: bool


class DeliveryBoyOut(BaseModel):
    id: uuid.UUID
    name: str
    phone: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DeliveryBoyListItem(DeliveryBoyOut):
    unpaid_orders: int
    remaining_total: Decimal


class DeliveryBoySummary(BaseModel):
    unpaid_orders: int
    remaining_total: Decimal
