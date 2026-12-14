from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from rehan_mcp.client import ApiClient, ApiError

INSTRUCTIONS = """
You manage orders, customers, products, and stock for Rehan Cement Industry through this server.

Orders:
1. search_catalog for every product the user names. Use the returned product_id, unit_id, and selling_price on the draft. If more than one product matches, ask the user which one before creating an order.
2. search_customers when the user names a customer. If none match, create_customer. If several match, ask which one.
3. create_order saves a draft only. It does not confirm the order and does not move stock.
4. get_order to read the saved draft back.
5. assign_customer when a customer was resolved.
6. Show the order number, lines, prices, customer, and grand total. Call confirm_order only after the user explicitly agrees. confirm_order posts stock.

Products:
list_categories and list_units before create_product. Use those ids. create_product saves an active product that can be sold.

Stock:
inventory_summary, low_stock, and out_of_stock answer stock questions. product_stock reads one product. These tools do not change stock.

Never invent product ids, unit ids, category ids, or customer ids. Never confirm an order without an explicit yes.
""".strip()

# The Python MCP SDK 2 renamed FastMCP to MCPServer. This is that stdio server.
mcp = MCPServer("rehan-cement", instructions=INSTRUCTIONS)

_client: ApiClient | None = None


def get_client() -> ApiClient:
    global _client
    if _client is None:
        _client = ApiClient()
    return _client


def set_client(client: ApiClient | None) -> None:
    """Replace the shared API client. Tests use this to inject a mock transport."""
    global _client
    _client = client


class DraftItem(BaseModel):
    product_id: str = Field(description="product_id returned by search_catalog")
    unit_id: str = Field(description="unit_id returned by search_catalog")
    quantity: str = Field(description="Quantity as a decimal string, for example 20 or 2.5")
    unit_price: str = Field(description="selling_price returned by search_catalog, as a decimal string")


def _call(action):
    try:
        return action()
    except ApiError as exc:
        raise ToolError(str(exc)) from exc


def _decimal(value: str, field: str) -> str:
    try:
        number = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ToolError(f"{field} must be a decimal string") from exc
    return format(number, "f")


def _order_date(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ToolError("order_date must be YYYY-MM-DD") from exc


def _catalog_hit(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "product_id": row["product_id"],
        "name": row["name"],
        "sku": row.get("sku"),
        "unit_id": row["unit_id"],
        "unit_symbol": row["unit_symbol"],
        "selling_price": row["selling_price"],
        "quantity_on_hand": row["quantity_on_hand"],
    }


def _customer_hit(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "phone": row.get("phone"),
        "address": row.get("address"),
        "outstanding_balance": row.get("outstanding_balance"),
    }


def _order_summary(row: dict[str, Any]) -> dict[str, Any]:
    customer = row.get("customer") or {}
    return {
        "id": row["id"],
        "order_number": row["order_number"],
        "status": row["status"],
        "order_date": row.get("order_date"),
        "notes": row.get("notes"),
        "grand_total": row.get("grand_total"),
        "customer_id": row.get("customer_id"),
        "customer_name": customer.get("name"),
        "items": [
            {
                "product_id": item["product_id"],
                "product_name": item.get("product_name_snapshot"),
                "unit_id": item["unit_id"],
                "unit": item.get("unit_name_snapshot"),
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "total": item.get("total"),
            }
            for item in row.get("items") or []
        ],
    }


@mcp.tool()
def search_catalog(q: str) -> list[dict[str, Any]]:
    """Search products that can be sold on an order.

    Use the returned product_id, unit_id, and selling_price when calling create_order.
    If several products match, ask the user which one before creating the order.
    """
    rows = _call(lambda: get_client().search_catalog(q))
    return [_catalog_hit(row) for row in rows]


@mcp.tool()
def search_customers(q: str) -> list[dict[str, Any]]:
    """Search active customers by name or phone.

    Use the returned id with assign_customer. If several customers match, ask the user which one.
    """
    page = _call(lambda: get_client().search_customers(q))
    return [_customer_hit(row) for row in page.get("items") or []]


@mcp.tool()
def create_order(
    order_date: str,
    items: list[DraftItem],
    notes: str | None = None,
    discount_type: Literal["AMOUNT", "PERCENT"] = "AMOUNT",
    discount_value: str = "0",
) -> dict[str, Any]:
    """Save a draft order. This does not confirm the order and does not move stock.

    order_date is YYYY-MM-DD. Each item must use product_id, unit_id, and selling_price
    from search_catalog. Show the returned order to the user before confirm_order.
    """
    if not items:
        raise ToolError("At least one item is required")
    payload_items = []
    for raw in items:
        item = raw if isinstance(raw, DraftItem) else DraftItem.model_validate(raw)
        quantity = _decimal(item.quantity, "quantity")
        if Decimal(quantity) <= 0:
            raise ToolError("quantity must be greater than zero")
        payload_items.append(
            {
                "product_id": item.product_id,
                "unit_id": item.unit_id,
                "quantity": quantity,
                "unit_price": _decimal(item.unit_price, "unit_price"),
                "discount_type": "AMOUNT",
                "discount_value": "0",
            }
        )
    payload: dict[str, Any] = {
        "order_date": _order_date(order_date),
        "discount_type": discount_type,
        "discount_value": _decimal(discount_value, "discount_value"),
        "items": payload_items,
    }
    if notes is not None and notes.strip():
        payload["notes"] = notes.strip()
    order = _call(lambda: get_client().create_order(payload))
    return _order_summary(order)


@mcp.tool()
def get_order(order_id: str) -> dict[str, Any]:
    """Read an order back, including lines, status, customer, and grand total."""
    order = _call(lambda: get_client().get_order(order_id))
    return _order_summary(order)


@mcp.tool()
def assign_customer(order_id: str, customer_id: str) -> dict[str, Any]:
    """Attach a customer from search_customers to a draft order."""
    order = _call(lambda: get_client().assign_customer(order_id, customer_id))
    return _order_summary(order)


@mcp.tool()
def confirm_order(order_id: str) -> dict[str, Any]:
    """Confirm a draft order and post stock.

    Call this only after you have shown the draft to the user and the user has explicitly agreed.
    """
    order = _call(lambda: get_client().confirm_order(order_id))
    return _order_summary(order)


def _optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _flatten_categories(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    flat: list[dict[str, Any]] = []
    for node in nodes:
        flat.append(
            {
                "id": node["id"],
                "name": node["name"],
                "parent_id": node.get("parent_id"),
                "path": node.get("path"),
                "is_active": node.get("is_active"),
            }
        )
        flat.extend(_flatten_categories(node.get("children") or []))
    return flat


def _balance(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "product_id": row["product_id"],
        "product_name": row["product_name"],
        "sku": row.get("sku"),
        "quantity_on_hand": row["quantity_on_hand"],
        "unit_symbol": row["unit_symbol"],
        "stock_status": row.get("stock_status"),
    }


@mcp.tool()
def create_customer(name: str, phone: str | None = None, address: str | None = None) -> dict[str, Any]:
    """Create a customer. Use search_customers first so you do not add a duplicate."""
    cleaned = _optional_text(name)
    if cleaned is None:
        raise ToolError("Name is required")
    payload: dict[str, Any] = {"name": cleaned}
    phone_text = _optional_text(phone)
    address_text = _optional_text(address)
    if phone_text is not None:
        payload["phone"] = phone_text
    if address_text is not None:
        payload["address"] = address_text
    customer = _call(lambda: get_client().create_customer(payload))
    return _customer_hit(customer)


@mcp.tool()
def list_categories() -> list[dict[str, Any]]:
    """List product categories. Use the returned id as category_id in create_product."""
    nodes = _call(lambda: get_client().list_categories())
    return _flatten_categories(nodes)


@mcp.tool()
def list_units() -> list[dict[str, Any]]:
    """List selling units. Use the returned id as selling_unit_id in create_product."""
    page = _call(lambda: get_client().list_units())
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "symbol": row["symbol"],
            "unit_type": row.get("unit_type"),
        }
        for row in page.get("items") or []
    ]


