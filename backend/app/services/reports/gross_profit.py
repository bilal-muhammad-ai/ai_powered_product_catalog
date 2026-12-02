"""Gross profit and customer ledger figures for a reporting range.

Profit uses confirmed and completed orders dated in the range, and the stock-issue
cost frozen at confirmation. Ledger cards read the current ledger row for each
order. They are not inputs to profit, and this module does not write payments.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.exceptions import CatalogueError
from app.models.customer.customer import Customer
from app.models.customer.ledger import CustomerLedger
from app.models.enums import InventoryTransactionStatus, InventoryTransactionType
from app.models.inventory import InventoryTransaction, InventoryTransactionItem
from app.models.order.enums import OrderStatus
from app.models.order.order import Order
from app.schemas.reports.gross_profit import (
    GrossProfitCostLineOut,
    GrossProfitLedgerOut,
    GrossProfitLineOut,
    GrossProfitOrderDetail,
    GrossProfitOrderOut,
    GrossProfitOrderPage,
    GrossProfitSummary,
    LedgerDetailOut,
    LedgerDetailPage,
    LedgerSummary,
    LedgerView,
    ProfitabilitySummary,
)
from app.services.order.calculation import q_money

PROFIT_STATUSES = (OrderStatus.confirmed, OrderStatus.completed)

ORDER_SORTS = {
    "order_date": Order.order_date,
    "order_number": Order.order_number,
    "gross_sales": Order.subtotal,
    "item_discounts": Order.item_discount_total,
    "order_discounts": Order.order_discount_amount,
    "net_sales": Order.grand_total,
}

LEDGER_SORTS = {
    "customer": Customer.name,
    "order_number": Order.order_number,
    "order_date": Order.order_date,
    "order_amount": CustomerLedger.order_amount,
    "amount_paid": CustomerLedger.amount_paid,
    "outstanding": CustomerLedger.remaining_balance,
}


def _money(value: object) -> Decimal:
    return q_money(Decimal(value or 0))


def _margin(profit: Decimal, net: Decimal) -> Decimal:
    if net == 0:
        return Decimal("0.00")
    return q_money(profit * Decimal(100) / net)


def _require_range(date_from: date, date_to: date) -> None:
    if date_from > date_to:
        raise CatalogueError("The start date must be on or before the end date", 422)


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _profit_filters(date_from: date, date_to: date) -> list:
    return [
        Order.status.in_(PROFIT_STATUSES),
        Order.order_date >= date_from,
        Order.order_date <= date_to,
    ]


def _order_search(q: str | None):
    if not q or not q.strip():
        return None
    return Order.order_number.ilike(_like(q.strip()), escape="\\")


def _cogs_by_transaction():
    return (
        select(
            InventoryTransaction.id.label("transaction_id"),
            func.coalesce(func.sum(InventoryTransactionItem.total_cost), 0).label("cogs"),
        )
        .join(InventoryTransactionItem, InventoryTransactionItem.transaction_id == InventoryTransaction.id)
        .where(
            InventoryTransaction.status == InventoryTransactionStatus.posted,
            InventoryTransaction.transaction_type == InventoryTransactionType.stock_issue,
        )
        .group_by(InventoryTransaction.id)
        .subquery()
    )


def _profitability(db: Session, date_from: date, date_to: date) -> ProfitabilitySummary:
    filters = _profit_filters(date_from, date_to)
    gross_sales, item_discounts, order_discounts, net_sales = db.execute(
        select(
            func.coalesce(func.sum(Order.subtotal), 0),
            func.coalesce(func.sum(Order.item_discount_total), 0),
            func.coalesce(func.sum(Order.order_discount_amount), 0),
            func.coalesce(func.sum(Order.grand_total), 0),
        ).where(*filters)
    ).one()
    cogs = db.scalar(
        select(func.coalesce(func.sum(InventoryTransactionItem.total_cost), 0))
        .select_from(Order)
        .join(InventoryTransaction, Order.inventory_transaction_id == InventoryTransaction.id)
        .join(InventoryTransactionItem, InventoryTransactionItem.transaction_id == InventoryTransaction.id)
        .where(
            *filters,
            InventoryTransaction.status == InventoryTransactionStatus.posted,
            InventoryTransaction.transaction_type == InventoryTransactionType.stock_issue,
        )
    )
    net = _money(net_sales)
    cost = _money(cogs)
    profit = q_money(net - cost)
    return ProfitabilitySummary(
        gross_sales=_money(gross_sales),
        item_discounts=_money(item_discounts),
        order_discounts=_money(order_discounts),
        net_sales=net,
        cogs=cost,
        gross_profit=profit,
        gross_profit_margin=_margin(profit, net),
    )


def _ledger_filters(view: LedgerView, date_from: date, date_to: date) -> list:
    if view == "credit":
        return [
            Order.order_date >= date_from,
            Order.order_date <= date_to,
            CustomerLedger.remaining_balance > 0,
        ]
    if view == "payments":
        return [
            Order.order_date >= date_from,
            Order.order_date <= date_to,
            CustomerLedger.amount_paid > 0,
        ]
    return [
        Order.order_date >= date_from,
        Order.order_date <= date_to,
        CustomerLedger.remaining_balance > 0,
    ]


def _ledger_amount_column(view: LedgerView):
    if view == "payments":
        return CustomerLedger.amount_paid
    return CustomerLedger.remaining_balance


def _ledger_query(filters: list):
    return (
        select(CustomerLedger, Customer, Order)
        .join(Customer, CustomerLedger.customer_id == Customer.id)
        .join(Order, CustomerLedger.order_id == Order.id)
        .where(*filters)
    )


def _ledger_sum(db: Session, view: LedgerView, date_from: date, date_to: date) -> Decimal:
    column = _ledger_amount_column(view)
    value = db.scalar(
        select(func.coalesce(func.sum(column), 0))
        .select_from(CustomerLedger)
        .join(Order, CustomerLedger.order_id == Order.id)
        .where(*_ledger_filters(view, date_from, date_to))
    )
    return _money(value)


def summary(db: Session, date_from: date, date_to: date) -> GrossProfitSummary:
    _require_range(date_from, date_to)
    return GrossProfitSummary(
        date_from=date_from,
        date_to=date_to,
        profitability=_profitability(db, date_from, date_to),
        ledger=LedgerSummary(
            total_credit_sales=_ledger_sum(db, "credit", date_from, date_to),
            ledger_payments_received=_ledger_sum(db, "payments", date_from, date_to),
            outstanding_ledger=_ledger_sum(db, "outstanding", date_from, date_to),
        ),
    )


def _order_row(order: Order, cogs: object) -> GrossProfitOrderOut:
    cost = _money(cogs)
    net = _money(order.grand_total)
    return GrossProfitOrderOut(
        id=order.id,
        order_number=order.order_number,
        order_date=order.order_date,
        gross_sales=_money(order.subtotal),
        item_discounts=_money(order.item_discount_total),
        order_discounts=_money(order.order_discount_amount),
        net_sales=net,
        cogs=cost,
        gross_profit=q_money(net - cost),
    )


def list_orders(
    db: Session,
    *,
    date_from: date,
    date_to: date,
    q: str | None,
    page: int,
    page_size: int,
    sort: str,
    direction: str,
) -> GrossProfitOrderPage:
    _require_range(date_from, date_to)
    filters = _profit_filters(date_from, date_to)
    search = _order_search(q)
    if search is not None:
        filters.append(search)
    total = db.scalar(select(func.count()).select_from(Order).where(*filters)) or 0
    cogs_sq = _cogs_by_transaction()
    cogs_value = func.coalesce(cogs_sq.c.cogs, 0)
    sort_columns = {**ORDER_SORTS, "cogs": cogs_value, "gross_profit": Order.grand_total - cogs_value}
    column = sort_columns.get(sort, Order.order_date)
    ordering = column.desc() if direction == "desc" else column.asc()
    rows = db.execute(
        select(Order, cogs_value)
        .outerjoin(cogs_sq, cogs_sq.c.transaction_id == Order.inventory_transaction_id)
        .where(*filters)
        .order_by(ordering, Order.order_number.asc(), Order.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return GrossProfitOrderPage(
        items=[_order_row(order, cogs) for order, cogs in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


def get_order(db: Session, order_id: uuid.UUID) -> GrossProfitOrderDetail:
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .options(
            selectinload(Order.items),
            selectinload(Order.inventory_transaction)
            .selectinload(InventoryTransaction.items)
            .selectinload(InventoryTransactionItem.product),
            joinedload(Order.ledger),
            joinedload(Order.customer),
        )
    )
    if order is None:
        raise CatalogueError("Order not found", 404)
    transaction = order.inventory_transaction
    cost_lines: list[GrossProfitCostLineOut] = []
    if transaction is not None and transaction.transaction_type == InventoryTransactionType.stock_issue:
        cost_lines = [
            GrossProfitCostLineOut(
                id=item.id,
                product_name=item.product.name,
                sku=item.product.sku,
                quantity=item.quantity,
                unit_cost=_money(item.unit_cost),
                total_cost=_money(item.total_cost),
            )
            for item in transaction.items
        ]
    cogs = q_money(sum((line.total_cost for line in cost_lines), Decimal("0")))
    reported = _order_row(order, cogs)
    ledger = None
    if order.ledger is not None:
        ledger = GrossProfitLedgerOut(
            order_amount=_money(order.ledger.order_amount),
            amount_paid=_money(order.ledger.amount_paid),
            outstanding_amount=_money(order.ledger.remaining_balance),
            status=order.ledger.status,
        )
    return GrossProfitOrderDetail(
        **reported.model_dump(),
        status=order.status,
        customer_id=order.customer_id,
        customer_name=order.customer.name if order.customer is not None else None,
        gross_profit_margin=_margin(reported.gross_profit, reported.net_sales),
        lines=[
            GrossProfitLineOut(
                id=item.id,
                product_name=item.product_name_snapshot,
                sku=item.sku_snapshot,
                unit_name=item.unit_name_snapshot,
                quantity=item.quantity,
                unit_price=_money(item.unit_price),
                discount_amount=_money(item.discount_amount),
                subtotal=_money(item.subtotal),
                total=_money(item.total),
            )
            for item in order.items
        ],
        cost_lines=cost_lines,
        ledger=ledger,
    )


def list_ledger_details(
    db: Session,
    *,
    view: LedgerView,
    date_from: date,
    date_to: date,
    q: str | None,
    customer_id: uuid.UUID | None,
    page: int,
    page_size: int,
    sort: str,
    direction: str,
) -> LedgerDetailPage:
    _require_range(date_from, date_to)
    filters = _ledger_filters(view, date_from, date_to)
    if customer_id is not None:
        filters.append(CustomerLedger.customer_id == customer_id)
    if q and q.strip():
        pattern = _like(q.strip())
        filters.append(or_(Customer.name.ilike(pattern, escape="\\"), Order.order_number.ilike(pattern, escape="\\")))
    stmt = _ledger_query(filters)
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    amount_total = _money(
        db.scalar(
            select(func.coalesce(func.sum(_ledger_amount_column(view)), 0))
            .select_from(CustomerLedger)
            .join(Customer, CustomerLedger.customer_id == Customer.id)
            .join(Order, CustomerLedger.order_id == Order.id)
            .where(*filters)
        )
    )
    column = LEDGER_SORTS.get(sort, Order.order_date)
    ordering = column.desc() if direction == "desc" else column.asc()
    rows = db.execute(
        stmt.order_by(ordering, Order.order_number.asc(), CustomerLedger.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return LedgerDetailPage(
        items=[
            LedgerDetailOut(
                id=ledger.id,
                customer_id=customer.id,
                customer_name=customer.name,
                order_id=order.id,
                order_number=order.order_number,
                order_date=order.order_date,
                order_amount=_money(ledger.order_amount),
                amount_paid=_money(ledger.amount_paid),
                outstanding_amount=_money(ledger.remaining_balance),
            )
            for ledger, customer, order in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
        view=view,
        amount_total=amount_total,
    )
