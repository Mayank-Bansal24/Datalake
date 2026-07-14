"""
seed_data.py — Generates realistic loan services data into PostgreSQL via FastAPI REST API.

This triggers CDC (Debezium → Kafka → Spark → Iceberg) for the full pipeline demo.

Usage:
    pip install requests
    python scripts/seed_data.py
"""

import sys
import time
import random
import string
import requests
from datetime import date, timedelta

BASE_URL = "http://127.0.0.1:8000"
TIMEOUT  = 30


def post(path: str, data: dict) -> dict:
    """POST form data to FastAPI and return response JSON (or text on error)."""
    try:
        r = requests.post(f"{BASE_URL}{path}", data=data, timeout=TIMEOUT,
                          allow_redirects=False)
        if r.status_code in (200, 201, 303):
            return {"ok": True}
        return {"ok": False, "status": r.status_code, "body": r.text[:200]}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def get(path: str) -> list | dict:
    try:
        r = requests.get(f"{BASE_URL}{path}", timeout=TIMEOUT)
        return r.json()
    except Exception as e:
        print(f"  GET {path} failed: {e}")
        return []


def rand_pan():
    letters = "".join(random.choices(string.ascii_uppercase, k=5))
    digits  = "".join(random.choices(string.digits, k=4))
    last    = random.choice(string.ascii_uppercase)
    return f"{letters}{digits}{last}"


def rand_ifsc():
    bank = random.choice(["SBIN","HDFC","ICIC","AXIS","KOTAK","YESB","UBIN"])
    return f"{bank}0{random.randint(100000, 999999)}"


def rand_date(start: date, end: date) -> str:
    delta = (end - start).days
    return str(start + timedelta(days=random.randint(0, delta)))


print("=" * 60)
print("Loan Services Data Lake -- Seed Script")
print("=" * 60)

# ─── 1. Wait for FastAPI ──────────────────────────────────────────────────
print("\n[1/6] Waiting for FastAPI to be ready ...")
for i in range(30):
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=5)
        if r.status_code == 200:
            print("  [OK] FastAPI is ready")
            break
    except Exception:
        pass
    time.sleep(2)
    print(f"  ... retrying ({i+1}/30)")
else:
    print("  [FAIL] FastAPI not reachable. Is docker-compose running?")
    sys.exit(1)

# ─── 2. Branches ──────────────────────────────────────────────────────────
print("\n[2/6] Creating branches ...")
BRANCHES = [
    {"branch_name": "Andheri West Branch",   "city": "Mumbai",    "region": "West",
     "ifsc_code": rand_ifsc(), "address": "SV Road, Andheri West", "phone": "022-28001234"},
    {"branch_name": "Connaught Place Branch", "city": "New Delhi", "region": "North",
     "ifsc_code": rand_ifsc(), "address": "Block A, CP", "phone": "011-23451234"},
    {"branch_name": "Whitefield Branch",      "city": "Bengaluru", "region": "South",
     "ifsc_code": rand_ifsc(), "address": "ITPL Main Rd", "phone": "080-67891234"},
    {"branch_name": "Park Street Branch",     "city": "Kolkata",   "region": "East",
     "ifsc_code": rand_ifsc(), "address": "17 Park Street", "phone": "033-22231234"},
    {"branch_name": "Banjara Hills Branch",   "city": "Hyderabad", "region": "South",
     "ifsc_code": rand_ifsc(), "address": "Road No 12, BH", "phone": "040-23451234"},
    {"branch_name": "Navrangpura Branch",     "city": "Ahmedabad", "region": "West",
     "ifsc_code": rand_ifsc(), "address": "CG Road, Navrangpura", "phone": "079-26561234"},
]

for b in BRANCHES:
    result = post("/branches", b)
    status_label = "[OK]" if result["ok"] else "[FAIL]"
    print(f"  {status_label} {b['branch_name']}")

time.sleep(1)
branches = get("/api/branches")
if not branches:
    print("  [FAIL] No branches created -- cannot continue")
    sys.exit(1)
