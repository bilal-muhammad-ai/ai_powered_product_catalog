"""Payable total = product grand total + the billable delivery fee."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.models.customer.ledger import CustomerLedger
from app.models.delivery.order_delivery import OrderDelivery
from app.models.order.order import Order
from app.services.customer.customer_ledger import reconcile_order_amount
from app.services.order.calculation import q_money

_UNSET = object()


def billable_delivery_fee(delivery: OrderDelivery | None) -> Decimal:
    if delivery is None:
        return Decimal("0.00")
    return q_money(delivery.final_delivery_fee)


def _current_delivery(order: Order, delivery: OrderDelivery | None | object) -> OrderDelivery | None:
    if delivery is not _UNSET:
        return delivery
    state = inspect(order)
    if state.transient or (state.detached and "delivery" in state.unloaded):
        return None
    return order.delivery


def refresh_payable_total(db: Session, order: Order, delivery: OrderDelivery | None | object = _UNSET) -> Decimal:
    current = _current_delivery(order, delivery)
    order.payable_total = q_money(order.grand_total + billable_delivery_fee(current))
    if order.id is None:
        return order.payable_total
    on_ledger = db.scalar(select(CustomerLedger.id).where(CustomerLedger.order_id == order.id))
    if on_ledger is not None:
        reconcile_order_amount(db, order.id, order.payable_total)
    return order.payable_total


def sync_payable_for_order_id(db: Session, order_id: uuid.UUID, delivery: OrderDelivery | None) -> None:
    order = db.get(Order, order_id)
    if order is None:
        return
    refresh_payable_total(db, order, delivery)
