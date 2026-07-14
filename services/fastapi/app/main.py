from contextlib import asynccontextmanager
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, func, text

from .database import AsyncSessionLocal
from .models import Customer, LoanApplication, LoanAccount, EmiRepayment, Branch, LoanOfficer
from .routes.api_json import router as api_json_router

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


# ── Gold Layer endpoints (read from PostgreSQL, mirrors Iceberg Gold) ─────────

@app.get("/api/iceberg/portfolio")
async def iceberg_portfolio():
    """Portfolio summary — mirrors gold.portfolio_summary"""
    async with AsyncSessionLocal() as db:
        try:
            r = await db.execute(text("""
                SELECT
                    COUNT(*) AS total_loans,
                    SUM(CASE WHEN status='active' THEN 1 ELSE 0 END) AS active_loans,
                    SUM(CASE WHEN status='closed' THEN 1 ELSE 0 END) AS closed_loans,
                    SUM(CASE WHEN status IN ('defaulted','npa') THEN 1 ELSE 0 END) AS defaulted_loans,
                    COALESCE(SUM(principal_amount),0) AS total_principal,
                    COALESCE(SUM(outstanding_balance),0) AS total_outstanding,
                    COALESCE(SUM(principal_amount - outstanding_balance),0) AS total_collected,
                    COALESCE(AVG(interest_rate),0) AS avg_interest_rate,
                    SUM(CASE WHEN status='npa' THEN 1 ELSE 0 END) AS npa_count,
                    COALESCE(SUM(CASE WHEN status='npa' THEN outstanding_balance ELSE 0 END),0) AS npa_amount
                FROM loan_accounts
            """))
            row = r.mappings().first()
            return dict(row) if row else {}
        except Exception as e:
            return {"error": str(e)}


@app.get("/api/iceberg/branch-performance")
async def iceberg_branch_performance():
    """Branch KPIs — mirrors gold.branch_performance"""
    async with AsyncSessionLocal() as db:
        try:
            r = await db.execute(text("""
                SELECT
                    b.branch_id, b.branch_name, b.city, b.region,
                    COUNT(DISTINCT la.application_id) AS total_applications,
                    COUNT(DISTINCT CASE WHEN la.status IN ('approved','disbursed') THEN la.application_id END) AS approved_count,
                    COUNT(DISTINCT CASE WHEN la.status='rejected' THEN la.application_id END) AS rejected_count,
                    COUNT(DISTINCT CASE WHEN acc.status='active' THEN acc.account_id END) AS active_loans,
                    COALESCE(SUM(acc.principal_amount),0) AS total_disbursed,
                    COALESCE(SUM(acc.outstanding_balance),0) AS outstanding_balance,
                    CASE WHEN COALESCE(SUM(acc.principal_amount),0)>0
                         THEN COALESCE(SUM(acc.principal_amount - acc.outstanding_balance),0) / COALESCE(SUM(acc.principal_amount),1)
                         ELSE 0 END AS collection_efficiency,
                    COUNT(DISTINCT CASE WHEN acc.status='npa' THEN acc.account_id END) AS npa_count
                FROM branches b
                LEFT JOIN loan_applications la ON la.branch_id=b.branch_id
                LEFT JOIN loan_accounts acc ON acc.branch_id=b.branch_id
                GROUP BY b.branch_id, b.branch_name, b.city, b.region
                ORDER BY total_disbursed DESC
            """))
            return [dict(row) for row in r.mappings().all()]
        except Exception as e:
            return {"error": str(e)}


@app.get("/api/iceberg/application-funnel")
async def iceberg_application_funnel():
    """Loan application funnel by type — mirrors gold.application_funnel"""
    async with AsyncSessionLocal() as db:
        try:
            r = await db.execute(text("""
                SELECT
                    loan_type,
                    COUNT(*) AS applied_count,
                    COUNT(CASE WHEN status='under_review' THEN 1 END) AS under_review_count,
                    COUNT(CASE WHEN status IN ('approved','disbursed') THEN 1 END) AS approved_count,
                    COUNT(CASE WHEN status='rejected' THEN 1 END) AS rejected_count,
                    COUNT(CASE WHEN status='disbursed' THEN 1 END) AS disbursed_count,
                    COUNT(CASE WHEN status='active' THEN 1 END) AS active_count,
                    COUNT(CASE WHEN status='closed' THEN 1 END) AS closed_count,
                    COUNT(CASE WHEN status='defaulted' THEN 1 END) AS defaulted_count,
                    CASE WHEN COUNT(*)>0
                         THEN COUNT(CASE WHEN status IN ('approved','disbursed') THEN 1 END)::float/COUNT(*)
                         ELSE 0 END AS approval_rate,
                    CASE WHEN COUNT(*)>0
                         THEN COUNT(CASE WHEN status='disbursed' THEN 1 END)::float/COUNT(*)
                         ELSE 0 END AS disbursement_rate
                FROM loan_applications
                GROUP BY loan_type
                ORDER BY applied_count DESC
            """))
            return [dict(row) for row in r.mappings().all()]
        except Exception as e:
            return {"error": str(e)}


