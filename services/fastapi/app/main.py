from contextlib import asynccontextmanager
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, func

from .database import AsyncSessionLocal
from .models import Customer, LoanApplication, LoanAccount, EmiRepayment, Branch, LoanOfficer
from .routes.api_json import router as api_json_router
from .iceberg_reader import read_table

APP_DIR = os.path.dirname(__file__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="Loan Services Data Lake API", lifespan=lifespan)

# CORS — allow Next.js frontend
cors_origins_str = os.getenv("CORS_ALLOWED_ORIGINS", "*")
cors_origins = [origin.strip() for origin in cors_origins_str.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# JSON API router
app.include_router(api_json_router)


@app.get("/")
async def home():
    return {"service": "Loan Services Data Lake API", "docs": "/docs", "health": "/health"}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/stats")
async def stats():
    async with AsyncSessionLocal() as db:
        try:
            total_customers = (await db.execute(select(func.count(Customer.customer_id)))).scalar() or 0
            total_applications = (await db.execute(select(func.count(LoanApplication.application_id)))).scalar() or 0
            total_disbursed = (await db.execute(
                select(func.coalesce(func.sum(LoanAccount.principal_amount), 0))
            )).scalar() or 0
            active_loans = (await db.execute(
                select(func.count(LoanAccount.account_id)).where(LoanAccount.status == "active")
            )).scalar() or 0
            defaulted_loans = (await db.execute(
                select(func.count(LoanAccount.account_id)).where(LoanAccount.status.in_(["defaulted", "npa"]))
            )).scalar() or 0
            total_outstanding = (await db.execute(
                select(func.coalesce(func.sum(LoanAccount.outstanding_balance), 0))
            )).scalar() or 0
            return {
                "total_customers": total_customers,
                "total_applications": total_applications,
                "total_disbursed": float(total_disbursed),
                "active_loans": active_loans,
                "defaulted_loans": defaulted_loans,
                "total_outstanding": float(total_outstanding),
            }
        except Exception as e:
            return {
                "total_customers": 0, "total_applications": 0,
                "total_disbursed": 0.0, "active_loans": 0,
                "defaulted_loans": 0, "total_outstanding": 0.0,
                "error": str(e),
            }


# ── Gold Layer endpoints (read from Iceberg Gold tables via PyIceberg) ────────
# Same approach the original Streamlit frontend used — connect to Nessie REST
# catalog, scan the latest snapshot, return as JSON.
# Falls back to [] gracefully if Spark hasn't populated the table yet.

@app.get("/api/iceberg/portfolio")
async def iceberg_portfolio():
    """Portfolio summary — reads from gold.portfolio_summary in Iceberg."""
    rows = read_table("gold.portfolio_summary")
    return rows[0] if rows else {"source": "not_ready"}


@app.get("/api/iceberg/branch-performance")
async def iceberg_branch_performance():
    """Branch KPIs — reads from gold.branch_performance in Iceberg."""
    return read_table("gold.branch_performance") or [{"source": "not_ready"}]


@app.get("/api/iceberg/application-funnel")
async def iceberg_application_funnel():
    """Application funnel by loan type — reads from gold.application_funnel in Iceberg."""
    return read_table("gold.application_funnel") or [{"source": "not_ready"}]


@app.get("/api/iceberg/repayment-health")
async def iceberg_repayment_health():
    """Repayment health — reads from gold.repayment_health in Iceberg."""
    return read_table("gold.repayment_health") or [{"source": "not_ready"}]


@app.get("/api/iceberg/customer-credit-profile")
async def iceberg_customer_credit_profile():
    """Credit profile segmentation — reads from gold.customer_credit_profile in Iceberg."""
    return read_table("gold.customer_credit_profile") or [{"source": "not_ready"}]


@app.get("/api/iceberg/monthly-disbursements")
async def iceberg_monthly_disbursements():
    """Monthly disbursement trends — reads from gold.monthly_disbursements in Iceberg."""
    return read_table("gold.monthly_disbursements") or [{"source": "not_ready"}]

