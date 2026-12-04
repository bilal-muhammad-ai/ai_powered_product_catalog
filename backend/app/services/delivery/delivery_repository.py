from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import CatalogueError
from app.models.delivery.delivery_boy import DeliveryBoy
from app.models.delivery.delivery_fee_setting import DeliveryFeeSetting
from app.models.delivery.order_delivery import OrderDelivery
from app.models.order.item import OrderItem
from app.models.order.order import Order
from app.models.product import Product


def get_boy(db: Session, boy_id: uuid.UUID) -> DeliveryBoy:
    boy = db.get(DeliveryBoy, boy_id)
    if boy is None:
        raise CatalogueError("Delivery boy not found", 404)
    return boy


def get_setting(db: Session, setting_id: uuid.UUID) -> DeliveryFeeSetting:
    setting = db.get(DeliveryFeeSetting, setting_id)
    if setting is None:
        raise CatalogueError("Delivery fee configuration not found", 404)
    return setting


def get_delivery_for_order(db: Session, order_id: uuid.UUID) -> OrderDelivery | None:
    return db.scalar(select(OrderDelivery).where(OrderDelivery.order_id == order_id))


def lock_order(db: Session, order_id: uuid.UUID) -> Order:
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .options(
            selectinload(Order.items).selectinload(OrderItem.product).selectinload(Product.selling_unit),
            selectinload(Order.items).selectinload(OrderItem.product).selectinload(Product.net_quantity_unit),
            selectinload(Order.customer),
            selectinload(Order.delivery).selectinload(OrderDelivery.delivery_boy),
        )
        .with_for_update(of=Order)
    )
    if order is None:
        raise CatalogueError("Order not found", 404)
    return order


def lock_deliveries(db: Session, order_ids: list[uuid.UUID]) -> list[tuple[OrderDelivery, Order]]:
    unique_ids = list(dict.fromkeys(order_ids))
    rows = db.execute(
        select(OrderDelivery, Order)
        .join(Order, OrderDelivery.order_id == Order.id)
        .where(OrderDelivery.order_id.in_(unique_ids))
        .order_by(OrderDelivery.id)
        .options(selectinload(OrderDelivery.delivery_boy), selectinload(Order.customer))
        .with_for_update(of=OrderDelivery)
    ).all()
    if len(rows) != len(unique_ids):
        raise CatalogueError("One or more delivery orders were not found", 404)
    return [(delivery, order) for delivery, order in rows]
