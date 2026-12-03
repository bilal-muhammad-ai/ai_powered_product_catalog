"""Confirm and cancel orders through the inventory ledger."""

import uuid
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import CatalogueError
from app.models.enums import InventoryTransactionType
from app.models.inventory import StockBalance
from app.models.order.enums import OrderStatus
from app.models.order.order import Order
from app.models.product import Product
from app.schemas.inventory import TransactionItemIn, TransactionWrite
from app.services.customer.customer_ledger import settle_ledger_on_cancel
from app.services.inventory_transactions import create_transaction, reverse_transaction
from app.services.inventory_valuation import q_qty
from app.services.unit_conversion import to_selling_quantity


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _lock(db: Session, order_id: uuid.UUID) -> Order:
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise CatalogueError("Order not found", 404)
    return order


def ensure_order_stock(db: Session, items: list) -> None:
    """Reject a draft whose lines need more than the selling-unit quantity on hand."""
    needed: dict[uuid.UUID, Decimal] = defaultdict(lambda: Decimal("0"))
    products: dict[uuid.UUID, Product] = {}
    for item in items:
        product = db.get(Product, item.product_id)
        if product is None:
            raise CatalogueError("Product not found", 404)
        needed[product.id] += to_selling_quantity(db, product, item.unit_id, item.quantity)
        products[product.id] = product
    for product_id, quantity in needed.items():
        balance = db.scalar(select(StockBalance).where(StockBalance.product_id == product_id))
        available = Decimal("0") if balance is None else balance.quantity_on_hand
        if available < quantity:
            product = products[product_id]
            symbol = product.selling_unit.symbol
            raise CatalogueError(
                f"{product.name} is not available in inventory. "
                f"On hand is {q_qty(available)} {symbol}, this order needs {q_qty(quantity)} {symbol}.",
                422,
            )


def confirm_order(db: Session, order: Order) -> Order:
    locked = _lock(db, order.id)
    if locked.status != OrderStatus.draft:
        raise CatalogueError("Only a draft order can be confirmed", 409)
    if not locked.items:
        raise CatalogueError("Add at least one product", 422)
    merged: dict[tuple[uuid.UUID, uuid.UUID], Decimal] = defaultdict(lambda: Decimal("0"))
    for item in locked.items:
        product = db.get(Product, item.product_id)
        if product is None:
            raise CatalogueError("Product not found", 404)
        to_selling_quantity(db, product, item.unit_id, item.quantity)
        merged[(product.id, item.unit_id)] += item.quantity
    lines = [
        TransactionItemIn(product_id=product_id, unit_id=unit_id, quantity=q_qty(quantity))
        for (product_id, unit_id), quantity in merged.items()
        if quantity > 0
    ]
    if not lines:
        raise CatalogueError("Quantity must be greater than zero", 422)
    transaction = create_transaction(
        db,
        TransactionWrite(
            transaction_type=InventoryTransactionType.stock_issue,
            transaction_date=locked.order_date,
            reference_number=locked.order_number,
            reference_type="order",
            reference_id=locked.id,
            reason=f"Order {locked.order_number}",
            items=lines,
            post=True,
        ),
    )
    locked.status = OrderStatus.confirmed
    locked.confirmed_at = _now()
    locked.inventory_transaction_id = transaction.id
    db.flush()
    return locked


def cancel_order(db: Session, order: Order) -> Order:
    locked = _lock(db, order.id)
    if locked.status != OrderStatus.confirmed:
        raise CatalogueError("Only a confirmed order can be cancelled", 409)
    if locked.inventory_transaction_id is None:
        raise CatalogueError("This order has no stock issue to reverse", 409)
    settle_ledger_on_cancel(db, locked)
    reverse_transaction(db, locked.inventory_transaction_id)
    locked.status = OrderStatus.cancelled
    locked.cancelled_at = _now()
    db.flush()
    return locked
