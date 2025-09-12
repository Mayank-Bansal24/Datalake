"""Customer routes — HTML form + JSON API."""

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

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


# ---------------------------------------------------------------------------
# HTML endpoints
# ---------------------------------------------------------------------------

@router.get("/customers", response_class=HTMLResponse)
async def customers_page(request: Request) -> HTMLResponse:
    """Render the customers page with the form and existing customer list."""
    customers: list[dict] = []
    error_message: str = ""
    success: str = request.query_params.get("success", "")

    try:
        arrow_table = scan_table("bronze.raw_customers")
        if arrow_table.num_rows > 0:
            customers = arrow_table.to_pydict()
            # Transpose column-oriented dict to list-of-row dicts
            keys = list(customers.keys())
            customers = [
                {k: customers[k][i] for k in keys}
                for i in range(arrow_table.num_rows)
            ]
            # Sort newest first
            customers.sort(key=lambda c: c.get("created_at", ""), reverse=True)
    except Exception as exc:
        logger.error("Failed to load customers: %s", exc)
        error_message = "Could not load customer data. The table may not be initialised yet."

    return templates.TemplateResponse(
        "customers.html",
        {
            "request": request,
            "customers": customers,
            "error_message": error_message,
            "success": success,
        },
    )


@router.post("/customers")
async def create_customer(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),
    address: str = Form(""),
) -> RedirectResponse:
    """Create a new customer from form data and write to Iceberg."""
    customer_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    arrow_table = pa.table(
        {
            "customer_id": [customer_id],
            "name": [name],
            "email": [email],
            "phone": [phone],
            "address": [address],
            "created_at": [created_at],
        }
    )

    try:
        append_to_table("bronze.raw_customers", arrow_table)
        logger.info("Created customer %s (%s)", customer_id, name)
        return RedirectResponse(url="/customers?success=Customer+added+successfully", status_code=303)
    except Exception as exc:
        logger.error("Failed to create customer: %s", exc)
        return RedirectResponse(url="/customers?error=Failed+to+create+customer", status_code=303)


# ---------------------------------------------------------------------------
# JSON API
# ---------------------------------------------------------------------------

@router.get("/api/customers")
async def api_list_customers() -> list[dict]:
    """Return all customers as a JSON list."""
    try:
        arrow_table = scan_table("bronze.raw_customers")
        if arrow_table.num_rows == 0:
            return []
        data = arrow_table.to_pydict()
        keys = list(data.keys())
        return [
            {k: data[k][i] for k in keys}
            for i in range(arrow_table.num_rows)
        ]
    except Exception as exc:
        logger.error("API — failed to list customers: %s", exc)
        return []