branch_ids = [b["branch_id"] for b in branches]
print(f"  -> {len(branch_ids)} branches available")

# ─── 3. Loan Officers ─────────────────────────────────────────────────────
print("\n[3/6] Creating loan officers ...")
OFFICERS_DATA = [
    ("Priya Mehta",       "priya.mehta@loanbank.com",     "Junior Officer"),
    ("Arjun Sharma",      "arjun.sharma@loanbank.com",    "Senior Officer"),
    ("Kavita Reddy",      "kavita.reddy@loanbank.com",    "Manager"),
    ("Rohan Gupta",       "rohan.gupta@loanbank.com",     "Junior Officer"),
    ("Sneha Patel",       "sneha.patel@loanbank.com",     "Senior Officer"),
    ("Vikram Nair",       "vikram.nair@loanbank.com",     "Manager"),
]
emp_num = 100
for name, email, desig in OFFICERS_DATA:
    branch_id = random.choice(branch_ids)
    emp_num += 1
    result = post("/officers", {
        "employee_id": f"EMP{emp_num}",
        "full_name": name,
        "email": email,
        "phone": f"98{random.randint(10000000, 99999999)}",
        "designation": desig,
        "branch_id": branch_id,
        "joined_at": rand_date(date(2018, 1, 1), date(2023, 12, 31)),
    })
    status_label = "[OK]" if result["ok"] else "[FAIL]"
    print(f"  {status_label} {name} ({desig})")

officers = get("/api/officers")
officer_ids = [o["officer_id"] for o in officers] if officers else []
print(f"  -> {len(officer_ids)} officers available")

# ─── 4. Customers ─────────────────────────────────────────────────────────
print("\n[4/6] Creating customers ...")
CUSTOMERS = [
    ("Rajesh Kumar Sharma",  "rajesh.sharma@gmail.com",  "1982-05-12", 780, 1200000, "Male"),
    ("Anita Desai",          "anita.desai@yahoo.com",    "1990-08-25", 720, 850000,  "Female"),
    ("Suresh Narayanan",     "suresh.n@outlook.com",     "1978-03-10", 690, 1500000, "Male"),
    ("Pooja Agarwal",        "pooja.agr@gmail.com",      "1995-11-30", 650, 600000,  "Female"),
    ("Mohammed Ali Khan",    "mali.khan@email.com",      "1985-07-22", 760, 2000000, "Male"),
    ("Divya Krishnamurthy",  "divya.k@gmail.com",        "1992-04-15", 810, 1800000, "Female"),
    ("Amit Joshi",           "amit.joshi@company.com",   "1980-09-08", 540, 750000,  "Male"),
    ("Sunita Rao",           "sunita.rao@gmail.com",     "1988-12-20", 700, 950000,  "Female"),
    ("Kiran Malhotra",       "kiran.m@gmail.com",        "1975-06-05", 620, 2500000, "Male"),
    ("Lakshmi Venkatesh",    "lakshmi.v@email.com",      "1993-02-18", 790, 1100000, "Female"),
    ("Deepak Srivastava",    "deepak.sri@gmail.com",     "1987-10-28", 450, 500000,  "Male"),
    ("Nisha Kapoor",         "nisha.kap@gmail.com",      "1996-07-07", 730, 700000,  "Female"),
]

CITIES  = ["Mumbai", "Delhi", "Bengaluru", "Kolkata", "Hyderabad", "Ahmedabad", "Pune", "Chennai"]
STATES  = {"Mumbai": "Maharashtra", "Delhi": "Delhi", "Bengaluru": "Karnataka",
           "Kolkata": "West Bengal", "Hyderabad": "Telangana", "Ahmedabad": "Gujarat",
           "Pune": "Maharashtra", "Chennai": "Tamil Nadu"}

