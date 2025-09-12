"""Payment routes — HTML form + JSON API."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

import pyarrow as pa
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.database import append_to_table, scan_table

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


# ---------------------------------------------------------------------------
# HTML endpoints
# ---------------------------------------------------------------------------

@router.get("/payments", response_class=HTMLResponse)
async def payments_page(request: Request) -> HTMLResponse:
    """Render the payments page with form, order dropdown, and payment list."""
    payments: list[dict] = []
    orders: list[dict] = []
    error_message: str = ""
    success: str = request.query_params.get("success", "")

    try:
        ord_table = scan_table("bronze.raw_orders")
        if ord_table.num_rows > 0:
            ord_data = ord_table.to_pydict()
            keys = list(ord_data.keys())
            orders = [
                {k: ord_data[k][i] for k in keys}
                for i in range(ord_table.num_rows)
            ]
    except Exception as exc:
        logger.error("Failed to load orders for payment form: %s", exc)

    try:
        arrow_table = scan_table("bronze.raw_payments")
        if arrow_table.num_rows > 0:
            data = arrow_table.to_pydict()
            keys = list(data.keys())
            payments = [
                {k: data[k][i] for k in keys}
                for i in range(arrow_table.num_rows)
            ]
            payments.sort(key=lambda p: p.get("created_at", ""), reverse=True)
    except Exception as exc:
        logger.error("Failed to load payments: %s", exc)
        error_message = "Could not load payment data. The table may not be initialised yet."

    return templates.TemplateResponse(
        "payments.html",
        {
            "request": request,
            "payments": payments,
            "orders": orders,
            "error_message": error_message,
            "success": success,
        },
    )


@router.post("/payments")
async def create_payment(
    request: Request,
    order_id: str = Form(...),
    amount: float = Form(...),
    payment_method: str = Form("credit_card"),
    status: str = Form("pending"),
) -> RedirectResponse:
    """Create a new payment from form data and write to Iceberg."""
    payment_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    arrow_table = pa.table(
        {
            "payment_id": [payment_id],
            "order_id": [order_id],
            "amount": [float(amount)],
            "payment_method": [payment_method],
            "status": [status],
            "created_at": [created_at],
        }
    )

    try:
        append_to_table("bronze.raw_payments", arrow_table)
        logger.info("Created payment %s (%.2f via %s)", payment_id, amount, payment_method)
        return RedirectResponse(url="/payments?success=Payment+recorded+successfully", status_code=303)
    except Exception as exc:
        logger.error("Failed to create payment: %s", exc)
        return RedirectResponse(url="/payments?error=Failed+to+create+payment", status_code=303)


# ---------------------------------------------------------------------------
# JSON API
# ---------------------------------------------------------------------------

@router.get("/api/payments")
async def api_list_payments() -> list[dict]:
    """Return all payments as a JSON list."""
    try:
        arrow_table = scan_table("bronze.raw_payments")
        if arrow_table.num_rows == 0:
            return []
        data = arrow_table.to_pydict()
        keys = list(data.keys())
        return [
            {k: data[k][i] for k in keys}
            for i in range(arrow_table.num_rows)
        ]
    except Exception as exc:
        logger.error("API — failed to list payments: %s", exc)
        return []
