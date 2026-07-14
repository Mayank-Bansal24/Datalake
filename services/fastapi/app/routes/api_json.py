"""
JSON API routes for the Next.js frontend.
Handles POST with JSON body and enriched GET responses with autofill data.
"""
import random, string
from datetime import datetime, date
from typing import Optional, Any, Dict
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..database import get_db
from ..models import (
    Branch, LoanOfficer, Customer, LoanApplication, LoanAccount, EmiRepayment
)

router = APIRouter(prefix="/api")


# ── Helpers ───────────────────────────────────────────────────────────────────

def gen_code(prefix: str, n: int = 6) -> str:
    return prefix + "".join(random.choices(string.digits, k=n))

def gen_app_number() -> str:
    return f"APP{datetime.now().strftime('%Y%m%d')}{''.join(random.choices(string.digits, k=4))}"

def gen_account_number() -> str:
    return f"ACC{datetime.now().strftime('%Y%m%d')}{''.join(random.choices(string.digits, k=4))}"

def parse_date(v: Any) -> Optional[date]:
    if not v:
        return None
    if isinstance(v, date):
        return v
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(str(v), fmt).date()
        except ValueError:
            continue
    return None


# ── Branches ──────────────────────────────────────────────────────────────────

@router.get("/branches")
async def list_branches(db: AsyncSession = Depends(get_db)):
    try:
        rows = (await db.execute(select(Branch).order_by(Branch.branch_name))).scalars().all()
        return [
            {
                "branch_id": str(b.branch_id), "branch_name": b.branch_name,
                "city": b.city, "region": b.region, "ifsc_code": b.ifsc_code,
                "address": b.address, "phone": b.phone, "is_active": b.is_active,
            }
            for b in rows
        ]
    except Exception as e:
        return {"error": str(e)}