for name, email, dob, score, income, gender in CUSTOMERS:
    city = random.choice(CITIES)
    result = post("/customers", {
        "full_name": name,
        "date_of_birth": dob,
        "gender": gender,
        "pan_number": rand_pan(),
        "aadhar_number": "".join(random.choices(string.digits, k=12)),
        "email": email,
        "phone": f"9{random.randint(100000000, 999999999)}",
        "address": f"{random.randint(1, 500)} Main Street",
        "city": city,
        "state": STATES.get(city, "Unknown"),
        "pincode": str(random.randint(100000, 999999)),
        "annual_income": income,
        "credit_score": score,
        "kyc_status": random.choice(["verified", "verified", "pending"]),
        "branch_id": random.choice(branch_ids),
    })
    status_label = "[OK]" if result["ok"] else "[FAIL]"
    print(f"  {status_label} {name} (score: {score})")

customers = get("/api/customers")
customer_ids = [c["customer_id"] for c in customers] if customers else []
print(f"  -> {len(customer_ids)} customers available")

# ─── 5. Loan Applications ─────────────────────────────────────────────────
print("\n[5/6] Creating loan applications ...")
LOAN_CONFIGS = [
    ("Home Loan",       1500000, 4500000, 120, 300, "Purchase of residential property"),
    ("Personal Loan",   100000,  800000,  24,  60,  "Debt consolidation and personal needs"),
    ("Car Loan",        300000,  1500000, 36,  84,  "Purchase of new vehicle"),
    ("Education Loan",  200000,  2000000, 60,  120, "Higher education expenses"),
]

STATUSES = [
    "applied", "under_review", "approved", "approved", "approved",
    "rejected", "active", "active", "closed", "defaulted",
]

