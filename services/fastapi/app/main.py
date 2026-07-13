from contextlib import asynccontextmanager
import os
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func

from .database import AsyncSessionLocal
from .models import Customer, LoanApplication, LoanAccount, EmiRepayment
from .routes import branches, customers, officers, applications, accounts, repayments

APP_DIR = os.path.dirname(__file__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tables are created by services/postgres/init.sql on DB startup
    yield


app = FastAPI(title="Loan Services Data Lake", lifespan=lifespan)

app.mount("/static", StaticFiles(directory=os.path.join(APP_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(APP_DIR, "templates"))

# Register all routers
app.include_router(branches.router)
app.include_router(customers.router)
app.include_router(officers.router)
app.include_router(applications.router)
app.include_router(accounts.router)
app.include_router(repayments.router)


@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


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
                select(func.count(LoanAccount.account_id)).where(LoanAccount.status == "defaulted")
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
