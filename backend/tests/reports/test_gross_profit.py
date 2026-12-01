import uuid
from decimal import Decimal

RANGE = {"date_from": "2026-11-01", "date_to": "2026-11-30"}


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


def _stock(client, product_id, unit_id, quantity="20", unit_cost="100"):
    response = client.post(
        "/api/v1/inventory/opening-stock",
        json={
            "transaction_date": "2026-11-01",
            "post": True,
            "items": [{"product_id": product_id, "unit_id": unit_id, "quantity": quantity, "unit_cost": unit_cost}],
        },
    )
    assert response.status_code == 201, response.text


def _sellable(client):
    suffix = uuid.uuid4().hex[:6]
    bag = _unit(client, "Bag", f"bag-{suffix}", "packaging")
    product = _product(client, bag["id"], "Maple Leaf 50kg", f"CEM-{suffix}")
    _stock(client, product["id"], bag["id"])
    return bag, product


def _customer(client, name="Rehan Traders"):
    response = client.post("/api/v1/customers", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def _order(client, product_id, unit_id, *, price="1100", quantity="2", order_date="2026-11-19", item_discount="0", order_discount="0"):
    response = client.post(
        "/api/v1/orders",
        json={
            "order_date": order_date,
            "discount_type": "AMOUNT",
            "discount_value": order_discount,
            "items": [
                {
                    "product_id": product_id,
                    "unit_id": unit_id,
                    "quantity": quantity,
                    "unit_price": price,
                    "discount_type": "AMOUNT",
                    "discount_value": item_discount,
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


def _tracked(client, *, price="1100", quantity="2", order_date="2026-11-19", name="Rehan Traders", item_discount="0", order_discount="0", paid="0"):
    bag, product = _sellable(client)
    order = _confirm(
        client,
        _order(
            client,
            product["id"],
            bag["id"],
            price=price,
            quantity=quantity,
            order_date=order_date,
            item_discount=item_discount,
            order_discount=order_discount,
        )["id"],
    )
    customer = _customer(client, name)
    assigned = client.post(f"/api/v1/orders/{order['id']}/customer", json={"customer_id": customer["id"]})
    assert assigned.status_code == 200, assigned.text
    ledger = client.post(
        f"/api/v1/customers/{customer['id']}/ledger/orders",
        json={"order_id": order["id"], "amount_paid": paid},
    )
    assert ledger.status_code == 201, ledger.text
    return customer, order, ledger.json(), bag, product


def _pay(client, customer_id, ledger_id, amount):
    response = client.post(
        f"/api/v1/customers/{customer_id}/ledger/{ledger_id}/payments",
        json={"amount": amount},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _summary(client, start="2026-11-01", end="2026-11-30"):
    response = client.get("/api/v1/reports/gross-profit/summary", params={"date_from": start, "date_to": end})
    assert response.status_code == 200, response.text
    return response.json()


def _orders(client, start="2026-11-01", end="2026-11-30", **params):
    query = {"date_from": start, "date_to": end, "page_size": 100}
    query.update(params)
    response = client.get("/api/v1/reports/gross-profit/orders", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def _details(client, view, start="2026-11-01", end="2026-11-30", **params):
    query = {"date_from": start, "date_to": end, "view": view, "page_size": 100}
    query.update(params)
    response = client.get("/api/v1/reports/gross-profit/ledger-details", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_fully_paid_order_has_no_credit_and_keeps_profit(client):
    customer, order, ledger, _bag, _product = _tracked(client)
    before = _summary(client)
    paid = _pay(client, customer["id"], ledger["id"], "2200")
    assert paid["remaining_balance"] == "0.00"
    body = _summary(client)
    assert body["profitability"] == before["profitability"]
    assert body["profitability"]["gross_sales"] == "2200.00"
    assert body["profitability"]["net_sales"] == "2200.00"
    assert body["profitability"]["cogs"] == "200.00"
    assert body["profitability"]["gross_profit"] == "2000.00"
    assert body["profitability"]["gross_profit_margin"] == "90.91"
    assert body["ledger"] == {
        "total_credit_sales": "0.00",
        "ledger_payments_received": "2200.00",
        "outstanding_ledger": "0.00",
    }
    assert _details(client, "credit")["items"] == []
    payments = _details(client, "payments")
    assert payments["total"] == 1
    assert payments["amount_total"] == "2200.00"
    assert payments["items"][0]["order_id"] == order["id"]


def test_fully_unpaid_order(client):
    _customer_row, order, ledger, _bag, _product = _tracked(client)
    body = _summary(client)
    assert body["ledger"]["total_credit_sales"] == "2200.00"
    assert body["ledger"]["ledger_payments_received"] == "0.00"
    assert body["ledger"]["outstanding_ledger"] == "2200.00"
    credit = _details(client, "credit")
    assert credit["amount_total"] == "2200.00"
    assert credit["items"][0]["order_number"] == order["order_number"]
    assert credit["items"][0]["outstanding_amount"] == ledger["remaining_balance"]
    assert _details(client, "payments")["items"] == []


def test_partial_payment_is_counted_once(client):
    customer, order, ledger, _bag, _product = _tracked(client, paid="500")
    body = _summary(client)
    assert body["ledger"]["total_credit_sales"] == "1700.00"
    assert body["ledger"]["ledger_payments_received"] == "500.00"
    assert body["ledger"]["outstanding_ledger"] == "1700.00"
    assert body["profitability"]["gross_profit"] == "2000.00"
    credit = _details(client, "credit")
    payments = _details(client, "payments")
    outstanding = _details(client, "outstanding")
    assert credit["total"] == 1
    assert payments["total"] == 1
    assert outstanding["total"] == 1
    assert credit["items"][0]["order_id"] == order["id"]
    assert credit["amount_total"] == body["ledger"]["total_credit_sales"]
    assert payments["amount_total"] == body["ledger"]["ledger_payments_received"]
    assert outstanding["amount_total"] == body["ledger"]["outstanding_ledger"]
    assert ledger["amount_paid"] == "500.00"


def test_several_payments_collapse_to_the_ledger_total(client):
    customer, _order, ledger, _bag, _product = _tracked(client)
    _pay(client, customer["id"], ledger["id"], "400")
    second = _pay(client, customer["id"], ledger["id"], "600")
    assert second["amount_paid"] == "1000.00"
    body = _summary(client)
    payments = _details(client, "payments")
    assert body["ledger"]["ledger_payments_received"] == "1000.00"
    assert body["ledger"]["total_credit_sales"] == "1200.00"
    assert payments["total"] == 1
    assert payments["items"][0]["amount_paid"] == "1000.00"
    assert body["profitability"]["gross_profit"] == "2000.00"


def test_later_payment_stays_on_the_order_date(client):
    customer, _november_order, ledger, bag, product = _tracked(client, order_date="2026-11-25", name="November Yard")
    _pay(client, customer["id"], ledger["id"], "500")
    november = _summary(client, "2026-11-25", "2026-11-30")
    assert november["profitability"]["gross_profit"] == "2000.00"
    assert november["ledger"]["total_credit_sales"] == "1700.00"
    assert november["ledger"]["ledger_payments_received"] == "500.00"
    assert november["ledger"]["outstanding_ledger"] == "1700.00"

    _pay(client, customer["id"], ledger["id"], "1000")
    december_order = _confirm(client, _order(client, product["id"], bag["id"], order_date="2026-12-01")["id"])
    december_customer = _customer(client, "December Yard")
    client.post(f"/api/v1/orders/{december_order['id']}/customer", json={"customer_id": december_customer["id"]})
    client.post(
        f"/api/v1/customers/{december_customer['id']}/ledger/orders",
        json={"order_id": december_order["id"]},
    )

    rewritten = _summary(client, "2026-11-25", "2026-11-30")
    assert rewritten["profitability"]["gross_profit"] == "2000.00"
    assert rewritten["ledger"]["total_credit_sales"] == "700.00"
    assert rewritten["ledger"]["ledger_payments_received"] == "1500.00"
    assert rewritten["ledger"]["outstanding_ledger"] == "700.00"

    december = _summary(client, "2026-12-01", "2026-12-01")
    assert december["profitability"]["gross_profit"] == "2000.00"
    assert december["ledger"]["total_credit_sales"] == "2200.00"
    assert december["ledger"]["ledger_payments_received"] == "0.00"
    assert december["ledger"]["outstanding_ledger"] == "2200.00"
    december_payments = _details(client, "payments", "2026-12-01", "2026-12-01")
    assert december_payments["items"] == []
    november_payments = _details(client, "payments", "2026-11-25", "2026-11-30")
    assert [row["amount_paid"] for row in november_payments["items"]] == ["1500.00"]


def test_outstanding_stays_inside_the_selected_range(client):
    _tracked(client, order_date="2026-11-20", name="Earlier Yard")
    _tracked(client, order_date="2026-12-02", name="Later Yard")
    november = _summary(client, "2026-11-01", "2026-11-30")
    december = _summary(client, "2026-12-01", "2026-12-31")
    assert november["ledger"]["outstanding_ledger"] == "2200.00"
    assert december["ledger"]["total_credit_sales"] == "2200.00"
    assert december["ledger"]["outstanding_ledger"] == "2200.00"
    assert november["ledger"]["total_credit_sales"] == "2200.00"
    assert november["profitability"]["gross_profit"] == "2000.00"
    assert december["profitability"]["gross_profit"] == "2000.00"


def test_item_and_order_discounts_stay_on_the_order(client):
    _customer_row, order, ledger, _bag, _product = _tracked(client, item_discount="200", order_discount="100")
    body = _summary(client)
    assert body["profitability"]["gross_sales"] == "2200.00"
    assert body["profitability"]["item_discounts"] == "200.00"
    assert body["profitability"]["order_discounts"] == "100.00"
    assert body["profitability"]["net_sales"] == "1900.00"
    assert body["profitability"]["cogs"] == "200.00"
    assert body["profitability"]["gross_profit"] == "1700.00"
    assert body["profitability"]["gross_profit_margin"] == "89.47"
    assert body["ledger"]["total_credit_sales"] == "1900.00"
    assert ledger["order_amount"] == "1900.00"
    detail = client.get(f"/api/v1/reports/gross-profit/orders/{order['id']}")
    assert detail.status_code == 200, detail.text
    payload = detail.json()
    assert payload["order_discounts"] == "100.00"
    assert payload["lines"][0]["discount_amount"] == "200.00"
    assert payload["lines"][0]["total"] == "2000.00"
    assert payload["gross_profit"] == "1700.00"
    assert payload["ledger"]["outstanding_amount"] == "1900.00"
    assert payload["cost_lines"][0]["total_cost"] == "200.00"


def test_payment_does_not_change_gross_profit(client):
    customer, _order, ledger, _bag, _product = _tracked(client)
    before = _summary(client)["profitability"]
    _pay(client, customer["id"], ledger["id"], "700")
    after = _summary(client)["profitability"]
    assert after == before
    assert after["gross_profit"] == "2000.00"
    assert _summary(client)["ledger"]["total_credit_sales"] == "1500.00"


def test_zero_credit_sales_when_every_ledger_order_is_paid(client):
    bag, product = _sellable(client)
    cash = _confirm(client, _order(client, product["id"], bag["id"], order_date="2026-11-10")["id"])
    _paid_customer, paid_order, _paid_ledger, _paid_bag, _paid_product = _tracked(client, order_date="2026-11-11", paid="2200")
    body = _summary(client)
    assert body["ledger"]["total_credit_sales"] == "0.00"
    assert body["profitability"]["gross_profit"] == "4000.00"
    orders = _orders(client)
    assert orders["total"] == 2
    assert {row["id"] for row in orders["items"]} == {cash["id"], paid_order["id"]}
    assert sum(Decimal(row["gross_profit"]) for row in orders["items"]) == Decimal(body["profitability"]["gross_profit"])


def test_cancelled_order_leaves_profit_and_keeps_collected_cash(client):
    customer, order, ledger, _bag, _product = _tracked(client, paid="500")
    cancelled = client.post(f"/api/v1/orders/{order['id']}/cancel")
    assert cancelled.status_code == 200, cancelled.text
    body = _summary(client)
    assert body["profitability"]["gross_profit"] == "0.00"
    assert body["profitability"]["net_sales"] == "0.00"
    assert body["profitability"]["cogs"] == "0.00"
    assert body["ledger"]["total_credit_sales"] == "0.00"
    assert body["ledger"]["outstanding_ledger"] == "0.00"
    assert body["ledger"]["ledger_payments_received"] == "500.00"
    assert _details(client, "credit")["items"] == []
    assert _details(client, "outstanding")["items"] == []
    payments = _details(client, "payments")
    assert payments["items"][0]["customer_id"] == customer["id"]
    assert payments["items"][0]["amount_paid"] == "500.00"
    assert payments["items"][0]["outstanding_amount"] == "0.00"


def test_cogs_keeps_the_cost_from_confirmation(client):
    customer, order, _ledger, bag, product = _tracked(client)
    receipt = client.post(
        "/api/v1/inventory/receipts",
        json={
            "transaction_date": "2026-11-20",
            "post": True,
            "items": [{"product_id": product["id"], "unit_id": bag["id"], "quantity": "10", "unit_cost": "500"}],
        },
    )
    assert receipt.status_code == 201, receipt.text
    body = _summary(client)
    assert body["profitability"]["cogs"] == "200.00"
    assert body["profitability"]["gross_profit"] == "2000.00"
    listed = _orders(client)
    assert listed["items"][0]["id"] == order["id"]
    assert listed["items"][0]["cogs"] == "200.00"
    assert customer["id"]


def test_draft_orders_are_excluded_and_completed_orders_stay(client):
    bag, product = _sellable(client)
    draft = _order(client, product["id"], bag["id"], order_date="2026-11-12")
    confirmed = _confirm(client, _order(client, product["id"], bag["id"], order_date="2026-11-13")["id"])
    completed = client.post(f"/api/v1/orders/{confirmed['id']}/complete")
    assert completed.status_code == 200, completed.text
    body = _summary(client)
    assert body["profitability"]["gross_profit"] == "2000.00"
    listed = _orders(client)
    assert [row["id"] for row in listed["items"]] == [confirmed["id"]]
    assert draft["id"] not in [row["id"] for row in listed["items"]]
    assert body["ledger"]["outstanding_ledger"] == "0.00"


def test_orders_search_sort_and_paging(client):
    bag, product = _sellable(client)
    first = _confirm(client, _order(client, product["id"], bag["id"], order_date="2026-11-05")["id"])
    second = _confirm(client, _order(client, product["id"], bag["id"], order_date="2026-11-18")["id"])
    found = _orders(client, q=second["order_number"])
    assert [row["id"] for row in found["items"]] == [second["id"]]
    desc = _orders(client, sort="order_date", direction="desc")
    assert [row["id"] for row in desc["items"]] == [second["id"], first["id"]]
    page = _orders(client, page=1, page_size=1, sort="order_date", direction="asc")
    assert page["total"] == 2
    assert [row["id"] for row in page["items"]] == [first["id"]]


def test_ledger_search_customer_filter_and_sort(client):
    first_customer, first_order, _first_ledger, _bag, _product = _tracked(client, order_date="2026-11-08", name="Alpha Cement")
    second_customer, second_order, _second_ledger, _bag2, _product2 = _tracked(client, order_date="2026-11-21", name="Zulu Cement")
    by_name = _details(client, "credit", q="Alpha")
    assert [row["order_id"] for row in by_name["items"]] == [first_order["id"]]
    by_number = _details(client, "credit", q=second_order["order_number"])
    assert [row["order_id"] for row in by_number["items"]] == [second_order["id"]]
    by_customer = _details(client, "outstanding", customer_id=second_customer["id"], start="2026-11-01", end="2026-11-30")
    assert [row["customer_id"] for row in by_customer["items"]] == [second_customer["id"]]
    assert by_customer["amount_total"] == "2200.00"
    sorted_rows = _details(client, "credit", sort="customer", direction="desc")
    assert [row["customer_name"] for row in sorted_rows["items"]] == ["Zulu Cement", "Alpha Cement"]
    assert first_customer["id"] == by_name["items"][0]["customer_id"]


def test_summary_reconciles_with_ledger_rows(client):
    _tracked(client, order_date="2026-11-04", name="One Yard", paid="200")
    _tracked(client, order_date="2026-11-16", name="Two Yard", paid="700")
    body = _summary(client)
    credit = _details(client, "credit")
    payments = _details(client, "payments")
    outstanding = _details(client, "outstanding", end="2026-11-30")
    assert sum(Decimal(row["outstanding_amount"]) for row in credit["items"]) == Decimal(body["ledger"]["total_credit_sales"])
    assert sum(Decimal(row["amount_paid"]) for row in payments["items"]) == Decimal(body["ledger"]["ledger_payments_received"])
    assert sum(Decimal(row["outstanding_amount"]) for row in outstanding["items"]) == Decimal(body["ledger"]["outstanding_ledger"])
    assert credit["amount_total"] == body["ledger"]["total_credit_sales"]
    assert payments["amount_total"] == body["ledger"]["ledger_payments_received"]
    assert outstanding["amount_total"] == body["ledger"]["outstanding_ledger"]
    orders = _orders(client)
    assert sum(Decimal(row["net_sales"]) for row in orders["items"]) == Decimal(body["profitability"]["net_sales"])
    assert sum(Decimal(row["cogs"]) for row in orders["items"]) == Decimal(body["profitability"]["cogs"])
    assert sum(Decimal(row["gross_profit"]) for row in orders["items"]) == Decimal(body["profitability"]["gross_profit"])


def test_reversed_date_range_is_rejected(client):
    response = client.get("/api/v1/reports/gross-profit/summary", params={"date_from": "2026-11-30", "date_to": "2026-11-01"})
    assert response.status_code == 422
    missing = client.get(f"/api/v1/reports/gross-profit/orders/{uuid.uuid4()}")
    assert missing.status_code == 404
