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
from ..models import Customer, Branch

router = APIRouter()
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


def gen_customer_code():
    return "CUST" + "".join(random.choices(string.digits, k=6))


@router.get("/customers", response_class=HTMLResponse)
async def get_customers(request: Request, db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(Customer).order_by(Customer.created_at.desc()))
        customers = result.scalars().all()
        branches_res = await db.execute(select(Branch).order_by(Branch.branch_name))
        branches = branches_res.scalars().all()
    except Exception:
        customers, branches = [], []
    return templates.TemplateResponse("customers.html", {
        "request": request, "customers": customers, "branches": branches
    })


@router.post("/customers")
async def create_customer(
    request: Request,
    full_name: str = Form(...),
    date_of_birth: str = Form(...),
    gender: str = Form(""),
    pan_number: str = Form(...),
    aadhar_number: str = Form(""),
    email: str = Form(...),
    phone: str = Form(...),
    address: str = Form(""),
    city: str = Form(""),
    state: str = Form(""),
    pincode: str = Form(""),
    annual_income: str = Form(""),
    credit_score: str = Form(""),
    kyc_status: str = Form("pending"),
    branch_id: str = Form(""),
    db: AsyncSession = Depends(get_db),
):
    customer = Customer(
        customer_code=gen_customer_code(),
        full_name=full_name,
        date_of_birth=datetime.strptime(date_of_birth, "%Y-%m-%d").date(),
        gender=gender or None,
        pan_number=pan_number.upper(),
        aadhar_number=aadhar_number or None,
        email=email,
        phone=phone,
        address=address or None,
        city=city or None,
        state=state or None,
        pincode=pincode or None,
        annual_income=float(annual_income) if annual_income else None,
        credit_score=int(credit_score) if credit_score else None,
        kyc_status=kyc_status,
        branch_id=branch_id if branch_id else None,
    )
    db.add(customer)
    await db.commit()
    return RedirectResponse(url="/customers", status_code=303)


@router.get("/api/customers")
async def api_customers(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(Customer).order_by(Customer.full_name))
        customers = result.scalars().all()
        return [
            {"customer_id": str(c.customer_id), "customer_code": c.customer_code,
             "full_name": c.full_name, "pan_number": c.pan_number,
             "credit_score": c.credit_score, "kyc_status": c.kyc_status,
             "city": c.city, "branch_id": str(c.branch_id) if c.branch_id else None}
            for c in customers
        ]
    except Exception:
        return []
