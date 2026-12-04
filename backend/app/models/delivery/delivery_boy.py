from __future__ import annotations

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class DeliveryBoy(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "delivery_boys"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    deliveries: Mapped[list["OrderDelivery"]] = relationship(back_populates="delivery_boy")
