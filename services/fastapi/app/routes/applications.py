import os
import random
import string
from datetime import datetime
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..database import get_db
from ..models import LoanApplication, Customer, LoanOfficer, Branch

router = APIRouter()
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


def gen_app_number():
    digits = "".join(random.choices(string.digits, k=4))
    return f"APP{datetime.now().strftime('%Y%m%d')}{digits}"


@router.get("/applications", response_class=HTMLResponse)
async def get_applications(request: Request, db: AsyncSession = Depends(get_db)):
    try:
        apps = (await db.execute(select(LoanApplication).order_by(LoanApplication.applied_at.desc()))).scalars().all()
        customers = (await db.execute(select(Customer).order_by(Customer.full_name))).scalars().all()
        officers = (await db.execute(select(LoanOfficer).order_by(LoanOfficer.full_name))).scalars().all()
        branches = (await db.execute(select(Branch).order_by(Branch.branch_name))).scalars().all()
    except Exception:
        apps, customers, officers, branches = [], [], [], []
    return templates.TemplateResponse("applications.html", {
        "request": request, "applications": apps,
        "customers": customers, "officers": officers, "branches": branches
    })


@router.post("/applications")
async def create_application(
    request: Request,
    customer_id: str = Form(...),
    officer_id: str = Form(""),
    branch_id: str = Form(...),
    loan_type: str = Form(...),
    amount_requested: str = Form(...),
    tenure_months: str = Form(...),
    purpose: str = Form(""),
    db: AsyncSession = Depends(get_db),
):
    app = LoanApplication(
        application_number=gen_app_number(),
        customer_id=customer_id,
        officer_id=officer_id if officer_id else None,
        branch_id=branch_id,
        loan_type=loan_type,
        amount_requested=float(amount_requested),
        tenure_months=int(tenure_months),
        purpose=purpose or None,
        status="applied",
    )
    db.add(app)
    await db.commit()
    return RedirectResponse(url="/applications", status_code=303)


@router.post("/applications/{application_id}/status")
async def update_status(
    application_id: str,
    status: str = Form(...),
    rejection_reason: str = Form(""),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LoanApplication).where(LoanApplication.application_id == application_id)
    )
    app = result.scalar_one_or_none()
    if app:
        app.status = status
        app.decision_at = datetime.utcnow()
        if rejection_reason:
            app.rejection_reason = rejection_reason
        await db.commit()
    return RedirectResponse(url="/applications", status_code=303)


@router.get("/api/applications")
async def api_applications(status: str = None, db: AsyncSession = Depends(get_db)):
    try:
        q = select(LoanApplication)
        if status:
            q = q.where(LoanApplication.status == status)
        result = await db.execute(q.order_by(LoanApplication.applied_at.desc()))
        apps = result.scalars().all()
        return [
            {"application_id": str(a.application_id),
             "application_number": a.application_number,
             "customer_id": str(a.customer_id),
             "branch_id": str(a.branch_id),
             "loan_type": a.loan_type,
             "amount_requested": float(a.amount_requested),
             "tenure_months": a.tenure_months,
             "status": a.status}
            for a in apps
        ]
    except Exception:
        return []
