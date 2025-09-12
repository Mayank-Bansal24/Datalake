"""Order routes — HTML form + JSON API."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

import pyarrow as pa
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.database import append_to_table, scan_table
from app.models import PRODUCT_CATALOG

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


# ---------------------------------------------------------------------------
# HTML endpoints
# ---------------------------------------------------------------------------

@router.get("/orders", response_class=HTMLResponse)
async def orders_page(request: Request) -> HTMLResponse:
    """Render the orders page with form, customer dropdown, and order list."""
    orders: list[dict] = []
    customers: list[dict] = []
    error_message: str = ""
    success: str = request.query_params.get("success", "")

    try:
        # Load customers for the dropdown
        cust_table = scan_table("bronze.raw_customers")
        if cust_table.num_rows > 0:
            cust_data = cust_table.to_pydict()
            keys = list(cust_data.keys())
            customers = [
                {k: cust_data[k][i] for k in keys}
                for i in range(cust_table.num_rows)
            ]
    except Exception as exc:
        logger.error("Failed to load customers for order form: %s", exc)

    try:
        arrow_table = scan_table("bronze.raw_orders")
        if arrow_table.num_rows > 0:
            data = arrow_table.to_pydict()
            keys = list(data.keys())
            orders = [
                {k: data[k][i] for k in keys}
                for i in range(arrow_table.num_rows)
            ]
            orders.sort(key=lambda o: o.get("created_at", ""), reverse=True)
    except Exception as exc:
        logger.error("Failed to load orders: %s", exc)
        error_message = "Could not load order data. The table may not be initialised yet."

    return templates.TemplateResponse(
        "orders.html",
        {
            "request": request,
            "orders": orders,
            "customers": customers,
            "products": PRODUCT_CATALOG,
            "error_message": error_message,
            "success": success,
        },
    )


@router.post("/orders")
async def create_order(
    request: Request,
    customer_id: str = Form(...),
    status: str = Form("pending"),
    items_json: str = Form("[]"),
) -> RedirectResponse:
    """Create a new order from form data and write to Iceberg."""
    order_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    # Parse items and compute total
    try:
        items = json.loads(items_json)
    except json.JSONDecodeError:
        items = []

    total_amount = sum(
        float(item.get("unit_price", 0)) * int(item.get("quantity", 0))
        for item in items
    )

    arrow_table = pa.table(
        {
            "order_id": [order_id],
            "customer_id": [customer_id],
            "status": [status],
            "total_amount": [total_amount],
            "items_json": [json.dumps(items)],
            "created_at": [created_at],
        }
    )

    try:
        append_to_table("bronze.raw_orders", arrow_table)
        logger.info("Created order %s (total=%.2f)", order_id, total_amount)
        return RedirectResponse(url="/orders?success=Order+created+successfully", status_code=303)
    except Exception as exc:
        logger.error("Failed to create order: %s", exc)
        return RedirectResponse(url="/orders?error=Failed+to+create+order", status_code=303)


# ---------------------------------------------------------------------------
# JSON API
# ---------------------------------------------------------------------------

@router.get("/api/orders")
async def api_list_orders() -> list[dict]:
    """Return all orders as a JSON list."""
    try:
        arrow_table = scan_table("bronze.raw_orders")
        if arrow_table.num_rows == 0:
            return []
        data = arrow_table.to_pydict()
        keys = list(data.keys())
        return [
            {k: data[k][i] for k in keys}
            for i in range(arrow_table.num_rows)
        ]
    except Exception as exc:
        logger.error("API — failed to list orders: %s", exc)
        return []