application_ids = []
for i, customer_id in enumerate(customer_ids[:10]):
    loan_type, min_amt, max_amt, min_t, max_t, purpose = random.choice(LOAN_CONFIGS)
    amount   = random.randint(min_amt // 10000, max_amt // 10000) * 10000
    tenure   = random.choice([t for t in range(min_t, max_t + 1, 12)])
    branch_id = random.choice(branch_ids)
    officer_id = random.choice(officer_ids) if officer_ids else ""
    status = STATUSES[i % len(STATUSES)]

    result = post("/applications", {
        "customer_id": customer_id,
        "officer_id": officer_id,
        "branch_id": branch_id,
        "loan_type": loan_type,
        "amount_requested": amount,
        "tenure_months": tenure,
        "purpose": purpose,
    })
    status_label = "[OK]" if result["ok"] else "[FAIL]"
    print(f"  {status_label} {loan_type} Rs {amount:,} -- {tenure}mo")

    # Simulate some additional apps per customer
    if random.random() > 0.5:
        loan_type2, min_amt2, max_amt2, min_t2, max_t2, purpose2 = random.choice(LOAN_CONFIGS)
        post("/applications", {
            "customer_id": customer_id,
            "officer_id": random.choice(officer_ids) if officer_ids else "",
            "branch_id": random.choice(branch_ids),
            "loan_type": loan_type2,
            "amount_requested": random.randint(min_amt2 // 10000, max_amt2 // 10000) * 10000,
            "tenure_months": random.choice([t for t in range(min_t2, max_t2 + 1, 12)]),
            "purpose": purpose2,
        })

time.sleep(1)
applications = get("/api/applications")
print(f"  -> {len(applications)} applications created")

# Move some to different statuses
for app in applications[:8]:
    status_seq = ["under_review", "approved"]
    for new_status in status_seq:
        requests.post(f"{BASE_URL}/applications/{app['application_id']}/status",
                      data={"status": new_status}, timeout=TIMEOUT, allow_redirects=False)

print(f"  -> Status updates applied")

# ─── 6. Accounts + EMIs ───────────────────────────────────────────────────
print("\n[6/6] Creating loan accounts and EMI repayments ...")

approved_apps = get("/api/applications?status=approved")
if not approved_apps:
    approved_apps = get("/api/applications")
    approved_apps = [a for a in approved_apps if a.get("status") in ("approved", "active")]

accounts_created = 0
emis_created = 0
for app in approved_apps[:5]:
    loan_type = app["loan_type"]
    principal = float(app["amount_requested"])
    tenure    = int(app["tenure_months"])
    rate_map  = {"Home Loan": 8.5, "Personal Loan": 13.5, "Car Loan": 10.5, "Education Loan": 9.0}
    rate      = rate_map.get(loan_type, 11.0)
    r_m       = rate / 1200
    emi       = round(principal * r_m * (1+r_m)**tenure / ((1+r_m)**tenure - 1), 2)
    maturity  = str((date.today() + timedelta(days=tenure * 30)).isoformat())

    result = post("/accounts", {
        "application_id": app["application_id"],
        "interest_rate": rate,
        "emi_amount": emi,
        "maturity_date": maturity,
    })
    if not result["ok"]:
        continue
    accounts_created += 1
    print(f"  [OK] Account: {loan_type} Rs {principal:,.0f} @ {rate}% | EMI Rs {emi:,.0f}")

# Load accounts and create EMI records
time.sleep(1)
accounts = get("/api/accounts")
account_map = {a["account_id"]: a for a in accounts} if accounts else {}

for account in accounts[:5]:
    tenure = account.get("tenure_months", 24)
    emi    = float(account.get("emi_amount", 5000))
    customer_id = account.get("customer_id")
    account_id  = account.get("account_id")
    principal   = float(account.get("principal_amount", 100000))
    rate        = float(account.get("interest_rate", 10)) / 1200

    outstanding = principal
    for emi_num in range(1, min(7, tenure + 1)):  # create 6 months of EMIs
        due = date.today() - timedelta(days=(6 - emi_num) * 30)
        interest_comp = round(outstanding * rate, 2)
        principal_comp = round(emi - interest_comp, 2)
        outstanding = max(0, round(outstanding - principal_comp, 2))

        # Realistic status
        if emi_num < 5:
            status  = random.choice(["on_time", "on_time", "on_time", "late"])
            penalty = round(random.uniform(0, 200), 2) if status == "late" else 0
            days_ov = random.randint(1, 10) if status == "late" else 0
            paid_dt = str(due + timedelta(days=days_ov))
        else:
            status  = random.choice(["on_time", "late", "defaulted"])
            penalty = round(random.uniform(200, 1000), 2) if status in ("late","defaulted") else 0
            days_ov = random.randint(5, 45) if status != "on_time" else 0
            paid_dt = str(due + timedelta(days=days_ov)) if status != "defaulted" else ""

        mode = random.choice(["NEFT","RTGS","UPI","Cheque","Auto-debit"])
        result = post("/repayments", {
            "account_id": account_id,
            "customer_id": customer_id,
            "emi_number": emi_num,
            "due_date": str(due),
            "paid_date": paid_dt,
            "emi_amount": emi,
            "principal_component": principal_comp,
            "interest_component": interest_comp,
            "penalty_amount": penalty,
            "total_paid": round(emi + penalty, 2) if status != "defaulted" else 0,
            "payment_mode": mode if status != "defaulted" else "",
            "status": status,
            "days_overdue": days_ov,
        })
        if result["ok"]:
            emis_created += 1

print(f"  [OK] {accounts_created} accounts | {emis_created} EMI records")

# ─── Summary ──────────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("Seeding complete!")
print("=" * 60)
print(f"  Branches:     {len(branches)}")
print(f"  Officers:     {len(officers)}")
print(f"  Customers:    {len(customers)}")
print(f"  Applications: {len(applications)}")
print(f"  Accounts:     {accounts_created}")
print(f"  EMI Records:  {emis_created}")
print()
print("CDC Pipeline will now propagate data:")
print("  PostgreSQL -> Debezium -> Kafka -> Spark (Bronze) -> Silver -> Gold")
print()
print("Access services:")
print("  FastAPI:       http://localhost:8000")
print("  Streamlit:     http://localhost:8501")
print("  Spark UI:      http://localhost:8080")
print("  MinIO Console: http://localhost:9001")
print("  Kafka Connect: http://localhost:8083/connectors")
