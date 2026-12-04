from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Numeric, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class DeliveryFeeSetting(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "delivery_fee_settings"
    __table_args__ = (
        CheckConstraint("big_unit_delivery_fee >= 0", name="ck_delivery_fee_big_nonnegative"),
        CheckConstraint(
            "small_unit_delivery_fee IS NULL OR small_unit_delivery_fee >= 0",
            name="ck_delivery_fee_small_nonnegative",
        ),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    big_unit_delivery_fee: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    small_unit_delivery_fee: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    product: Mapped["Product"] = relationship()
