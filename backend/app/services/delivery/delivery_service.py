"""Delivery boys, fee settings, delivery orders, and settlement."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased, selectinload

from app.core.exceptions import CatalogueError
from app.models.delivery.delivery_boy import DeliveryBoy
from app.models.delivery.delivery_fee_setting import DeliveryFeeSetting
from app.models.delivery.enums import DeliveryPaymentStatus
from app.models.delivery.order_delivery import OrderDelivery
from app.models.order.enums import OrderStatus
from app.models.order.order import Order
from app.models.product import Product
from app.models.unit import Unit
from app.schemas.delivery.delivery_boy import (
    DeliveryBoyListItem,
    DeliveryBoyOut,
    DeliveryBoySummary,
    DeliveryBoyWrite,
)
from app.schemas.delivery.delivery_fee_setting import DeliveryFeeSettingOut, DeliveryFeeSettingUpdate, DeliveryFeeSettingWrite
from app.schemas.delivery.order_delivery import (
    DeliveryCalcIn,
    DeliveryCalcItemIn,
    DeliveryCalcOut,
    OrderDeliveryOut,
    OrderDeliveryWrite,
    PaymentAllocationOut,
    RecordPaymentOut,
)
from app.services.delivery import delivery_repository as repository
from app.services.delivery.delivery_calculator import calculate_delivery_fee
from app.services.delivery.payable import refresh_payable_total
from app.services.order.calculation import q_money

_COUNTED_ORDER_STATUSES = (OrderStatus.confirmed, OrderStatus.completed)


def payment_status_for(amount_paid: Decimal, final_fee: Decimal) -> DeliveryPaymentStatus:
    paid = q_money(amount_paid)
    fee = q_money(final_fee)
    if paid <= 0:
        return DeliveryPaymentStatus.unpaid
    if paid < fee:
        return DeliveryPaymentStatus.partially_paid
    return DeliveryPaymentStatus.paid


def outstanding_amount(delivery: OrderDelivery) -> Decimal:
    return q_money(delivery.final_delivery_fee - delivery.amount_paid)


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _money_sum(value: object) -> Decimal:
    return q_money(Decimal(value or 0))


def _boy_unpaid_count():
    return (
        select(func.count(OrderDelivery.id))
        .join(Order, OrderDelivery.order_id == Order.id)
        .where(
            OrderDelivery.delivery_boy_id == DeliveryBoy.id,
            Order.status.in_(_COUNTED_ORDER_STATUSES),
            OrderDelivery.payment_status != DeliveryPaymentStatus.paid,
        )
        .correlate(DeliveryBoy)
        .scalar_subquery()
    )


def _boy_remaining():
    remaining = OrderDelivery.final_delivery_fee - OrderDelivery.amount_paid
    return (
        select(func.coalesce(func.sum(remaining), 0))
        .join(Order, OrderDelivery.order_id == Order.id)
        .where(
            OrderDelivery.delivery_boy_id == DeliveryBoy.id,
            Order.status.in_(_COUNTED_ORDER_STATUSES),
            OrderDelivery.payment_status != DeliveryPaymentStatus.paid,
        )
        .correlate(DeliveryBoy)
        .scalar_subquery()
    )


def create_boy(db: Session, data: DeliveryBoyWrite) -> DeliveryBoy:
    boy = DeliveryBoy(name=data.name, phone=data.phone, is_active=True)
    db.add(boy)
    db.flush()
    return boy


def update_boy(db: Session, boy_id: uuid.UUID, data: DeliveryBoyWrite) -> DeliveryBoy:
    boy = repository.get_boy(db, boy_id)
    boy.name = data.name
    boy.phone = data.phone
    db.flush()
    return boy


def set_boy_status(db: Session, boy_id: uuid.UUID, is_active: bool) -> DeliveryBoy:
    boy = repository.get_boy(db, boy_id)
    boy.is_active = is_active
    db.flush()
    return boy


def get_boy(db: Session, boy_id: uuid.UUID) -> DeliveryBoy:
    return repository.get_boy(db, boy_id)


def list_boys(
    db: Session,
    *,
    page: int,
    page_size: int,
    q: str | None,
    is_active: bool | None,
    sort: str,
    direction: str,
) -> tuple[list[DeliveryBoyListItem], int]:
    unpaid = _boy_unpaid_count()
    remaining = _boy_remaining()
    stmt = select(DeliveryBoy, unpaid, remaining)
    if q and q.strip():
        pattern = _like(q.strip())
        stmt = stmt.where(or_(DeliveryBoy.name.ilike(pattern, escape="\\"), DeliveryBoy.phone.ilike(pattern, escape="\\")))
    if is_active is not None:
        stmt = stmt.where(DeliveryBoy.is_active.is_(is_active))
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    columns = {
        "name": DeliveryBoy.name,
        "phone": DeliveryBoy.phone,
        "remaining": remaining,
        "created_at": DeliveryBoy.created_at,
    }
    column = columns.get(sort, DeliveryBoy.name)
    ordering = column.desc() if direction == "desc" else column.asc()
    rows = db.execute(stmt.order_by(ordering, DeliveryBoy.name.asc()).offset((page - 1) * page_size).limit(page_size)).all()
    return [
        DeliveryBoyListItem(
            id=boy.id,
            name=boy.name,
            phone=boy.phone,
            is_active=boy.is_active,
            created_at=boy.created_at,
            updated_at=boy.updated_at,
            unpaid_orders=int(unpaid_count or 0),
            remaining_total=_money_sum(remaining_total),
        )
        for boy, unpaid_count, remaining_total in rows
    ], total


def boy_summary(db: Session, boy_id: uuid.UUID) -> DeliveryBoySummary:
    boy = repository.get_boy(db, boy_id)
    open_balance = (
        OrderDelivery.delivery_boy_id == boy.id,
        Order.status.in_(_COUNTED_ORDER_STATUSES),
        OrderDelivery.payment_status != DeliveryPaymentStatus.paid,
    )
    unpaid = db.scalar(
        select(func.count(OrderDelivery.id)).join(Order, OrderDelivery.order_id == Order.id).where(*open_balance)
    ) or 0
    remaining = db.scalar(
        select(func.coalesce(func.sum(OrderDelivery.final_delivery_fee - OrderDelivery.amount_paid), 0))
        .join(Order, OrderDelivery.order_id == Order.id)
        .where(*open_balance)
    )
    return DeliveryBoySummary(unpaid_orders=int(unpaid), remaining_total=_money_sum(remaining))


def _product_for_fee(db: Session, product_id: uuid.UUID) -> Product:
    product = db.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        raise CatalogueError("Product not found", 404)
    return product


def _checked_small_fee(product: Product, small_fee: Decimal | None) -> Decimal | None:
    if product.net_quantity_unit_id is None:
        if small_fee is not None:
            raise CatalogueError("This product has no small unit", 422)
        return None
    if small_fee is None:
        return None
    return q_money(small_fee)


def _setting_out(setting: DeliveryFeeSetting, product: Product, big_unit: Unit, small_unit: Unit | None) -> DeliveryFeeSettingOut:
    return DeliveryFeeSettingOut(
        id=setting.id,
        product_id=product.id,
        product_name=product.name,
        big_unit_id=big_unit.id,
        big_unit_name=big_unit.name,
        big_unit_symbol=big_unit.symbol,
        big_unit_delivery_fee=setting.big_unit_delivery_fee,
        small_unit_id=None if small_unit is None else small_unit.id,
        small_unit_name=None if small_unit is None else small_unit.name,
        small_unit_symbol=None if small_unit is None else small_unit.symbol,
        small_unit_delivery_fee=setting.small_unit_delivery_fee,
        is_active=setting.is_active,
        created_at=setting.created_at,
        updated_at=setting.updated_at,
    )


def _setting_rows(db: Session, stmt):
    big_unit = aliased(Unit)
    small_unit = aliased(Unit)
    query = (
        stmt.join(Product, DeliveryFeeSetting.product_id == Product.id)
        .join(big_unit, Product.selling_unit_id == big_unit.id)
        .outerjoin(small_unit, Product.net_quantity_unit_id == small_unit.id)
        .add_columns(Product, big_unit, small_unit)
    )
    return db.execute(query).all()


def create_setting(db: Session, data: DeliveryFeeSettingWrite) -> DeliveryFeeSettingOut:
    product = _product_for_fee(db, data.product_id)
    existing = db.scalar(select(DeliveryFeeSetting.id).where(DeliveryFeeSetting.product_id == product.id))
    if existing is not None:
        raise CatalogueError("This product already has a delivery fee configuration", 409)
    setting = DeliveryFeeSetting(
        product_id=product.id,
        big_unit_delivery_fee=q_money(data.big_unit_delivery_fee),
        small_unit_delivery_fee=_checked_small_fee(product, data.small_unit_delivery_fee),
        is_active=True,
    )
    db.add(setting)
    db.flush()
    return get_setting(db, setting.id)


def update_setting(db: Session, setting_id: uuid.UUID, data: DeliveryFeeSettingUpdate) -> DeliveryFeeSettingOut:
    setting = repository.get_setting(db, setting_id)
    product = _product_for_fee(db, setting.product_id)
    setting.big_unit_delivery_fee = q_money(data.big_unit_delivery_fee)
    setting.small_unit_delivery_fee = _checked_small_fee(product, data.small_unit_delivery_fee)
    db.flush()
    return get_setting(db, setting.id)


def set_setting_status(db: Session, setting_id: uuid.UUID, is_active: bool) -> DeliveryFeeSettingOut:
    setting = repository.get_setting(db, setting_id)
    setting.is_active = is_active
    db.flush()
    return get_setting(db, setting.id)


def get_setting(db: Session, setting_id: uuid.UUID) -> DeliveryFeeSettingOut:
    rows = _setting_rows(db, select(DeliveryFeeSetting).where(DeliveryFeeSetting.id == setting_id))
    if not rows:
        raise CatalogueError("Delivery fee configuration not found", 404)
    setting, product, big_unit, small_unit = rows[0]
    return _setting_out(setting, product, big_unit, small_unit)


def list_settings(
    db: Session,
    *,
    page: int,
    page_size: int,
    q: str | None,
    is_active: bool | None,
) -> tuple[list[DeliveryFeeSettingOut], int]:
    big_unit = aliased(Unit)
    small_unit = aliased(Unit)
    stmt = (
        select(DeliveryFeeSetting, Product, big_unit, small_unit)
        .join(Product, DeliveryFeeSetting.product_id == Product.id)
        .join(big_unit, Product.selling_unit_id == big_unit.id)
        .outerjoin(small_unit, Product.net_quantity_unit_id == small_unit.id)
    )
    if q and q.strip():
        stmt = stmt.where(Product.name.ilike(_like(q.strip()), escape="\\"))
    if is_active is not None:
        stmt = stmt.where(DeliveryFeeSetting.is_active.is_(is_active))
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.execute(
        stmt.order_by(Product.name.asc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return [_setting_out(setting, product, big, small) for setting, product, big, small in rows], total


def preview_fee(db: Session, data: DeliveryCalcIn) -> DeliveryCalcOut:
    return calculate_delivery_fee(db, data.order_items)


def _breakdown(delivery: OrderDelivery) -> DeliveryCalcOut | None:
    if delivery.calculation_breakdown is None:
        return None
    return DeliveryCalcOut.model_validate(delivery.calculation_breakdown)


def to_delivery_out(delivery: OrderDelivery, order: Order) -> OrderDeliveryOut:
    customer = order.customer
    boy = delivery.delivery_boy
    return OrderDeliveryOut(
        id=delivery.id,
        order_id=order.id,
        order_number=order.order_number,
        order_date=order.order_date,
        customer_name=None if customer is None else customer.name,
        delivery_boy_id=delivery.delivery_boy_id,
        delivery_boy_name=boy.name,
        calculated_delivery_fee=delivery.calculated_delivery_fee,
        final_delivery_fee=delivery.final_delivery_fee,
        is_fee_overridden=delivery.is_fee_overridden,
        override_reason=delivery.override_reason,
        amount_paid=delivery.amount_paid,
        outstanding_amount=outstanding_amount(delivery),
        payment_status=delivery.payment_status,
        calculation_breakdown=_breakdown(delivery),
        created_at=delivery.created_at,
        updated_at=delivery.updated_at,
    )


def _load_delivery_out(db: Session, delivery: OrderDelivery) -> OrderDeliveryOut:
    order = db.scalar(
        select(Order)
        .where(Order.id == delivery.order_id)
        .options(selectinload(Order.customer))
    )
    if order is None:
        raise CatalogueError("Order not found", 404)
    if delivery.delivery_boy is None:
        db.refresh(delivery, attribute_names=["delivery_boy"])
    return to_delivery_out(delivery, order)


def _apply_final_fee(delivery: OrderDelivery, fee: Decimal) -> None:
    amount = q_money(fee)
    if amount < 0:
        raise CatalogueError("Delivery fee cannot be negative", 422)
    if amount < delivery.amount_paid:
        raise CatalogueError("Delivery fee cannot be less than the amount already paid", 409)
    delivery.final_delivery_fee = amount
    delivery.payment_status = payment_status_for(delivery.amount_paid, amount)


def assign_delivery(db: Session, order_id: uuid.UUID, data: OrderDeliveryWrite) -> OrderDeliveryOut:
    order = repository.lock_order(db, order_id)
    boy = repository.get_boy(db, data.delivery_boy_id)
    delivery = order.delivery
    if not boy.is_active and (delivery is None or delivery.delivery_boy_id != boy.id):
        raise CatalogueError("Inactive delivery boys cannot be assigned", 422)
    if delivery is None:
        delivery = OrderDelivery(
            order_id=order.id,
            delivery_boy_id=boy.id,
            calculated_delivery_fee=Decimal("0.00"),
            final_delivery_fee=Decimal("0.00"),
            is_fee_overridden=False,
            amount_paid=Decimal("0.00"),
            payment_status=DeliveryPaymentStatus.unpaid,
        )
        delivery.delivery_boy = boy
        order.delivery = delivery
        db.add(delivery)
    else:
        delivery.delivery_boy_id = boy.id
        delivery.delivery_boy = boy
    if data.apply_override:
        if data.final_delivery_fee is None:
            raise CatalogueError("Enter the final delivery fee", 422)
        _apply_final_fee(delivery, data.final_delivery_fee)
        delivery.is_fee_overridden = delivery.final_delivery_fee != delivery.calculated_delivery_fee
        delivery.override_reason = data.cleaned_reason() if delivery.is_fee_overridden else None
    refresh_payable_total(db, order, delivery)
    db.flush()
    return to_delivery_out(delivery, order)


def calculate_for_order(db: Session, order_id: uuid.UUID) -> OrderDeliveryOut:
    order = repository.lock_order(db, order_id)
    delivery = order.delivery
    if delivery is None:
        raise CatalogueError("Assign a delivery boy before calculating the delivery fee", 422)
    items = [
        DeliveryCalcItemIn(product_id=item.product_id, quantity=item.quantity, unit_id=item.unit_id) for item in order.items
    ]
    result = calculate_delivery_fee(db, items)
    delivery.calculated_delivery_fee = result.total_delivery_fee
    delivery.calculation_breakdown = result.model_dump(mode="json")
    if not delivery.is_fee_overridden:
        _apply_final_fee(delivery, result.total_delivery_fee)
    refresh_payable_total(db, order, delivery)
    db.flush()
    return to_delivery_out(delivery, order)


def get_delivery(db: Session, delivery_id: uuid.UUID) -> OrderDeliveryOut:
    delivery = db.scalar(
        select(OrderDelivery)
        .where(OrderDelivery.id == delivery_id)
        .options(selectinload(OrderDelivery.delivery_boy))
    )
    if delivery is None:
        raise CatalogueError("Delivery order not found", 404)
    return _load_delivery_out(db, delivery)


def list_unpaid_orders(
    db: Session,
    *,
    delivery_boy_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[OrderDeliveryOut], int]:
    stmt = (
        select(OrderDelivery, Order)
        .join(Order, OrderDelivery.order_id == Order.id)
        .where(
            OrderDelivery.delivery_boy_id == delivery_boy_id,
            Order.status.in_(_COUNTED_ORDER_STATUSES),
            OrderDelivery.payment_status != DeliveryPaymentStatus.paid,
        )
        .options(selectinload(OrderDelivery.delivery_boy), selectinload(Order.customer))
    )
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.execute(
        stmt.order_by(Order.order_date.asc(), OrderDelivery.created_at.asc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return [to_delivery_out(delivery, order) for delivery, order in rows], total


def mark_paid(db: Session, order_ids: list[uuid.UUID]) -> list[OrderDeliveryOut]:
    rows = repository.lock_deliveries(db, order_ids)
    for delivery, _order in rows:
        delivery.amount_paid = delivery.final_delivery_fee
        delivery.payment_status = (
            DeliveryPaymentStatus.paid if delivery.final_delivery_fee == 0 else payment_status_for(delivery.amount_paid, delivery.final_delivery_fee)
        )
    db.flush()
    return [to_delivery_out(delivery, order) for delivery, order in rows]


def record_payment(db: Session, order_ids: list[uuid.UUID], amount: Decimal) -> RecordPaymentOut:
    received = q_money(amount)
    if received <= 0:
        raise CatalogueError("Payment amount must be greater than zero", 422)
    rows = repository.lock_deliveries(db, order_ids)
    ranked = sorted(rows, key=lambda pair: (pair[1].order_date, pair[0].created_at, str(pair[0].id)))
    available = q_money(sum((outstanding_amount(delivery) for delivery, _order in ranked), Decimal("0")))
    if received > available:
        raise CatalogueError("Payment exceeds the outstanding amount of the selected orders", 422)
    left = received
    allocations: list[PaymentAllocationOut] = []
    for delivery, order in ranked:
        if left <= 0:
            break
        room = outstanding_amount(delivery)
        if room <= 0:
            continue
        share = room if left >= room else left
        delivery.amount_paid = q_money(delivery.amount_paid + share)
        delivery.payment_status = payment_status_for(delivery.amount_paid, delivery.final_delivery_fee)
        left = q_money(left - share)
        allocations.append(
            PaymentAllocationOut(
                order_id=order.id,
                order_number=order.order_number,
                applied=share,
                amount_paid=delivery.amount_paid,
                outstanding_amount=outstanding_amount(delivery),
                payment_status=delivery.payment_status,
            )
        )
    if left != 0:
        raise CatalogueError("Payment could not be allocated", 409)
    db.flush()
    return RecordPaymentOut(amount=received, allocations=allocations)


def order_delivery_summary(order: Order) -> OrderDeliveryOut | None:
    if order.delivery is None:
        return None
    return to_delivery_out(order.delivery, order)
