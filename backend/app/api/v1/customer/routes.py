import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.customer.enums import LedgerStatus
from app.schemas.customer.customer import CustomerCreate, CustomerOut, CustomerPage, CustomerUpdate
from app.schemas.customer.ledger import (
    AvailableOrderOut,
    CustomerLedgerList,
    CustomerLedgerOut,
    LedgerOrderIn,
    PaymentIn,
    PendingLedgerPage,
)
from app.services.customer import customer_ledger, customers

router = APIRouter(prefix="/customers", tags=["customers"])


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(data: CustomerCreate, db: Session = Depends(get_db)) -> CustomerOut:
    return CustomerOut.model_validate(customers.create_customer(db, data))


@router.get("", response_model=CustomerPage)
def list_customers(
    q: str | None = None,
    include_inactive: bool = True,
    is_active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort: str = Query("name"),
    direction: str = Query("asc"),
    db: Session = Depends(get_db),
) -> CustomerPage:
    items, total, outstanding_total = customers.list_customers(
        db,
        q=q,
        include_inactive=include_inactive,
        is_active=is_active,
        page=page,
        page_size=page_size,
        sort=sort,
        direction=direction,
    )
    return CustomerPage(
        items=[CustomerOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        outstanding_total=outstanding_total,
    )


@router.get("/pending-ledgers", response_model=PendingLedgerPage)
def pending_ledgers(
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    status: LedgerStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PendingLedgerPage:
    return customer_ledger.list_pending_ledgers(
        db,
        q=q,
        date_from=date_from,
        date_to=date_to,
        status=status,
        page=page,
        page_size=page_size,
    )


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: uuid.UUID, db: Session = Depends(get_db)) -> CustomerOut:
    return CustomerOut.model_validate(customers.get_customer(db, customer_id))


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: uuid.UUID, data: CustomerUpdate, db: Session = Depends(get_db)) -> CustomerOut:
    customer = customers.get_customer(db, customer_id)
    return CustomerOut.model_validate(customers.update_customer(db, customer, data))


@router.get("/{customer_id}/ledger", response_model=CustomerLedgerList)
def customer_ledger_list(customer_id: uuid.UUID, db: Session = Depends(get_db)) -> CustomerLedgerList:
    return customer_ledger.list_ledger(db, customer_id)


@router.get("/{customer_id}/ledger/orders-available", response_model=list[AvailableOrderOut])
def orders_available(customer_id: uuid.UUID, db: Session = Depends(get_db)) -> list[AvailableOrderOut]:
    return customer_ledger.list_available_orders(db, customer_id)


@router.post("/{customer_id}/ledger", response_model=CustomerLedgerOut, status_code=status.HTTP_201_CREATED)
def create_ledger(customer_id: uuid.UUID, data: LedgerOrderIn, db: Session = Depends(get_db)) -> CustomerLedgerOut:
    return customer_ledger.add_order_to_ledger(db, customer_id, data.order_id, data.amount_paid)


@router.post("/{customer_id}/ledger/orders", response_model=CustomerLedgerOut, status_code=status.HTTP_201_CREATED)
def add_ledger_order(customer_id: uuid.UUID, data: LedgerOrderIn, db: Session = Depends(get_db)) -> CustomerLedgerOut:
    return customer_ledger.add_order_to_ledger(db, customer_id, data.order_id, data.amount_paid)


@router.post("/{customer_id}/ledger/payments", response_model=CustomerOut)
def receive_account_payment(customer_id: uuid.UUID, data: PaymentIn, db: Session = Depends(get_db)) -> CustomerOut:
    return CustomerOut.model_validate(customer_ledger.receive_account_payment(db, customer_id, data.amount))


@router.post("/{customer_id}/ledger/{ledger_id}/payments", response_model=CustomerLedgerOut)
def receive_order_payment(
    customer_id: uuid.UUID,
    ledger_id: uuid.UUID,
    data: PaymentIn,
    db: Session = Depends(get_db),
) -> CustomerLedgerOut:
    return customer_ledger.receive_ledger_payment(db, customer_id, ledger_id, data.amount)
