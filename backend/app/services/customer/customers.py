import uuid
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import CatalogueError
from app.models.customer.customer import Customer
from app.schemas.customer.customer import CustomerCreate, CustomerUpdate
from app.services.order.calculation import q_money

SORTS = {
    "name": Customer.name,
    "phone": Customer.phone,
    "outstanding_balance": Customer.outstanding_balance,
    "created_at": Customer.created_at,
}


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def get_customer(db: Session, customer_id: uuid.UUID) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise CatalogueError("Customer not found", 404)
    return customer


def create_customer(db: Session, data: CustomerCreate) -> Customer:
    customer = Customer(
        name=data.name,
        phone=data.phone,
        address=data.address,
        is_active=True,
        outstanding_balance=Decimal("0.00"),
    )
    db.add(customer)
    db.flush()
    return customer


def update_customer(db: Session, customer: Customer, data: CustomerUpdate) -> Customer:
    customer.name = data.name
    customer.phone = data.phone
    customer.address = data.address
    customer.is_active = data.is_active
    db.flush()
    return customer


def list_customers(
    db: Session,
    *,
    q: str | None,
    include_inactive: bool,
    is_active: bool | None,
    page: int,
    page_size: int,
    sort: str,
    direction: str,
) -> tuple[list[Customer], int, Decimal]:
    stmt = select(Customer)
    if is_active is not None:
        stmt = stmt.where(Customer.is_active.is_(is_active))
    elif not include_inactive:
        stmt = stmt.where(Customer.is_active.is_(True))
    if q and q.strip():
        pattern = _like(q.strip())
        stmt = stmt.where(or_(Customer.name.ilike(pattern, escape="\\"), Customer.phone.ilike(pattern, escape="\\")))
    filtered = stmt.order_by(None).subquery()
    total = db.scalar(select(func.count()).select_from(filtered)) or 0
    outstanding_raw = db.scalar(select(func.coalesce(func.sum(filtered.c.outstanding_balance), 0)))
    outstanding_total = q_money(Decimal(outstanding_raw or 0))
    column = SORTS.get(sort, Customer.name)
    ordering = column.desc() if direction == "desc" else column.asc()
    rows = list(db.scalars(stmt.order_by(ordering, Customer.name.asc()).offset((page - 1) * page_size).limit(page_size)))
    return rows, total, outstanding_total