@app.get("/api/iceberg/repayment-health")
async def iceberg_repayment_health():
    """EMI repayment health by loan type — mirrors gold.repayment_health"""
    async with AsyncSessionLocal() as db:
        try:
            r = await db.execute(text("""
                SELECT
                    acc.loan_type,
                    COUNT(e.repayment_id) AS total_emis,
                    COUNT(CASE WHEN e.status='paid' AND e.days_overdue=0 THEN 1 END) AS on_time_count,
                    COUNT(CASE WHEN e.status='late' OR (e.status='paid' AND e.days_overdue>0) THEN 1 END) AS late_count,
                    COUNT(CASE WHEN e.status='defaulted' THEN 1 END) AS defaulted_count,
                    COUNT(CASE WHEN e.status='paid' AND e.total_paid > e.emi_amount THEN 1 END) AS prepaid_count,
                    CASE WHEN COUNT(e.repayment_id)>0
                         THEN COUNT(CASE WHEN e.status='paid' AND e.days_overdue=0 THEN 1 END)::float/COUNT(e.repayment_id)
                         ELSE 0 END AS on_time_rate,
                    CASE WHEN COUNT(e.repayment_id)>0
                         THEN COUNT(CASE WHEN e.status='defaulted' THEN 1 END)::float/COUNT(e.repayment_id)
                         ELSE 0 END AS default_rate,
                    COALESCE(SUM(e.penalty_amount),0) AS total_penalty,
                    COALESCE(AVG(CASE WHEN e.days_overdue>0 THEN e.days_overdue END),0) AS avg_days_overdue
                FROM emi_repayments e
                JOIN loan_accounts acc ON acc.account_id=e.account_id
                GROUP BY acc.loan_type
                ORDER BY total_emis DESC
            """))
            return [dict(row) for row in r.mappings().all()]
        except Exception as e:
            return {"error": str(e)}


@app.get("/api/iceberg/customer-credit-profile")
async def iceberg_customer_credit_profile():
    """Customer segmentation by credit band — mirrors gold.customer_credit_profile"""
    async with AsyncSessionLocal() as db:
        try:
            r = await db.execute(text("""
                SELECT
                    CASE
                        WHEN c.credit_score >= 750 THEN 'EXCELLENT'
                        WHEN c.credit_score >= 700 THEN 'GOOD'
                        WHEN c.credit_score >= 650 THEN 'FAIR'
                        WHEN c.credit_score >= 600 THEN 'POOR'
                        ELSE 'VERY_POOR'
                    END AS credit_band,
                    COUNT(DISTINCT c.customer_id) AS customer_count,
                    COALESCE(AVG(c.annual_income),0) AS avg_income,
                    COALESCE(SUM(acc.principal_amount),0) AS total_loan_amount,
                    COALESCE(AVG(acc.principal_amount),0) AS avg_loan_amount,
                    CASE WHEN COUNT(DISTINCT acc.account_id)>0
                         THEN COUNT(DISTINCT CASE WHEN acc.status IN ('defaulted','npa') THEN acc.account_id END)::float
                              / COUNT(DISTINCT acc.account_id)
                         ELSE 0 END AS default_rate
                FROM customers c
                LEFT JOIN loan_accounts acc ON acc.customer_id=c.customer_id
                GROUP BY credit_band
                ORDER BY MIN(c.credit_score) DESC
            """))
            return [dict(row) for row in r.mappings().all()]
        except Exception as e:
            return {"error": str(e)}


@app.get("/api/iceberg/monthly-disbursements")
async def iceberg_monthly_disbursements():
    """Monthly disbursement trends by loan type — mirrors gold.monthly_disbursements"""
    async with AsyncSessionLocal() as db:
        try:
            r = await db.execute(text("""
                SELECT
                    TO_CHAR(disbursed_at, 'YYYY-MM') AS month,
                    loan_type,
                    COUNT(*) AS disbursement_count,
                    COALESCE(SUM(principal_amount),0) AS total_amount,
                    COALESCE(AVG(principal_amount),0) AS avg_amount
                FROM loan_accounts
                WHERE disbursed_at IS NOT NULL
                GROUP BY TO_CHAR(disbursed_at, 'YYYY-MM'), loan_type
                ORDER BY month DESC, total_amount DESC
            """))
            return [dict(row) for row in r.mappings().all()]
        except Exception as e:
            return {"error": str(e)}

