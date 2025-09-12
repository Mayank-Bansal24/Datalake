"""FastAPI data ingestion service for the e-commerce datalake.

This is the application entry-point.  It:
  * Mounts the customer, order, and payment routers
  * Serves Jinja2 templates and static files
  * Initialises Bronze Iceberg tables on startup
  * Exposes a /health endpoint and /api/stats summary
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.database import init_tables, scan_table
from app.models import StatsResponse
from app.routes import customers, orders, payments

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifespan — replaces deprecated @app.on_event("startup")
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialise Iceberg tables when the application starts."""
    logger.info("Starting up — initialising Bronze Iceberg tables …")
    try:
        init_tables()
    except Exception:
        logger.exception("Table initialisation failed — the app will start but writes may fail")
    yield
    logger.info("Shutting down …")


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Datalake Ingestion API",
    description="E-commerce data ingestion into the Iceberg Bronze layer",
    version="1.0.0",
    lifespan=lifespan,
)

# Static files & templates
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# Include routers
app.include_router(customers.router)
app.include_router(orders.router)
app.include_router(payments.router)


# ---------------------------------------------------------------------------
# Root / Home
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def home(request: Request) -> HTMLResponse:
    """Render the home page with summary stat cards."""
    stats = _compute_stats()
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "stats": stats},
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health")
async def health_check() -> dict:
    """Simple health check for Docker and load-balancer probes."""
    return {"status": "healthy", "service": "fastapi-ingestion"}


# ---------------------------------------------------------------------------
# Stats API
# ---------------------------------------------------------------------------

@app.get("/api/stats", response_model=StatsResponse)
async def api_stats() -> StatsResponse:
    """Return summary statistics for the Streamlit dashboard."""
    return _compute_stats()


def _compute_stats() -> StatsResponse:
    """Aggregate stats across the three Bronze tables."""
    try:
        cust_table = scan_table("bronze.raw_customers")
        ord_table = scan_table("bronze.raw_orders")
        pay_table = scan_table("bronze.raw_payments")

        total_revenue = 0.0
        if ord_table.num_rows > 0 and "total_amount" in ord_table.column_names:
            total_revenue = sum(ord_table.column("total_amount").to_pylist())

        return StatsResponse(
            total_customers=cust_table.num_rows,
            total_orders=ord_table.num_rows,
            total_payments=pay_table.num_rows,
            total_revenue=round(total_revenue, 2),
        )
    except Exception as exc:
        logger.error("Failed to compute stats: %s", exc)
        return StatsResponse()