@router.post("/branches")
async def create_branch(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    try:
        b = Branch(
            branch_name=payload["branch_name"],
            city=payload["city"],
            region=payload["region"],
            ifsc_code=payload["ifsc_code"],
            address=payload.get("address"),
            phone=payload.get("phone"),
        )
        db.add(b)
        await db.commit()
        await db.refresh(b)
        return {"branch_id": str(b.branch_id), "branch_name": b.branch_name}
    except Exception as e:
        return {"error": str(e)}


# ── Officers ──────────────────────────────────────────────────────────────────

@router.get("/officers")
async def list_officers(db: AsyncSession = Depends(get_db)):
    try:
        rows = (await db.execute(select(LoanOfficer).order_by(LoanOfficer.full_name))).scalars().all()
        # Fetch branches for autofill
        branches = {
            str(b.branch_id): {"branch_name": b.branch_name, "city": b.city}
            for b in (await db.execute(select(Branch))).scalars().all()
        }
        return [
            {
                "officer_id": str(o.officer_id), "employee_id": o.employee_id,
                "full_name": o.full_name, "email": o.email, "phone": o.phone,
                "designation": o.designation, "is_active": o.is_active,
                "branch_id": str(o.branch_id) if o.branch_id else None,
                "branch_name": branches.get(str(o.branch_id), {}).get("branch_name") if o.branch_id else None,
                "branch_city": branches.get(str(o.branch_id), {}).get("city") if o.branch_id else None,
                "joined_at": str(o.joined_at) if o.joined_at else None,
            }
            for o in rows
        ]
    except Exception as e:
        return {"error": str(e)}


@router.post("/officers")
async def create_officer(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    try:
        o = LoanOfficer(
            employee_id=payload["employee_id"],
            full_name=payload["full_name"],
            email=payload["email"],
            phone=payload.get("phone"),
            designation=payload["designation"],
            branch_id=payload.get("branch_id") or None,
            joined_at=parse_date(payload.get("joined_at")),
        )
        db.add(o)
        await db.commit()
        await db.refresh(o)
        return {"officer_id": str(o.officer_id), "full_name": o.full_name}
    except Exception as e:
        return {"error": str(e)}


# ── Customers ─────────────────────────────────────────────────────────────────

@router.get("/customers")
async def list_customers(db: AsyncSession = Depends(get_db)):
    try:
        rows = (await db.execute(select(Customer).order_by(Customer.full_name))).scalars().all()
        branches = {
            str(b.branch_id): {"branch_name": b.branch_name, "city": b.city, "region": b.region}
            for b in (await db.execute(select(Branch))).scalars().all()
        }
        return [
            {
                "customer_id": str(c.customer_id), "customer_code": c.customer_code,
                "full_name": c.full_name, "email": c.email, "phone": c.phone,
                "date_of_birth": str(c.date_of_birth) if c.date_of_birth else None,
                "gender": c.gender, "pan_number": c.pan_number, "aadhar_number": c.aadhar_number,
                "address": c.address, "city": c.city, "state": c.state, "pincode": c.pincode,
                "annual_income": float(c.annual_income) if c.annual_income else None,
                "credit_score": c.credit_score, "kyc_status": c.kyc_status,
                "branch_id": str(c.branch_id) if c.branch_id else None,
                "branch_name": branches.get(str(c.branch_id), {}).get("branch_name") if c.branch_id else None,
                "branch_city": branches.get(str(c.branch_id), {}).get("city") if c.branch_id else None,
            }
            for c in rows
        ]
    except Exception as e:
        return {"error": str(e)}


@router.post("/customers")
async def create_customer(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    try:
        c = Customer(
            customer_code=gen_code("CUST"),
            full_name=payload["full_name"],
            date_of_birth=parse_date(payload.get("date_of_birth")),
            gender=payload.get("gender"),
            pan_number=payload["pan_number"].upper(),
            aadhar_number=payload.get("aadhar_number"),
            email=payload["email"],
            phone=payload["phone"],
            address=payload.get("address"),
            city=payload.get("city"),
            state=payload.get("state"),
            pincode=payload.get("pincode"),
            annual_income=float(payload["annual_income"]) if payload.get("annual_income") else None,
            credit_score=int(payload["credit_score"]) if payload.get("credit_score") else None,
            kyc_status=payload.get("kyc_status", "pending"),
            branch_id=payload.get("branch_id") or None,
        )
        db.add(c)
        await db.commit()
        await db.refresh(c)
        return {"customer_id": str(c.customer_id), "customer_code": c.customer_code, "full_name": c.full_name}
    except Exception as e:
        return {"error": str(e)}


# ── Applications ──────────────────────────────────────────────────────────────

@router.get("/applications")
async def list_applications(db: AsyncSession = Depends(get_db)):
    try:
        rows = (await db.execute(
            select(LoanApplication).order_by(LoanApplication.applied_at.desc())
        )).scalars().all()
        customers = {
            str(c.customer_id): {
                "full_name": c.full_name, "email": c.email, "phone": c.phone,
                "credit_score": c.credit_score, "annual_income": float(c.annual_income) if c.annual_income else None,
                "kyc_status": c.kyc_status, "city": c.city, "branch_id": str(c.branch_id) if c.branch_id else None,
            }
            for c in (await db.execute(select(Customer))).scalars().all()
        }
        officers = {
            str(o.officer_id): {"full_name": o.full_name, "designation": o.designation,
                                 "branch_id": str(o.branch_id) if o.branch_id else None}
            for o in (await db.execute(select(LoanOfficer))).scalars().all()
        }
        return [
            {
                "application_id": str(a.application_id), "application_number": a.application_number,
                "customer_id": str(a.customer_id), "officer_id": str(a.officer_id) if a.officer_id else None,
                "branch_id": str(a.branch_id), "loan_type": a.loan_type,
                "amount_requested": float(a.amount_requested), "tenure_months": a.tenure_months,
                "purpose": a.purpose, "status": a.status,
                "applied_at": str(a.applied_at) if a.applied_at else None,
                # Autofill fields
                "customer_name": customers.get(str(a.customer_id), {}).get("full_name"),
                "customer_email": customers.get(str(a.customer_id), {}).get("email"),
                "customer_credit_score": customers.get(str(a.customer_id), {}).get("credit_score"),
                "customer_income": customers.get(str(a.customer_id), {}).get("annual_income"),
                "customer_kyc": customers.get(str(a.customer_id), {}).get("kyc_status"),
                "officer_name": officers.get(str(a.officer_id), {}).get("full_name") if a.officer_id else None,
            }
            for a in rows
        ]
    except Exception as e:
        return {"error": str(e)}


@router.post("/applications")
async def create_application(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    try:
        a = LoanApplication(
            application_number=gen_app_number(),
            customer_id=payload["customer_id"],
            officer_id=payload.get("officer_id") or None,
            branch_id=payload["branch_id"],
            loan_type=payload["loan_type"],
            amount_requested=float(payload["amount_requested"]),
            tenure_months=int(payload["tenure_months"]),
            purpose=payload.get("purpose"),
            status=payload.get("status", "applied"),
        )
        db.add(a)
        await db.commit()
        await db.refresh(a)
        return {"application_id": str(a.application_id), "application_number": a.application_number}
    except Exception as e:
        return {"error": str(e)}


# ── Accounts ──────────────────────────────────────────────────────────────────

@router.get("/accounts")
async def list_accounts(db: AsyncSession = Depends(get_db)):
    try:
        rows = (await db.execute(
            select(LoanAccount).order_by(LoanAccount.created_at.desc())
        )).scalars().all()
        customers = {
            str(c.customer_id): {"full_name": c.full_name, "email": c.email, "phone": c.phone,
                                  "credit_score": c.credit_score}
            for c in (await db.execute(select(Customer))).scalars().all()
        }
        return [
            {
                "account_id": str(a.account_id), "account_number": a.account_number,
                "application_id": str(a.application_id) if a.application_id else None,
                "customer_id": str(a.customer_id), "branch_id": str(a.branch_id) if a.branch_id else None,
                "loan_type": a.loan_type, "principal_amount": float(a.principal_amount),
                "interest_rate": float(a.interest_rate), "tenure_months": a.tenure_months,
                "emi_amount": float(a.emi_amount) if a.emi_amount else None,
                "outstanding_balance": float(a.outstanding_balance) if a.outstanding_balance else None,
                "status": a.status,
                "disbursed_at": str(a.disbursed_at) if a.disbursed_at else None,
                "maturity_date": str(a.maturity_date) if a.maturity_date else None,
                # Autofill
                "customer_name": customers.get(str(a.customer_id), {}).get("full_name"),
                "customer_credit_score": customers.get(str(a.customer_id), {}).get("credit_score"),
            }
            for a in rows
        ]
    except Exception as e:
        return {"error": str(e)}


@router.post("/accounts")
async def create_account(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    try:
        principal = float(payload["principal_amount"])
        a = LoanAccount(
            account_number=gen_account_number(),
            application_id=payload.get("application_id") or None,
            customer_id=payload["customer_id"],
            branch_id=payload.get("branch_id") or None,
            loan_type=payload["loan_type"],
            principal_amount=principal,
            interest_rate=float(payload["interest_rate"]),
            tenure_months=int(payload["tenure_months"]),
            emi_amount=float(payload["emi_amount"]) if payload.get("emi_amount") else None,
            outstanding_balance=principal,
            disbursed_at=parse_date(payload.get("disbursed_at")),
            maturity_date=parse_date(payload.get("maturity_date")),
            status=payload.get("status", "active"),
        )
        db.add(a)
        await db.commit()
        await db.refresh(a)
        return {"account_id": str(a.account_id), "account_number": a.account_number}
    except Exception as e:
        return {"error": str(e)}


# ── Repayments ────────────────────────────────────────────────────────────────

@router.get("/repayments")
async def list_repayments(db: AsyncSession = Depends(get_db)):
    try:
        rows = (await db.execute(
            select(EmiRepayment).order_by(EmiRepayment.due_date.desc())
        )).scalars().all()
        accounts = {
            str(a.account_id): {
                "account_number": a.account_number, "loan_type": a.loan_type,
                "emi_amount": float(a.emi_amount) if a.emi_amount else None,
                "customer_id": str(a.customer_id), "interest_rate": float(a.interest_rate),
            }
            for a in (await db.execute(select(LoanAccount))).scalars().all()
        }
        customers = {
            str(c.customer_id): {"full_name": c.full_name}
            for c in (await db.execute(select(Customer))).scalars().all()
        }
        return [
            {
                "repayment_id": str(r.repayment_id),
                "account_id": str(r.account_id), "customer_id": str(r.customer_id),
                "emi_number": r.emi_number, "due_date": str(r.due_date) if r.due_date else None,
                "paid_date": str(r.paid_date) if r.paid_date else None,
                "emi_amount": float(r.emi_amount), "principal_component": float(r.principal_component),
                "interest_component": float(r.interest_component),
                "penalty_amount": float(r.penalty_amount) if r.penalty_amount else 0,
                "total_paid": float(r.total_paid) if r.total_paid else 0,
                "payment_mode": r.payment_mode, "status": r.status,
                "days_overdue": r.days_overdue or 0,
                # Autofill
                "account_number": accounts.get(str(r.account_id), {}).get("account_number"),
                "loan_type": accounts.get(str(r.account_id), {}).get("loan_type"),
                "customer_name": customers.get(str(r.customer_id), {}).get("full_name"),
            }
            for r in rows
        ]
    except Exception as e:
        return {"error": str(e)}


@router.post("/repayments")
async def create_repayment(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    try:
        r = EmiRepayment(
            account_id=payload["account_id"],
            customer_id=payload["customer_id"],
            emi_number=int(payload["emi_number"]),
            due_date=parse_date(payload.get("due_date")),
            paid_date=parse_date(payload.get("paid_date")),
            emi_amount=float(payload["emi_amount"]),
            principal_component=float(payload["principal_component"]),
            interest_component=float(payload["interest_component"]),
            penalty_amount=float(payload.get("penalty_amount") or 0),
            total_paid=float(payload["total_paid"]),
            payment_mode=payload.get("payment_mode", "online"),
            status=payload.get("status", "paid"),
            days_overdue=int(payload.get("days_overdue") or 0),
        )
        db.add(r)
        await db.commit()
        await db.refresh(r)
        return {"repayment_id": str(r.repayment_id)}
    except Exception as e:
        return {"error": str(e)}
