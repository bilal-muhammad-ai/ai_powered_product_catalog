import uuid
from datetime import date
from decimal import Decimal

from app.services.reports.gross_profit import summary


def _unit(client, name, symbol, unit_type):
    response = client.post("/api/v1/units", json={"name": name, "symbol": symbol, "unit_type": unit_type})
    assert response.status_code == 201, response.text
    return response.json()


def _product(client, unit_id, name, sku, **extra):
    category = client.post("/api/v1/categories", json={"name": f"Cat {sku}"}).json()
    payload = {
        "category_id": category["id"],
        "name": name,
        "sku": sku,
        "selling_unit_id": unit_id,
        "selling_price": "1000",
        "status": "active",
        "attribute_values": [],
    }
    payload.update(extra)
    response = client.post("/api/v1/products", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _stock(client, product_id, unit_id, quantity="100"):
    response = client.post(
        "/api/v1/inventory/opening-stock",
        json={
            "transaction_date": "2026-11-19",
            "post": True,
            "items": [{"product_id": product_id, "unit_id": unit_id, "quantity": quantity, "unit_cost": "100"}],
        },
    )
    assert response.status_code == 201, response.text


def _order(client, items, order_date="2026-11-19"):
    response = client.post(
        "/api/v1/orders",
        json={"order_date": order_date, "discount_type": "AMOUNT", "discount_value": "0", "items": items},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _line(product_id, unit_id, quantity="2", price="1000"):
    return {
        "product_id": product_id,
        "unit_id": unit_id,
        "quantity": quantity,
        "unit_price": price,
        "discount_type": "AMOUNT",
        "discount_value": "0",
    }


def _boy(client, name="Imran", active=True):
    created = client.post("/api/v1/delivery/boys", json={"name": name, "phone": "03001234567"})
    assert created.status_code == 201, created.text
    boy = created.json()
    if not active:
        patched = client.patch(f"/api/v1/delivery/boys/{boy['id']}/status", json={"is_active": False})
        assert patched.status_code == 200, patched.text
        return patched.json()
    return boy


def _setting(client, product_id, big="800", small=None):
    payload = {"product_id": product_id, "big_unit_delivery_fee": big, "small_unit_delivery_fee": small}
    response = client.post("/api/v1/delivery/settings", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _assign(client, order_id, boy_id, **extra):
    payload = {"delivery_boy_id": boy_id, "apply_override": False}
    payload.update(extra)
    response = client.put(f"/api/v1/delivery/orders/{order_id}", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def test_big_unit_small_unit_and_missing_configuration(client):
    suffix = uuid.uuid4().hex[:6]
    ton = _unit(client, "Ton", f"ton-{suffix}", "weight")
    bag = _unit(client, "Bag", f"bag-{suffix}", "packaging")
    cement = _product(
        client,
        ton["id"],
        "DG Cement",
        f"DG-{suffix}",
        net_quantity="20",
        net_quantity_unit_id=bag["id"],
        quantity_unit_price="50",
    )
    plain = _product(client, ton["id"], "Plain Cement", f"PL-{suffix}")
    _stock(client, cement["id"], ton["id"])
    _stock(client, plain["id"], ton["id"])
    _setting(client, cement["id"], big="800", small="50")

    preview = client.post(
        "/api/v1/delivery/calculate",
        json={
            "order_items": [
                {"product_id": cement["id"], "quantity": "2", "unit_id": ton["id"]},
                {"product_id": cement["id"], "quantity": "20", "unit_id": bag["id"]},
                {"product_id": plain["id"], "quantity": "1", "unit_id": ton["id"]},
            ]
        },
    )
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["currency"] == "PKR"
    assert body["total_delivery_fee"] == "2600.00"
    assert len(body["excluded_items"]) == 1
    assert body["excluded_items"][0]["reason"] == "No active delivery fee configuration"

    other = _unit(client, "Piece", f"pc-{suffix}", "count")
    mismatch = client.post(
        "/api/v1/delivery/calculate",
        json={"order_items": [{"product_id": cement["id"], "quantity": "4", "unit_id": other["id"]}]},
    )
    assert mismatch.status_code == 200, mismatch.text
    assert mismatch.json()["total_delivery_fee"] == "0.00"
    assert mismatch.json()["excluded_items"][0]["reason"] == "Unit does not match this product's selling unit or quantity unit"

    no_small = client.post(
        "/api/v1/delivery/settings",
        json={"product_id": plain["id"], "big_unit_delivery_fee": "100", "small_unit_delivery_fee": "5"},
    )
    assert no_small.status_code == 422

    saved = _setting(client, plain["id"], big="100")
    assert saved["small_unit_symbol"] is None
    assert saved["small_unit_delivery_fee"] is None
    duplicate = client.post(
        "/api/v1/delivery/settings",
        json={"product_id": plain["id"], "big_unit_delivery_fee": "10"},
    )
    assert duplicate.status_code == 409


def test_order_calculation_override_recalculation_and_history(client):
    suffix = uuid.uuid4().hex[:6]
    ton = _unit(client, "Ton", f"t-{suffix}", "weight")
    bag = _unit(client, "Bag", f"b-{suffix}", "packaging")
    cement = _product(
        client,
        ton["id"],
        "DG Cement",
        f"DG2-{suffix}",
        net_quantity="20",
        net_quantity_unit_id=bag["id"],
        quantity_unit_price="50",
    )
    sand = _product(client, ton["id"], "Sand", f"SD-{suffix}")
    _stock(client, cement["id"], ton["id"], "50")
    _stock(client, sand["id"], ton["id"], "50")
    setting = _setting(client, cement["id"], big="800", small="50")
    _setting(client, sand["id"], big="100")
    order = _order(
        client,
        [
            _line(cement["id"], bag["id"], "20", "50"),
            _line(sand["id"], ton["id"], "5", "1000"),
        ],
    )
    assert order["grand_total"] == "6000.00"
    assert order["payable_total"] == "6000.00"
    boy = _boy(client)
    assigned = _assign(client, order["id"], boy["id"])
    assert assigned["payment_status"] == "UNPAID"
    assert "delivery_status" not in assigned

    first = client.post(f"/api/v1/delivery/orders/{order['id']}/calculate-fee")
    assert first.status_code == 200, first.text
    assert first.json()["calculated_delivery_fee"] == "1500.00"
    assert first.json()["final_delivery_fee"] == "1500.00"
    again = client.post(f"/api/v1/delivery/orders/{order['id']}/calculate-fee")
    assert again.json()["calculated_delivery_fee"] == "1500.00"
    saved = client.get(f"/api/v1/orders/{order['id']}")
    assert saved.json()["grand_total"] == "6000.00"
    assert saved.json()["payable_total"] == "7500.00"

    overridden = client.put(
        f"/api/v1/delivery/orders/{order['id']}",
        json={
            "delivery_boy_id": boy["id"],
            "apply_override": True,
            "final_delivery_fee": "1200",
            "override_reason": "Site is close",
        },
    )
    assert overridden.status_code == 200, overridden.text
    assert overridden.json()["is_fee_overridden"] is True
    assert overridden.json()["calculated_delivery_fee"] == "1500.00"
    assert overridden.json()["final_delivery_fee"] == "1200.00"
    client.put(
        f"/api/v1/delivery/settings/{setting['id']}",
        json={"big_unit_delivery_fee": "900", "small_unit_delivery_fee": "80"},
    )
    unchanged = client.get(f"/api/v1/delivery/orders/{assigned['id']}")
    assert unchanged.json()["calculated_delivery_fee"] == "1500.00"
    assert unchanged.json()["final_delivery_fee"] == "1200.00"
    recalculated = client.post(f"/api/v1/delivery/orders/{order['id']}/calculate-fee")
    assert recalculated.json()["calculated_delivery_fee"] == "2100.00"
    assert recalculated.json()["final_delivery_fee"] == "1200.00"
    assert client.get(f"/api/v1/orders/{order['id']}").json()["payable_total"] == "7200.00"

    inactive = _boy(client, name="Left", active=False)
    rejected = client.put(
        f"/api/v1/delivery/orders/{order['id']}",
        json={"delivery_boy_id": inactive["id"], "apply_override": False},
    )
    assert rejected.status_code == 422


def test_payments_cancellation_and_ledger(client, db):
    suffix = uuid.uuid4().hex[:6]
    ton = _unit(client, "Ton", f"tn-{suffix}", "weight")
    older_product = _product(client, ton["id"], "Older", f"OLD-{suffix}")
    newer_product = _product(client, ton["id"], "Newer", f"NEW-{suffix}")
    _stock(client, older_product["id"], ton["id"])
    _stock(client, newer_product["id"], ton["id"])
    _setting(client, older_product["id"], big="100")
    _setting(client, newer_product["id"], big="100")
    boy = _boy(client, name=f"Saeed {suffix}")
    older = _order(client, [_line(older_product["id"], ton["id"], "4")], "2026-11-01")
    newer = _order(client, [_line(newer_product["id"], ton["id"], "6")], "2026-11-20")
    _assign(client, older["id"], boy["id"])
    _assign(client, newer["id"], boy["id"])
    assert client.post(f"/api/v1/delivery/orders/{older['id']}/calculate-fee").json()["final_delivery_fee"] == "400.00"
    assert client.post(f"/api/v1/delivery/orders/{newer['id']}/calculate-fee").json()["final_delivery_fee"] == "600.00"
    hidden = client.get(f"/api/v1/delivery/boys/{boy['id']}/orders")
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["items"] == []
    assert client.get(f"/api/v1/delivery/boys/{boy['id']}/summary").json() == {"unpaid_orders": 0, "remaining_total": "0.00"}
    assert client.post(f"/api/v1/orders/{older['id']}/confirm").status_code == 200
    assert client.post(f"/api/v1/orders/{newer['id']}/confirm").status_code == 200

    partial = client.post(
        "/api/v1/delivery/orders/record-payment",
        json={"order_ids": [newer["id"], older["id"]], "amount": "700"},
    )
    assert partial.status_code == 200, partial.text
    applied = {row["order_id"]: row for row in partial.json()["allocations"]}
    assert applied[older["id"]]["applied"] == "400.00"
    assert applied[older["id"]]["payment_status"] == "PAID"
    assert applied[newer["id"]]["applied"] == "300.00"
    assert applied[newer["id"]]["payment_status"] == "PARTIALLY_PAID"
    assert applied[newer["id"]]["outstanding_amount"] == "300.00"
    boy_orders = client.get(f"/api/v1/delivery/boys/{boy['id']}/orders")
    assert boy_orders.status_code == 200, boy_orders.text
    assert [row["order_id"] for row in boy_orders.json()["items"]] == [newer["id"]]
    boy_summary = client.get(f"/api/v1/delivery/boys/{boy['id']}/summary").json()
    assert boy_summary == {"unpaid_orders": 1, "remaining_total": "300.00"}
    listed = client.get("/api/v1/delivery/boys", params={"q": f"Saeed {suffix}"})
    assert listed.status_code == 200, listed.text
    match = next(row for row in listed.json()["items"] if row["id"] == boy["id"])
    assert match["unpaid_orders"] == 1
    assert match["remaining_total"] == "300.00"
    assert client.get("/api/v1/delivery/dashboard/summary").status_code == 404
    assert client.get("/api/v1/delivery/orders").status_code == 404

    too_much = client.post(
        "/api/v1/delivery/orders/record-payment",
        json={"order_ids": [newer["id"]], "amount": "301"},
    )
    assert too_much.status_code == 422

    marked = client.post("/api/v1/delivery/orders/bulk-mark-paid", json={"order_ids": [newer["id"], older["id"]]})
    assert marked.status_code == 200, marked.text
    assert all(row["payment_status"] == "PAID" for row in marked.json())

    customer = client.post("/api/v1/customers", json={"name": f"Ledger {suffix}"}).json()
    billed = _order(client, [_line(older_product["id"], ton["id"], "1")], "2026-11-21")
    client.post(f"/api/v1/orders/{billed['id']}/confirm")
    client.post(f"/api/v1/orders/{billed['id']}/customer", json={"customer_id": customer["id"]})
    _assign(client, billed["id"], boy["id"])
    client.post(f"/api/v1/delivery/orders/{billed['id']}/calculate-fee")
    ledger = client.post(f"/api/v1/customers/{customer['id']}/ledger", json={"order_id": billed["id"], "amount_paid": "0"})
    assert ledger.status_code == 201, ledger.text
    assert ledger.json()["order_amount"] == "1100.00"
    visible = client.get(f"/api/v1/delivery/boys/{boy['id']}/orders")
    assert [row["order_id"] for row in visible.json()["items"]] == [billed["id"]]
    assert client.get(f"/api/v1/delivery/boys/{boy['id']}/summary").json()["remaining_total"] == "100.00"
    assert client.get(f"/api/v1/orders/{billed['id']}").json()["grand_total"] == "1000.00"
    assert client.get(f"/api/v1/orders/{billed['id']}").json()["payable_total"] == "1100.00"
    assert client.patch(f"/api/v1/delivery/orders/{billed['id']}/status", json={"delivery_status": "CANCELLED"}).status_code == 404

    paid_order = _order(client, [_line(newer_product["id"], ton["id"], "1")], "2026-11-22")
    client.post(f"/api/v1/orders/{paid_order['id']}/confirm")
    client.post(f"/api/v1/orders/{paid_order['id']}/customer", json={"customer_id": customer["id"]})
    _assign(client, paid_order["id"], boy["id"])
    client.post(f"/api/v1/delivery/orders/{paid_order['id']}/calculate-fee")
    paid_ledger = client.post(
        f"/api/v1/customers/{customer['id']}/ledger",
        json={"order_id": paid_order["id"], "amount_paid": "1100"},
    )
    assert paid_ledger.status_code == 201, paid_ledger.text
    report = summary(db, date(2026, 11, 1), date(2026, 11, 30))
    assert report.profitability.net_sales == Decimal("1000.00") + Decimal("1000.00") + Decimal("4000.00") + Decimal("6000.00")
