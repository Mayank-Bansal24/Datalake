import os
from datetime import datetime
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..database import get_db
from ..models import EmiRepayment, LoanAccount, Customer

router = APIRouter()
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


@router.get("/repayments", response_class=HTMLResponse)
async def get_repayments(request: Request, db: AsyncSession = Depends(get_db)):
    try:
        repayments = (await db.execute(
            select(EmiRepayment).order_by(EmiRepayment.created_at.desc()).limit(100)
        )).scalars().all()
        accounts = (await db.execute(select(LoanAccount).order_by(LoanAccount.account_number))).scalars().all()
        customers = (await db.execute(select(Customer).order_by(Customer.full_name))).scalars().all()
    except Exception:
        repayments, accounts, customers = [], [], []
    return templates.TemplateResponse("repayments.html", {
        "request": request, "repayments": repayments,
        "accounts": accounts, "customers": customers
    })


@router.post("/repayments")
async def create_repayment(
    request: Request,
    account_id: str = Form(...),
    customer_id: str = Form(...),
    emi_number: str = Form(...),
    due_date: str = Form(...),
    paid_date: str = Form(""),
    emi_amount: str = Form(...),
    principal_component: str = Form(""),
    interest_component: str = Form(""),
    penalty_amount: str = Form("0"),
    total_paid: str = Form(""),
    payment_mode: str = Form(""),
    status: str = Form(...),
    days_overdue: str = Form("0"),
    db: AsyncSession = Depends(get_db),
):
    repayment = EmiRepayment(
        account_id=account_id,
        customer_id=customer_id,
        emi_number=int(emi_number),
        due_date=datetime.strptime(due_date, "%Y-%m-%d").date(),
        paid_date=datetime.strptime(paid_date, "%Y-%m-%d").date() if paid_date else None,
        emi_amount=float(emi_amount),
        principal_component=float(principal_component) if principal_component else None,
        interest_component=float(interest_component) if interest_component else None,
        penalty_amount=float(penalty_amount) if penalty_amount else 0.0,
        total_paid=float(total_paid) if total_paid else None,
        payment_mode=payment_mode or None,
        status=status,
        days_overdue=int(days_overdue) if days_overdue else 0,
    )
    db.add(repayment)
    await db.commit()
    return RedirectResponse(url="/repayments", status_code=303)


@router.get("/api/repayments")
async def api_repayments(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(
            select(EmiRepayment).order_by(EmiRepayment.due_date.desc()).limit(200)
        )
        repayments = result.scalars().all()
        return [
            {"repayment_id": str(r.repayment_id), "account_id": str(r.account_id),
             "emi_number": r.emi_number, "due_date": str(r.due_date),
             "paid_date": str(r.paid_date) if r.paid_date else None,
             "emi_amount": float(r.emi_amount), "penalty_amount": float(r.penalty_amount or 0),
             "status": r.status, "days_overdue": r.days_overdue}
            for r in repayments
        ]
    except Exception:
        return []
