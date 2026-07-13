import os
import random
import string
from datetime import datetime
from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..database import get_db
from ..models import LoanAccount, LoanApplication, Customer, Branch

router = APIRouter()
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


def gen_account_number():
    digits = "".join(random.choices(string.digits, k=4))
    return f"ACC{datetime.now().strftime('%Y%m%d')}{digits}"


@router.get("/accounts", response_class=HTMLResponse)
async def get_accounts(request: Request, db: AsyncSession = Depends(get_db)):
    try:
        accounts = (await db.execute(select(LoanAccount).order_by(LoanAccount.disbursed_at.desc()))).scalars().all()
        approved_apps = (await db.execute(
            select(LoanApplication).where(LoanApplication.status == "approved")
        )).scalars().all()
    except Exception:
        accounts, approved_apps = [], []
    return templates.TemplateResponse("accounts.html", {
        "request": request, "accounts": accounts, "approved_apps": approved_apps
    })


@router.post("/accounts")
async def create_account(
    request: Request,
    application_id: str = Form(...),
    interest_rate: str = Form(...),
    emi_amount: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    app_res = await db.execute(
        select(LoanApplication).where(LoanApplication.application_id == application_id)
    )
    app = app_res.scalar_one_or_none()
    if not app:
        return RedirectResponse(url="/accounts", status_code=303)

    now = datetime.utcnow()
    try:
        from dateutil.relativedelta import relativedelta
        maturity = (now + relativedelta(months=app.tenure_months)).date()
    except ImportError:
        from datetime import timedelta
        maturity = (now + timedelta(days=app.tenure_months * 30)).date()

    account = LoanAccount(
        account_number=gen_account_number(),
        application_id=application_id,
        customer_id=app.customer_id,
        branch_id=app.branch_id,
        loan_type=app.loan_type,
        principal_amount=app.amount_requested,
        interest_rate=float(interest_rate),
        tenure_months=app.tenure_months,
        emi_amount=float(emi_amount),
        maturity_date=maturity,
        outstanding_balance=app.amount_requested,
        total_paid=0,
        status="active",
    )
    db.add(account)
    # update application status
    app.status = "active"
    await db.commit()
    return RedirectResponse(url="/accounts", status_code=303)


@router.get("/api/accounts")
async def api_accounts(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(LoanAccount).order_by(LoanAccount.disbursed_at.desc()))
        accounts = result.scalars().all()
        return [
            {"account_id": str(a.account_id), "account_number": a.account_number,
             "application_id": str(a.application_id), "customer_id": str(a.customer_id),
             "loan_type": a.loan_type, "principal_amount": float(a.principal_amount),
             "interest_rate": float(a.interest_rate), "emi_amount": float(a.emi_amount),
             "outstanding_balance": float(a.outstanding_balance), "status": a.status}
            for a in accounts
        ]
    except Exception:
        return []