@mcp.tool()
def create_product(
    name: str,
    category_id: str,
    selling_unit_id: str,
    selling_price: str,
    sku: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Create an active product that can be sold.

    category_id comes from list_categories. selling_unit_id comes from list_units.
    selling_price is a decimal string.
    """
    cleaned = _optional_text(name)
    if cleaned is None:
        raise ToolError("Name is required")
    payload: dict[str, Any] = {
        "name": cleaned,
        "category_id": category_id,
        "selling_unit_id": selling_unit_id,
        "selling_price": _decimal(selling_price, "selling_price"),
        "status": "active",
    }
    sku_text = _optional_text(sku)
    description_text = _optional_text(description)
    if sku_text is not None:
        payload["sku"] = sku_text
    if description_text is not None:
        payload["description"] = description_text
    product = _call(lambda: get_client().create_product(payload))
    return {
        "id": product["id"],
        "name": product["name"],
        "sku": product.get("sku"),
        "category_id": product["category_id"],
        "category_name": product.get("category_name"),
        "selling_unit_id": product["selling_unit_id"],
        "selling_price": product["selling_price"],
        "status": product["status"],
    }


@mcp.tool()
def inventory_summary() -> dict[str, Any]:
    """Summarize stock: product count, quantity, value, and the low and out-of-stock lists."""
    summary = _call(lambda: get_client().inventory_summary())
    return {
        "product_count": summary["product_count"],
        "total_quantity": summary["total_quantity"],
        "total_value": summary["total_value"],
        "low_stock_count": summary["low_stock_count"],
        "out_of_stock_count": summary["out_of_stock_count"],
        "low_stock": [_balance(row) for row in summary.get("low_stock") or []],
        "out_of_stock": [_balance(row) for row in summary.get("out_of_stock") or []],
    }


@mcp.tool()
def low_stock() -> list[dict[str, Any]]:
    """List products at or below their low-stock level."""
    page = _call(lambda: get_client().list_inventory(status="low_stock"))
    return [_balance(row) for row in page.get("items") or []]


@mcp.tool()
def out_of_stock() -> list[dict[str, Any]]:
    """List products with no quantity on hand."""
    page = _call(lambda: get_client().list_inventory(status="out_of_stock"))
    return [_balance(row) for row in page.get("items") or []]


@mcp.tool()
def product_stock(product_id: str) -> dict[str, Any]:
    """Read quantity on hand for one product. product_id comes from search_catalog."""
    row = _call(lambda: get_client().product_stock(product_id))
    stock = _balance(row)
    stock["category_name"] = row.get("category_name")
    stock["inventory_value"] = row.get("inventory_value")
    return stock


def main() -> None:
    mcp.run(transport="stdio")
