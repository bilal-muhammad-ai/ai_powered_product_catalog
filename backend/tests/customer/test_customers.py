import threading
import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.exceptions import CatalogueError
from app.models.customer.customer import Customer
from app.models.customer.ledger import CustomerLedger
from app.models.enums import InventoryTransactionType, ProductStatus
from app.models.inventory import InventoryTransaction, InventoryTransactionItem, StockBalance
from app.models.order.item import OrderItem
from app.models.order.order import Order
from app.models.product import Product
from app.schemas.category import CategoryCreate
from app.schemas.customer.customer import CustomerCreate
from app.schemas.inventory import TransactionItemIn, TransactionWrite
from app.schemas.order.order import OrderItemIn, OrderWrite
from app.schemas.product import ProductWrite
from app.schemas.unit import UnitCreate
from app.services.categories import create_category
from app.services.customer.customer_ledger import add_order_to_ledger, assign_order_customer, receive_ledger_payment, reconcile_order_amount
from app.services.customer.customers import create_customer
from app.services.inventory_transactions import create_transaction
from app.services.order.orders import confirm_order, create_order
from app.services.products import save_product
from app.services.units import create_unit


def _unit(client, name, symbol, unit_type):
    response = client.post("/api/v1/units", json={"name": name, "symbol": symbol, "unit_type": unit_type})
    assert response.status_code == 201, response.text
    return response.json()


