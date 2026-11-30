from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Index, Numeric, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.customer.enums import LedgerStatus


class CustomerLedger(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "customer_ledgers"
    __table_args__ = (
        Index("ix_customer_ledgers_customer_id", "customer_id"),
        CheckConstraint("order_amount >= 0", name="ck_ledger_order_amount_nonnegative"),
        CheckConstraint("amount_paid >= 0", name="ck_ledger_amount_paid_nonnegative"),
        CheckConstraint("remaining_balance >= 0", name="ck_ledger_remaining_nonnegative"),
        CheckConstraint("amount_paid <= order_amount", name="ck_ledger_paid_within_order"),
        CheckConstraint("remaining_balance = order_amount - amount_paid", name="ck_ledger_remaining_identity"),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False)
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), unique=True, nullable=False)
    order_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"), server_default="0")
    remaining_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[LedgerStatus] = mapped_column(
        Enum(LedgerStatus, name="ledger_status", native_enum=False, length=20),
        nullable=False,
    )

    customer: Mapped["Customer"] = relationship(back_populates="ledgers")
    order: Mapped["Order"] = relationship(back_populates="ledger")
