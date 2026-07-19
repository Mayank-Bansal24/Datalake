"""
JSON API routes for the Next.js frontend.
Handles POST with JSON body and enriched GET responses with autofill data.
"""
import random, string
from datetime import datetime, date, timedelta
from typing import Optional, Any, Dict
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
import pyarrow as pa
from ..iceberg_reader import _get_catalog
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


# ── Seed & Reset Endpoints ───────────────────────────────────────────────────

BRANCHES_SEED = [
    {"branch_name": "Andheri West Branch",    "city": "Mumbai",    "region": "West",  "ifsc_code": "LOAN0001001", "address": "Link Road, Andheri West"},
    {"branch_name": "Connaught Place Branch", "city": "New Delhi", "region": "North", "ifsc_code": "LOAN0002001", "address": "CP Inner Circle, New Delhi"},
    {"branch_name": "Whitefield Branch",      "city": "Bengaluru", "region": "South", "ifsc_code": "LOAN0003001", "address": "ITPL Main Road, Whitefield"},
    {"branch_name": "Park Street Branch",     "city": "Kolkata",   "region": "East",  "ifsc_code": "LOAN0004001", "address": "23 Park Street, Kolkata"},
    {"branch_name": "Banjara Hills Branch",   "city": "Hyderabad", "region": "South", "ifsc_code": "LOAN0005001", "address": "Road No. 12, Banjara Hills"},
    {"branch_name": "Navrangpura Branch",     "city": "Ahmedabad", "region": "West",  "ifsc_code": "LOAN0006001", "address": "CG Road, Navrangpura"},
    {"branch_name": "T Nagar Branch",         "city": "Chennai",   "region": "South", "ifsc_code": "LOAN0007001", "address": "Usman Road, T Nagar"},
    {"branch_name": "Koregaon Park Branch",   "city": "Pune",      "region": "West",  "ifsc_code": "LOAN0008001", "address": "North Main Road, Koregaon Park"},
]

OFFICERS_TEMPLATE = [
    ("Priya Mehta",            "Junior Officer"),
    ("Arjun Sharma",           "Senior Officer"),
    ("Kavita Reddy",           "Manager"),
    ("Rohan Gupta",            "Junior Officer"),
    ("Sneha Patel",            "Senior Officer"),
    ("Vikram Nair",            "Manager"),
    ("Ananya Krishnamurthy",   "Senior Officer"),
    ("Deepak Srivastava",      "Junior Officer"),
]

CUSTOMERS_DATA = [
    ("Rajesh Kumar Sharma",  780, 1800000, "verified", "RJKS1234A", "rajesh.sharma@email.com",   "9876543210", "Mumbai",    "Maharashtra"),
    ("Anita Desai",          720, 1200000, "verified", "ANTI5678B", "anita.desai@email.com",     "9765432109", "New Delhi", "Delhi"),
    ("Suresh Narayanan",     690, 950000,  "verified", "SRSH9012C", "suresh.n@email.com",        "9654321098", "Bengaluru", "Karnataka"),
    ("Pooja Agarwal",        650, 850000,  "pending",  "PJAG3456D", "pooja.agarwal@email.com",   "9543210987", "Kolkata",   "West Bengal"),
    ("Mohammed Ali Khan",    760, 2200000, "verified", "MDAK7890E", "m.alikhan@email.com",       "9432109876", "Hyderabad", "Telangana"),
    ("Divya Krishnamurthy",  810, 3500000, "verified", "DVKR1234F", "divya.k@email.com",         "9321098765", "Chennai",   "Tamil Nadu"),
    ("Amit Joshi",           540, 750000,  "pending",  "AMTJ5678G", "amit.joshi@email.com",      "9210987654", "Ahmedabad", "Gujarat"),
    ("Sunita Rao",           700, 1100000, "verified", "SNTR9012H", "sunita.rao@email.com",      "9109876543", "Pune",      "Maharashtra"),
    ("Kiran Malhotra",       620, 900000,  "pending",  "KRMH3456I", "kiran.m@email.com",         "9098765432", "Mumbai",    "Maharashtra"),
    ("Lakshmi Venkatesh",    790, 2800000, "verified", "LKVK7890J", "lakshmi.v@email.com",       "8987654321", "Bengaluru", "Karnataka"),
    ("Deepak Srivastava",    450, 600000,  "rejected", "DPSR1234K", "deepak.sriv@email.com",     "8876543210", "New Delhi", "Delhi"),
    ("Nisha Kapoor",         730, 1600000, "verified", "NSKP5678L", "nisha.kapoor@email.com",    "8765432109", "Hyderabad", "Telangana"),
    ("Arun Mehrotra",        770, 2100000, "verified", "ARNM9012M", "arun.m@email.com",          "8654321098", "Chennai",   "Tamil Nadu"),
    ("Preethi Subramanian",  640, 820000,  "verified", "PRTS3456N", "preethi.s@email.com",       "8543210987", "Kolkata",   "West Bengal"),
    ("Ravi Teja Reddy",      715, 1350000, "verified", "RVTR7890O", "raviteja.r@email.com",      "8432109876", "Hyderabad", "Telangana"),
]

