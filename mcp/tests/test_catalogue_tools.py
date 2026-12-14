import json

import httpx
import pytest

from rehan_mcp.client import ApiClient
from rehan_mcp.server import (
    create_customer,
    create_product,
    inventory_summary,
    list_categories,
    list_units,
    low_stock,
    out_of_stock,
    product_stock,
    set_client,
)

BALANCE = {
    "product_id": "prod-1",
    "product_name": "OPC Cement",
    "sku": "OPC-50",
    "category_id": "cat-1",
    "category_name": "Cement",
    "brand": None,
    "quantity_on_hand": "4",
    "unit_id": "unit-1",
    "unit_symbol": "bag",
    "average_cost": "900",
    "inventory_value": "3600",
    "minimum_stock_level": "10",
    "stock_status": "low_stock",
}


@pytest.fixture
def api():
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        path = request.url.path
        if request.method == "POST" and path == "/api/v1/customers":
            body = json.loads(request.content)
            return httpx.Response(
                201,
                json={
                    "id": "cust-2",
                    "name": body["name"],
                    "phone": body.get("phone"),
                    "address": body.get("address"),
                    "is_active": True,
                    "outstanding_balance": "0",
                },
            )
        if request.method == "GET" and path == "/api/v1/categories":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "cat-1",
                        "parent_id": None,
                        "name": "Cement",
                        "path": "Cement",
                        "is_active": True,
                        "children": [
                            {
                                "id": "cat-2",
                                "parent_id": "cat-1",
                                "name": "OPC",
                                "path": "Cement / OPC",
                                "is_active": True,
                                "children": [],
                            }
                        ],
                    }
                ],
            )
        if request.method == "GET" and path == "/api/v1/units":
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "unit-1",
                            "name": "Bag",
                            "symbol": "bag",
                            "unit_type": "selling",
                            "is_active": True,
                        }
                    ],
                    "total": 1,
                    "page": 1,
                    "page_size": 100,
                },
            )
        if request.method == "POST" and path == "/api/v1/products":
            body = json.loads(request.content)
            return httpx.Response(
                201,
                json={
                    "id": "prod-9",
                    "name": body["name"],
                    "sku": body.get("sku"),
                    "category_id": body["category_id"],
                    "category_name": "Cement",
                    "selling_unit_id": body["selling_unit_id"],
                    "selling_price": body["selling_price"],
                    "status": body["status"],
                },
            )
        if request.method == "GET" and path == "/api/v1/inventory/summary":
            return httpx.Response(
                200,
                json={
                    "product_count": 2,
                    "total_quantity": "4",
                    "total_value": "3600",
                    "low_stock_count": 1,
                    "out_of_stock_count": 1,
                    "recent_transactions": [],
                    "low_stock": [BALANCE],
                    "out_of_stock": [{**BALANCE, "quantity_on_hand": "0", "stock_status": "out_of_stock"}],
                    "value_by_category": [],
                    "movement_counts": [],
                },
            )
        if request.method == "GET" and path == "/api/v1/inventory":
            status = request.url.params["status"]
            row = {**BALANCE, "stock_status": status}
            return httpx.Response(200, json={"items": [row], "total": 1, "page": 1, "page_size": 50})
        if request.method == "GET" and path == "/api/v1/inventory/prod-1":
            return httpx.Response(200, json=BALANCE)
        return httpx.Response(404, json={"detail": "not found"})

    http = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://api.test/api/v1")
    set_client(ApiClient(base_url="http://api.test/api/v1", http=http))
    yield calls
    set_client(None)
    http.close()


def test_create_customer_posts_name_phone_and_address(api):
    customer = create_customer("  Ahmad  ", phone=" 03001234567 ", address=" Site 4 ")

    assert json.loads(api[0].content) == {
        "name": "Ahmad",
        "phone": "03001234567",
        "address": "Site 4",
    }
    assert customer["id"] == "cust-2"
    assert customer["outstanding_balance"] == "0"


def test_list_categories_flattens_the_tree(api):
    categories = list_categories()

    assert categories == [
        {"id": "cat-1", "name": "Cement", "parent_id": None, "path": "Cement", "is_active": True},
        {"id": "cat-2", "name": "OPC", "parent_id": "cat-1", "path": "Cement / OPC", "is_active": True},
    ]


def test_list_units_returns_id_name_and_symbol(api):
    units = list_units()

    assert units == [{"id": "unit-1", "name": "Bag", "symbol": "bag", "unit_type": "selling"}]
    assert api[0].url.params["page_size"] == "100"


def test_create_product_posts_active_product(api):
    product = create_product(
        name=" OPC Cement ",
        category_id="cat-1",
        selling_unit_id="unit-1",
        selling_price="1500",
        sku=" OPC-50 ",
    )

    assert json.loads(api[0].content) == {
        "name": "OPC Cement",
        "category_id": "cat-1",
        "selling_unit_id": "unit-1",
        "selling_price": "1500",
        "status": "active",
        "sku": "OPC-50",
    }
    assert product["id"] == "prod-9"
    assert product["status"] == "active"


def test_inventory_summary_returns_counts_and_lists(api):
    summary = inventory_summary()

    assert summary["product_count"] == 2
    assert summary["low_stock_count"] == 1
    assert summary["low_stock"][0]["product_name"] == "OPC Cement"
    assert "recent_transactions" not in summary


def test_low_and_out_of_stock_filter_inventory(api):
    low = low_stock()
    missing = out_of_stock()

    assert api[0].url.params["status"] == "low_stock"
    assert api[1].url.params["status"] == "out_of_stock"
    assert low[0]["stock_status"] == "low_stock"
    assert missing[0]["stock_status"] == "out_of_stock"


def test_product_stock_reads_one_product(api):
    stock = product_stock("prod-1")

    assert api[0].url.path == "/api/v1/inventory/prod-1"
    assert stock["quantity_on_hand"] == "4"
    assert stock["category_name"] == "Cement"
    assert stock["inventory_value"] == "3600"
