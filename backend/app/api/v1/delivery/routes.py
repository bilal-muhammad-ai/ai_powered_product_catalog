import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.common import Page
from app.schemas.delivery.delivery_boy import (
    DeliveryBoyListItem,
    DeliveryBoyOut,
    DeliveryBoyStatusUpdate,
    DeliveryBoySummary,
    DeliveryBoyWrite,
)
from app.schemas.delivery.delivery_fee_setting import (
    DeliveryFeeSettingOut,
    DeliveryFeeSettingStatusUpdate,
    DeliveryFeeSettingUpdate,
    DeliveryFeeSettingWrite,
)
from app.schemas.delivery.order_delivery import (
    BulkOrderIds,
    DeliveryCalcIn,
    DeliveryCalcOut,
    OrderDeliveryOut,
    OrderDeliveryWrite,
    RecordPaymentIn,
    RecordPaymentOut,
)
from app.services.delivery import delivery_service

router = APIRouter(prefix="/delivery", tags=["delivery"])


@router.get("/boys", response_model=Page[DeliveryBoyListItem])
def list_boys(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = None,
    is_active: bool | None = None,
    sort: str = Query("name"),
    direction: str = Query("asc"),
    db: Session = Depends(get_db),
) -> Page[DeliveryBoyListItem]:
    items, total = delivery_service.list_boys(
        db,
        page=page,
        page_size=page_size,
        q=q,
        is_active=is_active,
        sort=sort,
        direction=direction,
    )
    return Page(items=items, total=total, page=page, page_size=page_size)


@router.post("/boys", response_model=DeliveryBoyOut, status_code=status.HTTP_201_CREATED)
def create_boy(data: DeliveryBoyWrite, db: Session = Depends(get_db)) -> DeliveryBoyOut:
    return DeliveryBoyOut.model_validate(delivery_service.create_boy(db, data))


@router.get("/boys/{boy_id}", response_model=DeliveryBoyOut)
def get_boy(boy_id: uuid.UUID, db: Session = Depends(get_db)) -> DeliveryBoyOut:
    return DeliveryBoyOut.model_validate(delivery_service.get_boy(db, boy_id))


@router.put("/boys/{boy_id}", response_model=DeliveryBoyOut)
def update_boy(boy_id: uuid.UUID, data: DeliveryBoyWrite, db: Session = Depends(get_db)) -> DeliveryBoyOut:
    return DeliveryBoyOut.model_validate(delivery_service.update_boy(db, boy_id, data))


@router.patch("/boys/{boy_id}/status", response_model=DeliveryBoyOut)
def set_boy_status(boy_id: uuid.UUID, data: DeliveryBoyStatusUpdate, db: Session = Depends(get_db)) -> DeliveryBoyOut:
    return DeliveryBoyOut.model_validate(delivery_service.set_boy_status(db, boy_id, data.is_active))


@router.get("/boys/{boy_id}/summary", response_model=DeliveryBoySummary)
def boy_summary(boy_id: uuid.UUID, db: Session = Depends(get_db)) -> DeliveryBoySummary:
    return delivery_service.boy_summary(db, boy_id)


@router.get("/boys/{boy_id}/orders", response_model=Page[OrderDeliveryOut])
def boy_orders(
    boy_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Page[OrderDeliveryOut]:
    delivery_service.get_boy(db, boy_id)
    items, total = delivery_service.list_unpaid_orders(db, delivery_boy_id=boy_id, page=page, page_size=page_size)
    return Page(items=items, total=total, page=page, page_size=page_size)


@router.get("/settings", response_model=Page[DeliveryFeeSettingOut])
def list_settings(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
) -> Page[DeliveryFeeSettingOut]:
    items, total = delivery_service.list_settings(db, page=page, page_size=page_size, q=q, is_active=is_active)
    return Page(items=items, total=total, page=page, page_size=page_size)


@router.post("/settings", response_model=DeliveryFeeSettingOut, status_code=status.HTTP_201_CREATED)
def create_setting(data: DeliveryFeeSettingWrite, db: Session = Depends(get_db)) -> DeliveryFeeSettingOut:
    return delivery_service.create_setting(db, data)


@router.put("/settings/{setting_id}", response_model=DeliveryFeeSettingOut)
def update_setting(setting_id: uuid.UUID, data: DeliveryFeeSettingUpdate, db: Session = Depends(get_db)) -> DeliveryFeeSettingOut:
    return delivery_service.update_setting(db, setting_id, data)


@router.patch("/settings/{setting_id}/status", response_model=DeliveryFeeSettingOut)
def set_setting_status(
    setting_id: uuid.UUID,
    data: DeliveryFeeSettingStatusUpdate,
    db: Session = Depends(get_db),
) -> DeliveryFeeSettingOut:
    return delivery_service.set_setting_status(db, setting_id, data.is_active)


@router.post("/calculate", response_model=DeliveryCalcOut)
def preview_fee(data: DeliveryCalcIn, db: Session = Depends(get_db)) -> DeliveryCalcOut:
    return delivery_service.preview_fee(db, data)


@router.post("/orders/bulk-mark-paid", response_model=list[OrderDeliveryOut])
def bulk_mark_paid(data: BulkOrderIds, db: Session = Depends(get_db)) -> list[OrderDeliveryOut]:
    return delivery_service.mark_paid(db, data.order_ids)


@router.post("/orders/record-payment", response_model=RecordPaymentOut)
def record_payment(data: RecordPaymentIn, db: Session = Depends(get_db)) -> RecordPaymentOut:
    return delivery_service.record_payment(db, data.order_ids, data.amount)


@router.get("/orders/{delivery_id}", response_model=OrderDeliveryOut)
def get_order(delivery_id: uuid.UUID, db: Session = Depends(get_db)) -> OrderDeliveryOut:
    return delivery_service.get_delivery(db, delivery_id)


@router.put("/orders/{order_id}", response_model=OrderDeliveryOut)
def assign_order(order_id: uuid.UUID, data: OrderDeliveryWrite, db: Session = Depends(get_db)) -> OrderDeliveryOut:
    return delivery_service.assign_delivery(db, order_id, data)


@router.post("/orders/{order_id}/calculate-fee", response_model=OrderDeliveryOut)
def calculate_fee(order_id: uuid.UUID, db: Session = Depends(get_db)) -> OrderDeliveryOut:
    return delivery_service.calculate_for_order(db, order_id)