def _product(client, unit_id, name, sku):
    category = client.post("/api/v1/categories", json={"name": f"Cat {sku}"}).json()
    response = client.post(
        "/api/v1/products",
        json={
            "category_id": category["id"],
            "name": name,
            "sku": sku,
            "selling_unit_id": unit_id,
            "selling_price": "1100",
            "status": "active",
            "attribute_values": [],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _stock(client, product_id, unit_id, quantity="20"):
    response = client.post(
        "/api/v1/inventory/opening-stock",
        json={
            "transaction_date": "2026-11-19",
            "post": True,
            "items": [{"product_id": product_id, "unit_id": unit_id, "quantity": quantity, "unit_cost": "100"}],
        },
    )
    assert response.status_code == 201, response.text


def _sellable(client):
    suffix = uuid.uuid4().hex[:6]
    bag = _unit(client, "Bag", f"bag-{suffix}", "packaging")
    product = _product(client, bag["id"], "Maple Leaf 50kg", f"CEM-{suffix}")
    _stock(client, product["id"], bag["id"])
    return bag, product


def _customer(client, name="Rehan Traders", **extra):
    payload = {"name": name}
    payload.update(extra)
    response = client.post("/api/v1/customers", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _order(client, product_id, unit_id, price="1100", quantity="2", order_date="2026-11-19"):
    response = client.post(
        "/api/v1/orders",
        json={
            "order_date": order_date,
            "discount_type": "AMOUNT",
            "discount_value": "0",
            "items": [
                {
                    "product_id": product_id,
                    "unit_id": unit_id,
                    "quantity": quantity,
                    "unit_price": price,
                    "discount_type": "AMOUNT",
                    "discount_value": "0",
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _confirm(client, order_id):
    response = client.post(f"/api/v1/orders/{order_id}/confirm")
    assert response.status_code == 200, response.text
    return response.json()


def _assign(client, order_id, customer_id):
    response = client.post(f"/api/v1/orders/{order_id}/customer", json={"customer_id": customer_id})
    assert response.status_code == 200, response.text
    return response.json()


def _ledger(client, customer_id, order_id):
    response = client.post(f"/api/v1/customers/{customer_id}/ledger/orders", json={"order_id": order_id})
    assert response.status_code == 201, response.text
    return response.json()


def _tracked(client, price="1100", quantity="2", order_date="2026-11-19", name="Rehan Traders"):
    bag, product = _sellable(client)
    order = _confirm(client, _order(client, product["id"], bag["id"], price=price, quantity=quantity, order_date=order_date)["id"])
    customer = _customer(client, name)
    _assign(client, order["id"], customer["id"])
    ledger = _ledger(client, customer["id"], order["id"])
    return customer, order, ledger


def test_customer_create_name_only(client):
    created = _customer(client, "  Gul Traders  ")
    assert created["name"] == "Gul Traders"
    assert created["phone"] is None
    assert created["address"] is None
    assert created["is_active"] is True
    assert created["outstanding_balance"] == "0.00"
    rejected = client.put(
        f"/api/v1/customers/{created['id']}",
        json={"name": "Gul Traders", "phone": None, "address": None, "is_active": True, "outstanding_balance": "500.00"},
    )
    assert rejected.status_code == 422


def test_customer_create_with_phone_and_address(client):
    created = _customer(client, "City Cement", phone="03001234567", address="GT Road")
    assert created["phone"] == "03001234567"
    assert created["address"] == "GT Road"
    listed = client.get("/api/v1/customers", params={"q": "03001234567"})
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [created["id"]]


def test_duplicate_customer_names(client):
    first = _customer(client, "Same Name")
    second = _customer(client, "Same Name")
    assert first["id"] != second["id"]
    listed = client.get("/api/v1/customers", params={"q": "Same Name"})
    assert listed.json()["total"] == 2


def test_assign_customer_before_confirmation(client):
    bag, product = _sellable(client)
    order = _order(client, product["id"], bag["id"])
    customer = _customer(client)
    assigned = _assign(client, order["id"], customer["id"])
    assert assigned["status"] == "DRAFT"
    assert assigned["customer_id"] == customer["id"]
    assert assigned["ledger"] is None
    ledger = client.get(f"/api/v1/orders/{order['id']}/ledger")
    assert ledger.status_code == 200
    assert ledger.json() is None
    blocked = client.post(f"/api/v1/customers/{customer['id']}/ledger", json={"order_id": order["id"]})
    assert blocked.status_code == 409


def test_assign_customer_after_confirmation(client):
    bag, product = _sellable(client)
    order = _confirm(client, _order(client, product["id"], bag["id"])["id"])
    customer = _customer(client, "After Confirm")
    assigned = _assign(client, order["id"], customer["id"])
    assert assigned["status"] == "CONFIRMED"
    assert assigned["customer"]["name"] == "After Confirm"
    assert assigned["ledger"] is None
    assert client.get(f"/api/v1/customers/{customer['id']}").json()["outstanding_balance"] == "0.00"
    listed = client.get("/api/v1/orders", params={"q": assigned["order_number"]})
    assert listed.status_code == 200
    match = next(item for item in listed.json()["items"] if item["id"] == order["id"])
    assert match["customer_name"] == "After Confirm"


def test_order_without_customer_is_fully_paid(client):
    bag, product = _sellable(client)
    order = _confirm(client, _order(client, product["id"], bag["id"])["id"])
    ledger = client.get(f"/api/v1/orders/{order['id']}/ledger")
    assert ledger.status_code == 200
    assert ledger.json() is None
    assert order["customer_id"] is None
    listed = client.get("/api/v1/orders", params={"q": order["order_number"]})
    match = next(item for item in listed.json()["items"] if item["id"] == order["id"])
    assert match["customer_name"] is None
    customers = client.get("/api/v1/customers")
    assert customers.json()["outstanding_total"] == "0.00"


def test_create_ledger_for_confirmed_order(client):
    customer, order, ledger = _tracked(client, price="1100", quantity="2")
    assert ledger["order_amount"] == "2200.00"
    assert ledger["amount_paid"] == "0.00"
    assert ledger["remaining_balance"] == "2200.00"
    assert ledger["status"] == "unpaid"
    assert ledger["order_number"] == order["order_number"]
    person = client.get(f"/api/v1/customers/{customer['id']}").json()
    assert person["outstanding_balance"] == "2200.00"


def test_ledger_opens_partially_paid(client):
    bag, product = _sellable(client)
    order = _confirm(client, _order(client, product["id"], bag["id"], price="1100", quantity="2")["id"])
    customer = _customer(client, "Partial Opening")
    _assign(client, order["id"], customer["id"])
    created = client.post(
        f"/api/v1/customers/{customer['id']}/ledger/orders",
        json={"order_id": order["id"], "amount_paid": "700"},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["amount_paid"] == "700.00"
    assert body["remaining_balance"] == "1500.00"
    assert body["status"] == "partially_paid"
    assert client.get(f"/api/v1/customers/{customer['id']}").json()["outstanding_balance"] == "1500.00"
    assert client.get(f"/api/v1/orders/{order['id']}").json()["status"] == "CONFIRMED"
    other = _confirm(client, _order(client, product["id"], bag["id"], price="500", quantity="1", order_date="2026-11-20")["id"])
    _assign(client, other["id"], customer["id"])
    too_much = client.post(
        f"/api/v1/customers/{customer['id']}/ledger",
        json={"order_id": other["id"], "amount_paid": "3000"},
    )
    assert too_much.status_code == 422


def test_fully_paid_ledger_entry_completes_the_order(client):
    bag, product = _sellable(client)
    order = _confirm(client, _order(client, product["id"], bag["id"], price="1100", quantity="2")["id"])
    customer = _customer(client, "Paid Opening")
    _assign(client, order["id"], customer["id"])
    created = client.post(
        f"/api/v1/customers/{customer['id']}/ledger/orders",
        json={"order_id": order["id"], "amount_paid": "2200"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["remaining_balance"] == "0.00"
    assert created.json()["status"] == "paid"
    assert client.get(f"/api/v1/orders/{order['id']}").json()["status"] == "COMPLETED"


def test_prevent_duplicate_ledger(client):
    customer, order, _ledger_row = _tracked(client)
    again = client.post(f"/api/v1/customers/{customer['id']}/ledger/orders", json={"order_id": order["id"]})
    assert again.status_code == 409
    books = client.get(f"/api/v1/customers/{customer['id']}/ledger").json()
    assert len(books["items"]) == 1
    assert books["outstanding_balance"] == "2200.00"


def test_prevent_ledger_for_another_customers_order(client):
    customer, order, _ledger_row = _tracked(client, name="Owner")
    other = _customer(client, "Other")
    rejected = client.post(f"/api/v1/customers/{other['id']}/ledger/orders", json={"order_id": order["id"]})
    assert rejected.status_code == 409
    assert client.get(f"/api/v1/customers/{other['id']}").json()["outstanding_balance"] == "0.00"
    assert client.get(f"/api/v1/customers/{customer['id']}").json()["outstanding_balance"] == "2200.00"


def test_full_payment(client):
    customer, order, ledger = _tracked(client)
    paid = client.post(f"/api/v1/customers/{customer['id']}/ledger/{ledger['id']}/payments", json={"amount": "2200.00"})
    assert paid.status_code == 200, paid.text
    body = paid.json()
    assert body["amount_paid"] == "2200.00"
    assert body["remaining_balance"] == "0.00"
    assert body["status"] == "paid"
    assert client.get(f"/api/v1/customers/{customer['id']}").json()["outstanding_balance"] == "0.00"
    assert client.get(f"/api/v1/orders/{order['id']}").json()["status"] == "COMPLETED"


def test_partial_payment(client):
    customer, order, ledger = _tracked(client)
    paid = client.post(f"/api/v1/customers/{customer['id']}/ledger/{ledger['id']}/payments", json={"amount": "200.00"})
    assert paid.status_code == 200, paid.text
    body = paid.json()
    assert body["amount_paid"] == "200.00"
    assert body["remaining_balance"] == "2000.00"
    assert body["status"] == "partially_paid"
    assert client.get(f"/api/v1/customers/{customer['id']}").json()["outstanding_balance"] == "2000.00"
    assert client.get(f"/api/v1/orders/{order['id']}").json()["status"] == "CONFIRMED"


def test_multiple_payments_against_same_order(client):
    customer, _order, ledger = _tracked(client)
    first = client.post(f"/api/v1/customers/{customer['id']}/ledger/{ledger['id']}/payments", json={"amount": "500"})
    second = client.post(f"/api/v1/customers/{customer['id']}/ledger/{ledger['id']}/payments", json={"amount": "700"})
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    body = second.json()
    assert body["amount_paid"] == "1200.00"
    assert body["remaining_balance"] == "1000.00"
    assert body["status"] == "partially_paid"


def test_payment_exceeding_remaining_balance(client):
    customer, _order, ledger = _tracked(client)
    rejected = client.post(f"/api/v1/customers/{customer['id']}/ledger/{ledger['id']}/payments", json={"amount": "2200.01"})
    assert rejected.status_code == 422
    fresh = client.get(f"/api/v1/customers/{customer['id']}/ledger").json()["items"][0]
    assert fresh["amount_paid"] == "0.00"
    assert fresh["remaining_balance"] == "2200.00"
    assert client.get(f"/api/v1/customers/{customer['id']}").json()["outstanding_balance"] == "2200.00"


def test_fifo_account_payment(client):
    bag, product = _sellable(client)
    customer = _customer(client, "FIFO Yard")
    ledgers = []
    for order_date, price in (("2026-11-01", "15000"), ("2026-11-02", "15000"), ("2026-11-03", "10000")):
        order = _confirm(
            client,
            _order(client, product["id"], bag["id"], price=price, quantity="1", order_date=order_date)["id"],
        )
        _assign(client, order["id"], customer["id"])
        ledgers.append(_ledger(client, customer["id"], order["id"]))
    paid = client.post(f"/api/v1/customers/{customer['id']}/ledger/payments", json={"amount": "20000"})
    assert paid.status_code == 200, paid.text
    assert paid.json()["outstanding_balance"] == "20000.00"
    rows = client.get(f"/api/v1/customers/{customer['id']}/ledger").json()["items"]
    assert [(row["order_date"], row["amount_paid"], row["remaining_balance"], row["status"]) for row in rows] == [
        ("2026-11-01", "15000.00", "0.00", "paid"),
        ("2026-11-02", "5000.00", "10000.00", "partially_paid"),
        ("2026-11-03", "0.00", "10000.00", "unpaid"),
    ]
    assert client.get(f"/api/v1/orders/{rows[0]['order_id']}").json()["status"] == "COMPLETED"
    assert client.get(f"/api/v1/orders/{rows[1]['order_id']}").json()["status"] == "CONFIRMED"
    assert client.get(f"/api/v1/orders/{rows[2]['order_id']}").json()["status"] == "CONFIRMED"
    assert ledgers[0]["order_amount"] == "15000.00"


def test_outstanding_balance_matches_ledger_sum(client):
    customer, _order, ledger = _tracked(client)
    client.post(f"/api/v1/customers/{customer['id']}/ledger/{ledger['id']}/payments", json={"amount": "450.50"})
    person = client.get(f"/api/v1/customers/{customer['id']}").json()
    books = client.get(f"/api/v1/customers/{customer['id']}/ledger").json()
    remaining = sum((Decimal(item["remaining_balance"]) for item in books["items"]), Decimal("0"))
    assert Decimal(person["outstanding_balance"]) == remaining
    assert Decimal(books["outstanding_balance"]) == remaining


def test_payment_against_fully_paid_record(client):
    customer, _order, ledger = _tracked(client)
    first = client.post(f"/api/v1/customers/{customer['id']}/ledger/{ledger['id']}/payments", json={"amount": "2200"})
    assert first.status_code == 200, first.text
    second = client.post(f"/api/v1/customers/{customer['id']}/ledger/{ledger['id']}/payments", json={"amount": "1"})
    assert second.status_code == 409
    account = client.post(f"/api/v1/customers/{customer['id']}/ledger/payments", json={"amount": "1"})
    assert account.status_code == 409


def test_order_amount_change_after_partial_payment(client, db):
    customer, order, _ledger_row = _tracked(client)
    paid = client.post(f"/api/v1/customers/{customer['id']}/ledger/{_ledger_row['id']}/payments", json={"amount": "1000"})
    assert paid.status_code == 200, paid.text
    updated = reconcile_order_amount(db, uuid.UUID(order["id"]), Decimal("1800"))
    assert updated.amount_paid == Decimal("1000.00")
    assert updated.order_amount == Decimal("1800.00")
    assert updated.remaining_balance == Decimal("800.00")
    assert updated.status.value == "partially_paid"
    person = client.get(f"/api/v1/customers/{customer['id']}").json()
    assert person["outstanding_balance"] == "800.00"
    blocked = None
    try:
        reconcile_order_amount(db, uuid.UUID(order["id"]), Decimal("500"))
    except CatalogueError as exc:
        blocked = exc
    assert blocked is not None
    assert blocked.status_code == 409
    assert client.get(f"/api/v1/customers/{customer['id']}").json()["outstanding_balance"] == "800.00"


def test_cancel_with_outstanding_balance(client):
    customer, order, ledger = _tracked(client)
    paid = client.post(f"/api/v1/customers/{customer['id']}/ledger/{ledger['id']}/payments", json={"amount": "500"})
    assert paid.status_code == 200, paid.text
    cancelled = client.post(f"/api/v1/orders/{order['id']}/cancel")
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["completed_at"] is None
    books = client.get(f"/api/v1/customers/{customer['id']}/ledger").json()
    assert len(books["items"]) == 1
    row = books["items"][0]
    assert row["id"] == ledger["id"]
    assert row["amount_paid"] == "500.00"
    assert row["order_amount"] == "500.00"
    assert row["remaining_balance"] == "0.00"
    assert row["status"] == "paid"
    assert books["outstanding_balance"] == "0.00"
    assert client.get(f"/api/v1/customers/{customer['id']}").json()["outstanding_balance"] == "0.00"


def test_concurrent_payments_cannot_over_allocate(engine):
    setup = Session(bind=engine)
    try:
        unit = create_unit(setup, UnitCreate(name="Bag", symbol=f"bag-{uuid.uuid4().hex[:8]}", unit_type="packaging"))
        category = create_category(setup, CategoryCreate(name=f"Yard {uuid.uuid4().hex[:6]}"))
        product = save_product(
            setup,
            ProductWrite(
                category_id=category.id,
                name="Concurrent payment cement",
                sku=f"PAY-{uuid.uuid4().hex[:8]}",
                selling_unit_id=unit.id,
                selling_price=Decimal("1100"),
                status=ProductStatus.active,
            ),
        )
        create_transaction(
            setup,
            TransactionWrite(
                transaction_type=InventoryTransactionType.opening_stock,
                transaction_date=date(2026, 11, 19),
                items=[TransactionItemIn(product_id=product.id, unit_id=unit.id, quantity=Decimal("10"), unit_cost=Decimal("10"))],
                post=True,
            ),
        )
        order = create_order(
            setup,
            OrderWrite(
                order_date=date(2026, 11, 19),
                items=[OrderItemIn(product_id=product.id, unit_id=unit.id, quantity=Decimal("2"), unit_price=Decimal("1100"))],
            ),
        )
        confirm_order(setup, order.id)
        customer = create_customer(setup, CustomerCreate(name="Concurrent payer"))
        assign_order_customer(setup, order.id, customer.id)
        ledger = add_order_to_ledger(setup, customer.id, order.id)
        customer_id = customer.id
        ledger_id = ledger.id
        order_id = order.id
        product_id = product.id
        setup.commit()
    except Exception:
        setup.rollback()
        raise
    finally:
        setup.close()

    errors: list[str] = []

    def worker() -> None:
        local = Session(bind=engine)
        try:
            receive_ledger_payment(local, customer_id, ledger_id, Decimal("2200"))
            local.commit()
        except CatalogueError as exc:
            local.rollback()
            errors.append(exc.message)
        finally:
            local.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    check = Session(bind=engine)
    try:
        row = check.get(CustomerLedger, ledger_id)
        person = check.get(Customer, customer_id)
        assert row is not None and person is not None
        assert row.amount_paid == Decimal("2200.00")
        assert row.remaining_balance == Decimal("0.00")
        assert person.outstanding_balance == Decimal("0.00")
        assert len(errors) == 1
        check.execute(delete(CustomerLedger).where(CustomerLedger.id == ledger_id))
        check.execute(delete(OrderItem).where(OrderItem.order_id == order_id))
        check.execute(delete(Order).where(Order.id == order_id))
        check.execute(delete(Customer).where(Customer.id == customer_id))
        txn_ids = list(check.scalars(select(InventoryTransactionItem.transaction_id).where(InventoryTransactionItem.product_id == product_id)))
        check.execute(delete(InventoryTransactionItem).where(InventoryTransactionItem.product_id == product_id))
        if txn_ids:
            check.execute(delete(InventoryTransaction).where(InventoryTransaction.id.in_(txn_ids)))
        check.execute(delete(StockBalance).where(StockBalance.product_id == product_id))
        check.execute(delete(Product).where(Product.id == product_id))
        check.commit()
    finally:
        check.close()


def test_pending_ledger_report(client):
    unpaid_customer, _unpaid_order, unpaid = _tracked(client, name="Alpha Cement", order_date="2026-11-01")
    partial_customer, _partial_order, partial = _tracked(client, name="Beta Builders", order_date="2026-11-15")
    partial_pay = client.post(
        f"/api/v1/customers/{partial_customer['id']}/ledger/{partial['id']}/payments",
        json={"amount": "700"},
    )
    assert partial_pay.status_code == 200, partial_pay.text
    paid_customer, _paid_order, paid = _tracked(client, name="Gamma Paid", order_date="2026-11-10")
    full = client.post(f"/api/v1/customers/{paid_customer['id']}/ledger/{paid['id']}/payments", json={"amount": "2200"})
    assert full.status_code == 200, full.text

    report = client.get("/api/v1/customers/pending-ledgers")
    assert report.status_code == 200, report.text
    body = report.json()
    ids = [item["id"] for item in body["items"]]
    assert unpaid["id"] in ids
    assert partial["id"] in ids
    assert paid["id"] not in ids
    assert body["remaining_total"] == "3700.00"
    assert body["amount_paid_total"] == "700.00"
    assert body["order_amount_total"] == "4400.00"
    assert sum(Decimal(item["remaining_balance"]) for item in body["items"]) == Decimal(body["remaining_total"])
    assert [item["customer_name"] for item in body["items"]] == ["Alpha Cement", "Beta Builders"]

    by_name = client.get("/api/v1/customers/pending-ledgers", params={"q": "Alpha"})
    assert [item["customer_id"] for item in by_name.json()["items"]] == [unpaid_customer["id"]]
    by_date = client.get("/api/v1/customers/pending-ledgers", params={"date_from": "2026-11-14", "date_to": "2026-11-16"})
    assert [item["id"] for item in by_date.json()["items"]] == [partial["id"]]
    assert by_date.json()["remaining_total"] == "1500.00"
    unpaid_only = client.get("/api/v1/customers/pending-ledgers", params={"status": "unpaid"})
    assert [item["id"] for item in unpaid_only.json()["items"]] == [unpaid["id"]]
