"""Delivery fee calculation. This module does not write and has no HTTP types."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import CatalogueError
from app.models.delivery.delivery_fee_setting import DeliveryFeeSetting
from app.models.product import Product
from app.models.unit import Unit
from app.schemas.delivery.order_delivery import DeliveryCalcItemIn, DeliveryCalcItemOut, DeliveryCalcOut
from app.services.order.calculation import q_money

_NO_CONFIGURATION = "No active delivery fee configuration"
_SMALL_FEE_MISSING = "Small unit delivery fee is not configured"
_UNIT_MISMATCH = "Unit does not match this product's selling unit or quantity unit"
_PRODUCT_MISSING = "Product not found"
_UNIT_MISSING = "Unit not found"


def calculate_delivery_fee(db: Session, order_items: list[DeliveryCalcItemIn]) -> DeliveryCalcOut:
    if any(item.quantity <= 0 for item in order_items):
        raise CatalogueError("Quantity must be greater than zero", 422)
    product_ids = {item.product_id for item in order_items}
    unit_ids = {item.unit_id for item in order_items}
    products = {
        product.id: product
        for product in db.scalars(
            select(Product)
            .where(Product.id.in_(product_ids))
            .options(selectinload(Product.selling_unit), selectinload(Product.net_quantity_unit))
        ).all()
    }
    settings = {
        setting.product_id: setting
        for setting in db.scalars(
            select(DeliveryFeeSetting).where(
                DeliveryFeeSetting.product_id.in_(product_ids),
                DeliveryFeeSetting.is_active.is_(True),
            )
        ).all()
    }
    units = {unit.id: unit for unit in db.scalars(select(Unit).where(Unit.id.in_(unit_ids))).all()}
    included: list[DeliveryCalcItemOut] = []
    excluded: list[DeliveryCalcItemOut] = []
    for item in order_items:
        line, keep = _price_item(item, products.get(item.product_id), settings.get(item.product_id), units.get(item.unit_id))
        if keep:
            included.append(line)
        else:
            excluded.append(line)
    total = q_money(sum((line.total_delivery_fee for line in included), Decimal("0")))
    return DeliveryCalcOut(items=included, total_delivery_fee=total, excluded_items=excluded, currency="PKR")


def _price_item(
    item: DeliveryCalcItemIn,
    product: Product | None,
    setting: DeliveryFeeSetting | None,
    unit: Unit | None,
) -> tuple[DeliveryCalcItemOut, bool]:
    product_name = None if product is None else product.name
    unit_symbol = None if unit is None else unit.symbol
    if product is None or product.deleted_at is not None:
        return _excluded(item, _PRODUCT_MISSING, product_name, unit_symbol), False
    if unit is None:
        return _excluded(item, _UNIT_MISSING, product_name, unit_symbol), False
    if setting is None:
        return _excluded(item, _NO_CONFIGURATION, product_name, unit_symbol), False
    if item.unit_id == product.selling_unit_id:
        return _included(item, setting.big_unit_delivery_fee, product_name, unit_symbol), True
    if product.net_quantity_unit_id is not None and item.unit_id == product.net_quantity_unit_id:
        if setting.small_unit_delivery_fee is None:
            return _excluded(item, _SMALL_FEE_MISSING, product_name, unit_symbol), False
        return _included(item, setting.small_unit_delivery_fee, product_name, unit_symbol), True
    return _excluded(item, _UNIT_MISMATCH, product_name, unit_symbol), False


def _included(item: DeliveryCalcItemIn, fee: Decimal, product_name: str | None, unit_symbol: str | None) -> DeliveryCalcItemOut:
    per_unit = q_money(fee)
    return DeliveryCalcItemOut(
        product_id=item.product_id,
        product_name=product_name,
        quantity=item.quantity,
        unit_id=item.unit_id,
        unit_symbol=unit_symbol,
        delivery_fee_per_unit=per_unit,
        total_delivery_fee=q_money(item.quantity * per_unit),
        included=True,
    )


def _excluded(item: DeliveryCalcItemIn, reason: str, product_name: str | None, unit_symbol: str | None) -> DeliveryCalcItemOut:
    return DeliveryCalcItemOut(
        product_id=item.product_id,
        product_name=product_name,
        quantity=item.quantity,
        unit_id=item.unit_id,
        unit_symbol=unit_symbol,
        delivery_fee_per_unit=None,
        total_delivery_fee=Decimal("0.00"),
        included=False,
        reason=reason,
    )
