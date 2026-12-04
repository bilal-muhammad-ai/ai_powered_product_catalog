from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Enum, ForeignKey, Index, Numeric, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.delivery.enums import DeliveryPaymentStatus


class OrderDelivery(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "order_deliveries"
    __table_args__ = (
        Index("ix_order_deliveries_boy", "delivery_boy_id"),
        Index("ix_order_deliveries_payment_status", "payment_status"),
        CheckConstraint("calculated_delivery_fee >= 0", name="ck_order_delivery_calculated_nonnegative"),
        CheckConstraint("final_delivery_fee >= 0", name="ck_order_delivery_final_nonnegative"),
        CheckConstraint("amount_paid >= 0", name="ck_order_delivery_paid_nonnegative"),
        CheckConstraint("amount_paid <= final_delivery_fee", name="ck_order_delivery_paid_within_fee"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    delivery_boy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("delivery_boys.id", ondelete="RESTRICT"),
        nullable=False,
    )
    calculated_delivery_fee: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default="0",
    )
    final_delivery_fee: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default="0",
    )
    is_fee_overridden: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default="0")
    payment_status: Mapped[DeliveryPaymentStatus] = mapped_column(
        Enum(DeliveryPaymentStatus, name="delivery_payment_status", native_enum=False, length=20),
        nullable=False,
        default=DeliveryPaymentStatus.unpaid,
    )
    calculation_breakdown: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    order: Mapped["Order"] = relationship(back_populates="delivery")
    delivery_boy: Mapped["DeliveryBoy"] = relationship(back_populates="deliveries")
