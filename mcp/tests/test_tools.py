import json

import httpx
import pytest
from mcp.server.mcpserver.exceptions import ToolError

from rehan_mcp.client import ApiClient
from rehan_mcp.server import (
    DraftItem,
    assign_customer,
    confirm_order,
    create_order,
    get_order,
    search_catalog,
    search_customers,
    set_client,
)

ORDER = {
    "id": "order-1",
    "order_number": "SO-1001",
    "status": "DRAFT",
    "order_date": "2026-12-05",
    "notes": "Site delivery",
    "grand_total": "30000.00",
    "customer_id": None,
    "customer": None,
    "items": [
        {
            "product_id": "prod-1",
            "product_name_snapshot": "OPC Cement",
            "unit_id": "unit-1",
            "unit_name_snapshot": "bag",
            "quantity": "20",
            "unit_price": "1500.00",
            "total": "30000.00",
        }
    ],
}


@pytest.fixture
def api():
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        path = request.url.path
        if request.method == "GET" and path == "/api/v1/orders/catalog":
            return httpx.Response(
                200,
                json=[
                    {
                        "product_id": "prod-1",
                        "name": "OPC Cement",
                        "sku": "OPC-50",
                        "category_id": "cat-1",
                        "category_name": "Cement",
                        "unit_id": "unit-1",
                        "unit_symbol": "bag",
                        "selling_price": "1500.00",
                        "quantity_on_hand": "40",
                        "quantity_unit_id": None,
                        "quantity_unit_symbol": None,
                        "quantity_unit_price": "0",
                        "net_quantity": None,
                    }
                ],
            )
        if request.method == "GET" and path == "/api/v1/customers":
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "cust-1",
                            "name": "Ahmad",
                            "phone": "03001234567",
                            "address": "Site 4",
                            "is_active": True,
                            "outstanding_balance": "500.00",
                            "created_at": "2026-12-01T00:00:00",
                            "updated_at": "2026-12-01T00:00:00",
                        }
                    ],
                    "total": 1,
                    "page": 1,
                    "page_size": 20,
                    "outstanding_total": "500.00",
                },
            )
        if request.method == "POST" and path == "/api/v1/orders":
            return httpx.Response(201, json=ORDER)
        if request.method == "GET" and path == "/api/v1/orders/order-1":
            return httpx.Response(200, json=ORDER)
        if request.method == "POST" and path == "/api/v1/orders/order-1/customer":
            assigned = {**ORDER, "customer_id": "cust-1", "customer": {"name": "Ahmad"}}
            return httpx.Response(200, json=assigned)
        if request.method == "POST" and path == "/api/v1/orders/order-1/confirm":
            if request.url.params.get("fail") == "1":
                return httpx.Response(409, json={"detail": "Only a draft order can be confirmed"})
            confirmed = {**ORDER, "status": "CONFIRMED"}
            return httpx.Response(200, json=confirmed)
        return httpx.Response(404, json={"detail": "not found"})

    http = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://api.test/api/v1")
    set_client(ApiClient(base_url="http://api.test/api/v1", http=http))
    yield calls
    set_client(None)
    http.close()


def test_search_catalog_returns_order_fields(api):
    hits = search_catalog("opc")

    assert hits == [
        {
            "product_id": "prod-1",
            "name": "OPC Cement",
            "sku": "OPC-50",
            "unit_id": "unit-1",
            "unit_symbol": "bag",
            "selling_price": "1500.00",
            "quantity_on_hand": "40",
        }
    ]
    assert api[0].url.params["q"] == "opc"


def test_search_customers_returns_active_matches(api):
    hits = search_customers("ahmad")

    assert hits == [
        {
            "id": "cust-1",
            "name": "Ahmad",
            "phone": "03001234567",
            "address": "Site 4",
            "outstanding_balance": "500.00",
        }
    ]
    params = api[0].url.params
    assert params["q"] == "ahmad"
    assert params["is_active"] == "true"
    assert params["include_inactive"] == "false"


def test_create_order_posts_draft_payload(api):
    summary = create_order(
        order_date="2026-12-05",
        notes="  Site delivery  ",
        items=[
            DraftItem(
                product_id="prod-1",
                unit_id="unit-1",
                quantity="20",
                unit_price="1500.00",
            )
        ],
    )

    body = json.loads(api[0].content)
    assert body == {
        "order_date": "2026-12-05",
        "notes": "Site delivery",
        "discount_type": "AMOUNT",
        "discount_value": "0",
        "items": [
            {
                "product_id": "prod-1",
                "unit_id": "unit-1",
                "quantity": "20",
                "unit_price": "1500.00",
                "discount_type": "AMOUNT",
                "discount_value": "0",
            }
        ],
    }
    assert summary["order_number"] == "SO-1001"
    assert summary["status"] == "DRAFT"
    assert summary["grand_total"] == "30000.00"
    assert summary["items"][0]["product_name"] == "OPC Cement"


def test_get_order_reads_the_draft(api):
    summary = get_order("order-1")

    assert api[0].method == "GET"
    assert api[0].url.path == "/api/v1/orders/order-1"
    assert summary["id"] == "order-1"


def test_assign_customer_posts_customer_id(api):
    summary = assign_customer("order-1", "cust-1")

    assert json.loads(api[0].content) == {"customer_id": "cust-1"}
    assert summary["customer_id"] == "cust-1"
    assert summary["customer_name"] == "Ahmad"


def test_confirm_order_posts_confirm(api):
    summary = confirm_order("order-1")

    assert api[0].method == "POST"
    assert api[0].url.path == "/api/v1/orders/order-1/confirm"
    assert summary["status"] == "CONFIRMED"


def test_confirm_conflict_is_a_tool_error(api):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, text='{"detail":"Only a draft order can be confirmed"}')

    http = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://api.test/api/v1")
    set_client(ApiClient(base_url="http://api.test/api/v1", http=http))

    with pytest.raises(ToolError, match="409") as caught:
        confirm_order("order-1")

    assert "Only a draft order can be confirmed" in str(caught.value)
    http.close()
