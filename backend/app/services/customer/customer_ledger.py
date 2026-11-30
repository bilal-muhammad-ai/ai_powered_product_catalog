"""Customer ledger balances. This module is the only writer of customer money."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import CatalogueError
from app.models.customer.customer import Customer
from app.models.customer.enums import LedgerStatus
from app.models.customer.ledger import CustomerLedger
from app.models.order.enums import OrderStatus
from app.models.order.order import Order
from app.schemas.customer.ledger import AvailableOrderOut, CustomerLedgerList, CustomerLedgerOut
from app.services.order.calculation import q_money

ELIGIBLE_STATUSES = (OrderStatus.confirmed, OrderStatus.completed)


def ledger_status(amount_paid: Decimal, remaining: Decimal) -> LedgerStatus:
    if remaining == 0:
        return LedgerStatus.paid
    if amount_paid == 0:
        return LedgerStatus.unpaid
    return LedgerStatus.partially_paid


def _lock_customer(db: Session, customer_id: uuid.UUID) -> Customer:
    customer = db.scalar(select(Customer).where(Customer.id == customer_id).with_for_update())
    if customer is None:
        raise CatalogueError("Customer not found", 404)
    return customer


def _lock_order(db: Session, order_id: uuid.UUID) -> Order:
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise CatalogueError("Order not found", 404)
    return order


def _refresh_outstanding(db: Session, customer: Customer) -> None:
    total = db.scalar(
        select(func.coalesce(func.sum(CustomerLedger.remaining_balance), 0)).where(CustomerLedger.customer_id == customer.id)
    )
    customer.outstanding_balance = q_money(Decimal(total or 0))
    db.flush()


def _to_out(ledger: CustomerLedger, order: Order) -> CustomerLedgerOut:
    return CustomerLedgerOut(
        id=ledger.id,
        customer_id=ledger.customer_id,
        order_id=ledger.order_id,
        order_number=order.order_number,
        order_date=order.order_date,
        order_amount=ledger.order_amount,
        amount_paid=ledger.amount_paid,
        remaining_balance=ledger.remaining_balance,
        status=ledger.status,
        created_at=ledger.created_at,
        updated_at=ledger.updated_at,
    )


def _apply_payment(ledger: CustomerLedger, amount: Decimal) -> None:
    payment = q_money(amount)
    if payment <= 0:
        raise CatalogueError("Payment amount must be greater than zero", 422)
    if ledger.remaining_balance == 0 or ledger.status == LedgerStatus.paid:
        raise CatalogueError("This order is already paid", 409)
    if payment > ledger.remaining_balance:
        raise CatalogueError("Payment exceeds the remaining balance", 422)
    ledger.amount_paid = q_money(ledger.amount_paid + payment)
    ledger.remaining_balance = q_money(ledger.order_amount - ledger.amount_paid)
    ledger.status = ledger_status(ledger.amount_paid, ledger.remaining_balance)


def list_ledger(db: Session, customer_id: uuid.UUID) -> CustomerLedgerList:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise CatalogueError("Customer not found", 404)
    rows = db.execute(
        select(CustomerLedger, Order)
        .join(Order, CustomerLedger.order_id == Order.id)
        .where(CustomerLedger.customer_id == customer.id)
        .order_by(Order.order_date.asc(), CustomerLedger.id.asc())
    ).all()
    items = [_to_out(ledger, order) for ledger, order in rows]
    return CustomerLedgerList(
        items=items,
        outstanding_balance=customer.outstanding_balance,
        unpaid_count=sum(1 for item in items if item.status == LedgerStatus.unpaid),
        partially_paid_count=sum(1 for item in items if item.status == LedgerStatus.partially_paid),
        paid_count=sum(1 for item in items if item.status == LedgerStatus.paid),
    )


def list_available_orders(db: Session, customer_id: uuid.UUID) -> list[AvailableOrderOut]:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise CatalogueError("Customer not found", 404)
    on_ledger = select(CustomerLedger.order_id)
    rows = db.scalars(
        select(Order)
        .where(
            Order.customer_id == customer.id,
            Order.status.in_(ELIGIBLE_STATUSES),
            Order.id.not_in(on_ledger),
        )
        .order_by(Order.order_date.asc(), Order.order_number.asc())
    )
    return [
        AvailableOrderOut(
            id=order.id,
            order_number=order.order_number,
            order_date=order.order_date,
            grand_total=order.grand_total,
            status=order.status,
        )
        for order in rows
    ]


def add_order_to_ledger(
    db: Session,
    customer_id: uuid.UUID,
    order_id: uuid.UUID,
    amount_paid: Decimal = Decimal("0"),
) -> CustomerLedgerOut:
    order = _lock_order(db, order_id)
    customer = _lock_customer(db, customer_id)
    if not customer.is_active:
        raise CatalogueError("This customer is archived", 422)
    if order.status not in ELIGIBLE_STATUSES:
        raise CatalogueError("Only a confirmed order can be added to a ledger", 409)
    if order.customer_id != customer.id:
        raise CatalogueError("This order is not assigned to that customer", 409)
    existing = db.scalar(select(CustomerLedger.id).where(CustomerLedger.order_id == order.id))
    if existing is not None:
        raise CatalogueError("This order is already on a ledger", 409)
    amount = q_money(order.grand_total)
    paid = q_money(amount_paid)
    if paid < 0:
        raise CatalogueError("Amount paid cannot be negative", 422)
    if paid > amount:
        raise CatalogueError("Amount paid cannot exceed the order amount", 422)
    remaining = q_money(amount - paid)
    ledger = CustomerLedger(
        customer_id=customer.id,
        order_id=order.id,
        order_amount=amount,
        amount_paid=paid,
        remaining_balance=remaining,
        status=ledger_status(paid, remaining),
    )
    db.add(ledger)
    db.flush()
    _refresh_outstanding(db, customer)
    return _to_out(ledger, order)


def receive_ledger_payment(db: Session, customer_id: uuid.UUID, ledger_id: uuid.UUID, amount: Decimal) -> CustomerLedgerOut:
    customer = _lock_customer(db, customer_id)
    ledger = db.scalar(
        select(CustomerLedger)
        .where(CustomerLedger.id == ledger_id, CustomerLedger.customer_id == customer.id)
        .with_for_update()
    )
    if ledger is None:
        raise CatalogueError("Ledger record not found", 404)
    order = db.get(Order, ledger.order_id)
    if order is None:
        raise CatalogueError("Order not found", 404)
    _apply_payment(ledger, amount)
    db.flush()
    _refresh_outstanding(db, customer)
    return _to_out(ledger, order)


def receive_account_payment(db: Session, customer_id: uuid.UUID, amount: Decimal) -> Customer:
    customer = _lock_customer(db, customer_id)
    payment = q_money(amount)
    if payment <= 0:
        raise CatalogueError("Payment amount must be greater than zero", 422)
    if customer.outstanding_balance == 0:
        raise CatalogueError("This customer has no outstanding balance", 409)
    if payment > customer.outstanding_balance:
        raise CatalogueError("Payment exceeds the outstanding balance", 422)
    rows = list(
        db.scalars(
            select(CustomerLedger)
            .join(Order, CustomerLedger.order_id == Order.id)
            .where(CustomerLedger.customer_id == customer.id, CustomerLedger.remaining_balance > 0)
            .order_by(Order.order_date.asc(), CustomerLedger.id.asc())
            .with_for_update(of=CustomerLedger)
        )
    )
    left = payment
    for ledger in rows:
        if left <= 0:
            break
        share = ledger.remaining_balance if left >= ledger.remaining_balance else left
        _apply_payment(ledger, share)
        left = q_money(left - share)
    if left != 0:
        raise CatalogueError("Payment could not be allocated", 409)
    db.flush()
    _refresh_outstanding(db, customer)
    return customer


def get_order_ledger(db: Session, order_id: uuid.UUID) -> CustomerLedgerOut | None:
    order = db.get(Order, order_id)
    if order is None:
        raise CatalogueError("Order not found", 404)
    ledger = db.scalar(select(CustomerLedger).where(CustomerLedger.order_id == order.id))
    if ledger is None:
        return None
    return _to_out(ledger, order)


def assign_order_customer(db: Session, order_id: uuid.UUID, customer_id: uuid.UUID) -> Order:
    order = _lock_order(db, order_id)
    if order.status == OrderStatus.cancelled:
        raise CatalogueError("A cancelled order cannot be assigned to a customer", 409)
    customer = _lock_customer(db, customer_id)
    if not customer.is_active:
        raise CatalogueError("This customer is archived", 422)
    ledger = db.scalar(select(CustomerLedger).where(CustomerLedger.order_id == order.id))
    if ledger is not None and ledger.customer_id != customer.id:
        raise CatalogueError("This order is on a ledger and cannot be reassigned", 409)
    order.customer_id = customer.id
    db.flush()
    return order


def reconcile_order_amount(db: Session, order_id: uuid.UUID, new_total: Decimal) -> CustomerLedgerOut:
    found = db.scalar(select(CustomerLedger).where(CustomerLedger.order_id == order_id))
    if found is None:
        raise CatalogueError("This order is not on a ledger", 404)
    customer = _lock_customer(db, found.customer_id)
    ledger = db.scalar(select(CustomerLedger).where(CustomerLedger.id == found.id).with_for_update())
    if ledger is None:
        raise CatalogueError("This order is not on a ledger", 404)
    order = db.get(Order, ledger.order_id)
    if order is None:
        raise CatalogueError("Order not found", 404)
    amount = q_money(new_total)
    if amount < 0:
        raise CatalogueError("Order amount cannot be negative", 422)
    if amount < ledger.amount_paid:
        raise CatalogueError("Order amount cannot be less than the amount already paid", 409)
    ledger.order_amount = amount
    ledger.remaining_balance = q_money(amount - ledger.amount_paid)
    ledger.status = ledger_status(ledger.amount_paid, ledger.remaining_balance)
    db.flush()
    _refresh_outstanding(db, customer)
    return _to_out(ledger, order)


def settle_ledger_on_cancel(db: Session, order: Order) -> None:
    customer_id = db.scalar(select(CustomerLedger.customer_id).where(CustomerLedger.order_id == order.id))
    if customer_id is None:
        return
    customer = _lock_customer(db, customer_id)
    ledger = db.scalar(select(CustomerLedger).where(CustomerLedger.order_id == order.id).with_for_update())
    if ledger is None or ledger.remaining_balance == 0:
        return
    ledger.order_amount = q_money(ledger.amount_paid)
    ledger.remaining_balance = Decimal("0.00")
    ledger.status = LedgerStatus.paid
    db.flush()
    _refresh_outstanding(db, customer)
