import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.reports.gross_profit import (
    GrossProfitOrderDetail,
    GrossProfitOrderPage,
    GrossProfitSummary,
    LedgerDetailPage,
    LedgerView,
)
from app.services.reports import gross_profit

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/gross-profit/summary", response_model=GrossProfitSummary)
def gross_profit_summary(
    date_from: date,
    date_to: date,
    db: Session = Depends(get_db),
) -> GrossProfitSummary:
    return gross_profit.summary(db, date_from, date_to)


@router.get("/gross-profit/orders", response_model=GrossProfitOrderPage)
def gross_profit_orders(
    date_from: date,
    date_to: date,
    q: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort: str = Query("order_date"),
    direction: str = Query("asc"),
    db: Session = Depends(get_db),
) -> GrossProfitOrderPage:
    return gross_profit.list_orders(
        db,
        date_from=date_from,
        date_to=date_to,
        q=q,
        page=page,
        page_size=page_size,
        sort=sort,
        direction=direction,
    )


@router.get("/gross-profit/orders/{order_id}", response_model=GrossProfitOrderDetail)
def gross_profit_order(order_id: uuid.UUID, db: Session = Depends(get_db)) -> GrossProfitOrderDetail:
    return gross_profit.get_order(db, order_id)


@router.get("/gross-profit/ledger-details", response_model=LedgerDetailPage)
def gross_profit_ledger_details(
    date_from: date,
    date_to: date,
    view: LedgerView = Query("credit"),
    q: str | None = None,
    customer_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort: str = Query("order_date"),
    direction: str = Query("asc"),
    db: Session = Depends(get_db),
) -> LedgerDetailPage:
    return gross_profit.list_ledger_details(
        db,
        view=view,
        date_from=date_from,
        date_to=date_to,
        q=q,
        customer_id=customer_id,
        page=page,
        page_size=page_size,
        sort=sort,
        direction=direction,
    )
