from __future__ import annotations

import os
from typing import Any

import httpx

DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1"


class ApiError(Exception):
    """The catalogue API rejected a call or failed."""

    def __init__(self, status_code: int, body: str) -> None:
        self.status_code = status_code
        self.body = body
        super().__init__(f"API error {status_code}: {body}")


class ApiClient:
    """JSON client for the existing FastAPI catalogue."""

    def __init__(self, base_url: str | None = None, http: httpx.Client | None = None) -> None:
        configured = base_url if base_url is not None else os.environ.get("API_BASE_URL")
        self.base_url = (configured or DEFAULT_API_BASE_URL).rstrip("/")
        self._owns_client = http is None
        self._http = http or httpx.Client(base_url=self.base_url, timeout=30.0)

    def close(self) -> None:
        if self._owns_client:
            self._http.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any | None = None,
    ) -> Any:
        response = self._http.request(method, path, params=_present(params), json=json)
        if response.status_code >= 400:
            raise ApiError(response.status_code, response.text)
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    def search_catalog(self, q: str) -> Any:
        return self.request("GET", "/orders/catalog", params={"q": q})

    def search_customers(self, q: str) -> Any:
        return self.request(
            "GET",
            "/customers",
            params={
                "q": q,
                "is_active": True,
                "include_inactive": False,
                "page": 1,
                "page_size": 20,
            },
        )

    def create_order(self, payload: dict[str, Any]) -> Any:
        return self.request("POST", "/orders", json=payload)

    def get_order(self, order_id: str) -> Any:
        return self.request("GET", f"/orders/{order_id}")

    def assign_customer(self, order_id: str, customer_id: str) -> Any:
        return self.request(
            "POST",
            f"/orders/{order_id}/customer",
            json={"customer_id": customer_id},
        )

    def confirm_order(self, order_id: str) -> Any:
        return self.request("POST", f"/orders/{order_id}/confirm")

    def create_customer(self, payload: dict[str, Any]) -> Any:
        return self.request("POST", "/customers", json=payload)

    def list_categories(self) -> Any:
        return self.request("GET", "/categories")

    def list_units(self) -> Any:
        return self.request(
            "GET",
            "/units",
            params={"include_inactive": False, "page": 1, "page_size": 100},
        )

    def create_product(self, payload: dict[str, Any]) -> Any:
        return self.request("POST", "/products", json=payload)

    def inventory_summary(self) -> Any:
        return self.request("GET", "/inventory/summary")

    def list_inventory(self, *, status: str) -> Any:
        return self.request(
            "GET",
            "/inventory",
            params={"status": status, "page": 1, "page_size": 50},
        )

    def product_stock(self, product_id: str) -> Any:
        return self.request("GET", f"/inventory/{product_id}")


def _present(params: dict[str, Any] | None) -> dict[str, Any] | None:
    if params is None:
        return None
    return {key: value for key, value in params.items() if value is not None}