LOAN_TYPES     = ["home_loan", "personal_loan", "business_loan", "education_loan", "vehicle_loan"]

def calc_emi_val(principal: float, annual_rate: float, months: int) -> float:
    r = annual_rate / (12 * 100)
    if r == 0:
        return principal / months
    return principal * r * (1 + r) ** months / ((1 + r) ** months - 1)


@router.post("/reset")
async def reset_data(db: AsyncSession = Depends(get_db)):
    try:
        # 1. Truncate operational Postgres tables in dependency order
        await db.execute(text("TRUNCATE TABLE emi_repayments, loan_accounts, loan_applications, customers, loan_officers, branches CASCADE;"))
        await db.commit()
        
        # 2. Overwrite Iceberg tables with empty Arrow tables (preserves schemas, triggers no crash in stream)
        catalog = _get_catalog()
        iceberg_tables = [
            "bronze.cdc_branches", "bronze.cdc_customers", "bronze.cdc_loan_officers",
            "bronze.cdc_loan_applications", "bronze.cdc_loan_accounts", "bronze.cdc_emi_repayments",
            "silver.branches", "silver.customers", "silver.loan_officers",
            "silver.loan_applications", "silver.loan_accounts", "silver.emi_repayments",
            "gold.portfolio_summary", "gold.branch_performance", "gold.application_funnel",
            "gold.repayment_health", "gold.customer_credit_profile", "gold.monthly_disbursements"
        ]
        
        reset_count = 0
        errors = []
        if catalog is None:
            errors.append("Iceberg catalog could not be loaded (check credentials & network connection)")
        else:
            import time
            for table_name in iceberg_tables:
                try:
                    tbl = catalog.load_table(table_name)
                    now_millis = int(time.time() * 1000)
                    
                    # 1. Overwrite with empty Table
                    empty_table = pa.Table.from_batches([], schema=tbl.schema())
                    tbl.overwrite(empty_table)
                    
                    # 2. Expire all old snapshots (older than the overwrite snapshot we just created)
                    tbl.expire_snapshots(older_than_timestamp_millis=now_millis)
                    reset_count += 1
                except Exception as e:
                    # Capture actual error unless it is a standard table-not-found error (expected for brand new tables)
                    err_str = str(e)
                    if "NoSuchTableError" not in err_str and "not found" not in err_str.lower():
                        errors.append(f"Reset failed for {table_name}: {err_str}")
        
        return {
            "status": "ok",
            "message": f"Successfully truncated PostgreSQL and reset {reset_count} Iceberg tables.",
            "errors": errors if errors else None
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.post("/seed")
async def seed_data(db: AsyncSession = Depends(get_db)):
    try:
        # 1. Create branches
        branches = []
        for b in BRANCHES_SEED:
            branch = Branch(
                branch_name=b["branch_name"],
                city=b["city"],
                region=b["region"],
                ifsc_code=b["ifsc_code"],
                address=b.get("address"),
                phone=b.get("phone")
            )
            db.add(branch)
            branches.append(branch)
        await db.commit()
        for branch in branches:
            await db.refresh(branch)

        # 2. Create Loan Officers
        officers = []
        for i, (name, designation) in enumerate(OFFICERS_TEMPLATE):
            branch = branches[i % len(branches)]
            officer = LoanOfficer(
                employee_id=gen_code("EMP"),
                full_name=name,
                email=name.lower().replace(" ", ".") + "@loanlake.in",
                phone=f"98{random.randint(10000000, 99999999)}",
                designation=designation,
                branch_id=branch.branch_id,
                joined_at=date.today() - timedelta(days=random.randint(180, 1800))
            )
            db.add(officer)
            officers.append(officer)
        await db.commit()
        for officer in officers:
            await db.refresh(officer)

        # 3. Create Customers
        customers = []
        for full_name, score, income, kyc, pan, email, phone, city, state in CUSTOMERS_DATA:
            branch = random.choice(branches)
            dob = date.today() - timedelta(days=random.randint(25*365, 55*365))
            customer = Customer(
                customer_code=gen_code("CUST"),
                full_name=full_name,
                date_of_birth=dob,
                gender=random.choice(["M", "F"]),
                pan_number=pan.upper(),
                aadhar_number="".join(random.choices(string.digits, k=12)),
                email=email,
                phone=phone,
                address=f"{random.randint(1, 999)}, Example Street",
                city=city,
                state=state,
                pincode="".join(random.choices(string.digits, k=6)),
                annual_income=income,
                credit_score=score,
                kyc_status=kyc,
                branch_id=branch.branch_id
            )
            db.add(customer)
            customers.append(customer)
        await db.commit()
        for customer in customers:
            await db.refresh(customer)

        # 4. Create applications
        applications = []
        n_apps = 0
        statuses_cycle = (["applied"] * 3 + ["under_review"] * 2 + ["approved"] * 3 + ["rejected"] + ["disbursed"] * 2)
        
        LOAN_PURPOSES  = {
            "home_loan":      ["Purchase of flat in metro city", "Construction of house", "Home extension"],
            "personal_loan":  ["Medical emergency", "Wedding expenses", "Travel and leisure", "Debt consolidation"],
            "business_loan":  ["Working capital requirement", "Equipment purchase", "Business expansion"],
            "education_loan": ["MBA from IIM", "Engineering degree", "Study abroad — MS program"],
            "vehicle_loan":   ["Purchase of sedan car", "Commercial vehicle purchase", "Two-wheeler purchase"],
        }
        LOAN_RATES     = {"home_loan": 8.5, "personal_loan": 13.5, "business_loan": 12.0, "education_loan": 9.5, "vehicle_loan": 10.5}
        LOAN_TENURES   = {"home_loan": [120, 180, 240, 300], "personal_loan": [24, 36, 48, 60], "business_loan": [36, 48, 60, 84], "education_loan": [60, 84, 96, 120], "vehicle_loan": [36, 48, 60]}
        LOAN_AMOUNTS   = {"home_loan": (1500000, 8000000), "personal_loan": (200000, 1000000), "business_loan": (500000, 3000000), "education_loan": (300000, 2000000), "vehicle_loan": (300000, 1500000)}

        for i, customer in enumerate(customers):
            n_loans = random.randint(1, 3)
            for _ in range(n_loans):
                lt = random.choice(LOAN_TYPES)
                lo, hi = LOAN_AMOUNTS[lt]
                amount = random.randint(lo // 50000, hi // 50000) * 50000
                tenure = random.choice(LOAN_TENURES[lt])
                branch = branches[i % len(branches)]
                officer = random.choice(officers) if officers else None
                status = statuses_cycle[(i + n_apps) % len(statuses_cycle)]
                
                app = LoanApplication(
                    application_number=gen_app_number(),
                    customer_id=customer.customer_id,
                    officer_id=officer.officer_id if officer else None,
                    branch_id=branch.branch_id,
                    loan_type=lt,
                    amount_requested=amount,
                    tenure_months=tenure,
                    purpose=random.choice(LOAN_PURPOSES[lt]),
                    status=status
                )
                db.add(app)
                applications.append(app)
                n_apps += 1
        await db.commit()
        for app in applications:
            await db.refresh(app)

        # 5. Create Accounts & repayments
        accounts_created = 0
        disbursed_apps = [a for a in applications if a.status in ("approved", "disbursed")]
        
        for app in disbursed_apps[:10]: # cap at 10 for demo
            rate = LOAN_RATES.get(app.loan_type, 12.0)
            principal = app.amount_requested
            tenure = app.tenure_months
            emi = round(calc_emi_val(principal, rate, tenure), 2)
            disbursed_at = date.today() - timedelta(days=random.randint(30, 365))
            maturity_date = disbursed_at + timedelta(days=tenure * 30)
            
            acc = LoanAccount(
                application_id=app.application_id,
                customer_id=app.customer_id,
                branch_id=app.branch_id,
                loan_type=app.loan_type,
                principal_amount=principal,
                interest_rate=rate,
                tenure_months=tenure,
                emi_amount=emi,
                disbursed_at=datetime.combine(disbursed_at, datetime.min.time()),
                maturity_date=maturity_date,
                outstanding_balance=principal,
                total_paid=0,
                status="active"
            )
            db.add(acc)
            await db.commit()
            await db.refresh(acc)
            accounts_created += 1

            # EMI history
            months_elapsed = max(1, (date.today() - disbursed_at).days // 30)
            emis_to_create = min(months_elapsed, 6)
            
            remaining = float(principal)
            monthly_rate = rate / (12 * 100)
            
            for emi_num in range(1, emis_to_create + 1):
                interest_comp = round(remaining * monthly_rate, 2)
                principal_comp = round(emi - interest_comp, 2)
                remaining = max(0, remaining - principal_comp)
                
                due_date = disbursed_at + timedelta(days=emi_num * 30)
                is_late = random.random() < 0.15
                days_overdue = random.randint(1, 30) if is_late else 0
                penalty = round(emi * 0.02 * days_overdue / 30, 2) if is_late else 0
                paid_date = due_date + timedelta(days=days_overdue)
                status = "late" if is_late else "paid"
                
                rep = EmiRepayment(
                    account_id=acc.account_id,
                    customer_id=app.customer_id,
                    emi_number=emi_num,
                    due_date=due_date,
                    paid_date=paid_date,
                    emi_amount=emi,
                    principal_component=principal_comp,
                    interest_component=interest_comp,
                    penalty_amount=penalty,
                    total_paid=round(emi + penalty, 2),
                    payment_mode=random.choice(["online", "neft", "upi", "cash"]),
                    status=status,
                    days_overdue=days_overdue
                )
                db.add(rep)
        
        await db.commit()
        return {
            "status": "ok",
            "message": f"Successfully seeded PostgreSQL tables. Created {accounts_created} active accounts and EMIs."
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}
