"""
seed_init.py — One-time seed data container for Docker init.
Posts realistic loan data via the JSON API endpoints.
Runs once, exits 0 on success. Docker restart: "no" prevents reruns.
"""

import sys
import time
import random
import string
import json
import os
import requests
from datetime import date, timedelta

BASE_URL = os.getenv("FASTAPI_URL", "http://fastapi:8000")
TIMEOUT = 30


def jpost(path: str, data: dict) -> dict:
    """POST JSON to FastAPI."""
    try:
        r = requests.post(f"{BASE_URL}{path}", json=data, timeout=TIMEOUT)
        if r.status_code in (200, 201):
            return {"ok": True, "data": r.json()}
        return {"ok": False, "status": r.status_code, "body": r.text[:300]}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def jget(path: str) -> list:
    try:
        r = requests.get(f"{BASE_URL}{path}", timeout=TIMEOUT)
        return r.json() if r.ok else []
    except Exception:
        return []


def wait_for_api():
    print("[INIT] Waiting for FastAPI to be ready...", flush=True)
    for attempt in range(60):
        try:
            r = requests.get(f"{BASE_URL}/health", timeout=5)
            if r.status_code == 200:
                print("[INIT] FastAPI is ready!", flush=True)
                return
        except Exception:
            pass
        print(f"[INIT] Attempt {attempt + 1}/60 — retrying in 3s...", flush=True)
        time.sleep(3)
    print("[INIT] FastAPI not ready after 3 minutes. Exiting.", flush=True)
    sys.exit(1)


def gen(prefix, n=6):
    return prefix + "".join(random.choices(string.digits, k=n))


# ── Seed Data ─────────────────────────────────────────────────────────────────

BRANCHES = [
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


def calc_emi(principal, annual_rate, months):
    r = annual_rate / (12 * 100)
    if r == 0:
        return principal / months
    return principal * r * (1 + r) ** months / ((1 + r) ** months - 1)


def main():
    wait_for_api()

    # ── 1. Branches ────────────────────────────────────────────────────────────
    print("\n[1/6] Creating branches...", flush=True)
    existing_branches = jget("/api/branches")
    existing_names = {b["branch_name"] for b in existing_branches}
    created_branches = list(existing_branches)

    for b in BRANCHES:
        if b["branch_name"] in existing_names:
            print(f"  [SKIP] {b['branch_name']} already exists", flush=True)
            continue
        res = jpost("/api/branches", b)
        if res["ok"]:
            created_branches.append(res["data"])
            print(f"  [OK] {b['branch_name']}", flush=True)
        else:
            print(f"  [FAIL] {b['branch_name']}: {res}", flush=True)

    all_branches = jget("/api/branches")
    print(f"  → {len(all_branches)} branches available", flush=True)

    # ── 2. Officers ────────────────────────────────────────────────────────────
    print("\n[2/6] Creating loan officers...", flush=True)
    existing_officers = jget("/api/officers")
    existing_officer_names = {o["full_name"] for o in existing_officers}

    for i, (name, designation) in enumerate(OFFICERS_TEMPLATE):
        if name in existing_officer_names:
            print(f"  [SKIP] {name}", flush=True)
            continue
        branch = all_branches[i % len(all_branches)]
        payload = {
            "employee_id": gen("EMP"),
            "full_name": name,
            "email": name.lower().replace(" ", ".") + "@loanlake.in",
            "phone": f"98{random.randint(10000000, 99999999)}",
            "designation": designation,
            "branch_id": branch["branch_id"],
            "joined_at": str(date.today() - timedelta(days=random.randint(180, 1800))),
        }
        res = jpost("/api/officers", payload)
        if res["ok"]:
            print(f"  [OK] {name} ({designation})", flush=True)
        else:
            print(f"  [FAIL] {name}: {res}", flush=True)

    all_officers = jget("/api/officers")
    print(f"  → {len(all_officers)} officers available", flush=True)

    # ── 3. Customers ───────────────────────────────────────────────────────────
    print("\n[3/6] Creating customers...", flush=True)
    existing_customers = jget("/api/customers")
    existing_pans = {c["pan_number"] for c in existing_customers if c.get("pan_number")}

    for full_name, score, income, kyc, pan, email, phone, city, state in CUSTOMERS_DATA:
        if pan in existing_pans:
            print(f"  [SKIP] {full_name} (PAN exists)", flush=True)
            continue
        branch = random.choice(all_branches)
        dob = date.today() - timedelta(days=random.randint(25*365, 55*365))
        payload = {
            "full_name": full_name,
            "date_of_birth": str(dob),
            "gender": random.choice(["M", "F"]),
            "pan_number": pan,
            "aadhar_number": "".join(random.choices(string.digits, k=12)),
            "email": email,
            "phone": phone,
            "address": f"{random.randint(1, 999)}, Example Street",
            "city": city,
            "state": state,
            "pincode": "".join(random.choices(string.digits, k=6)),
            "annual_income": income,
            "credit_score": score,
            "kyc_status": kyc,
            "branch_id": branch["branch_id"],
        }
        res = jpost("/api/customers", payload)
        if res["ok"]:
            print(f"  [OK] {full_name} (score: {score})", flush=True)
        else:
            print(f"  [FAIL] {full_name}: {res}", flush=True)

    all_customers = jget("/api/customers")
    print(f"  → {len(all_customers)} customers available", flush=True)

    # ── 4. Loan Applications ───────────────────────────────────────────────────
    print("\n[4/6] Creating loan applications...", flush=True)
    n_apps = 0
    statuses_cycle = (["applied"] * 3 + ["under_review"] * 2 + ["approved"] * 3 + ["rejected"] + ["disbursed"] * 2)

    for i, customer in enumerate(all_customers):
        n_loans = random.randint(1, 3)
        for _ in range(n_loans):
            lt = random.choice(LOAN_TYPES)
            lo, hi = LOAN_AMOUNTS[lt]
            amount = random.randint(lo // 50000, hi // 50000) * 50000
            tenure = random.choice(LOAN_TENURES[lt])
            branch = all_branches[i % len(all_branches)]
            officer = random.choice(all_officers) if all_officers else None
            status = statuses_cycle[(i + n_apps) % len(statuses_cycle)]

            payload = {
                "customer_id": customer["customer_id"],
                "officer_id": officer["officer_id"] if officer else None,
                "branch_id": branch["branch_id"],
                "loan_type": lt,
                "amount_requested": amount,
                "tenure_months": tenure,
                "purpose": random.choice(LOAN_PURPOSES[lt]),
                "status": status,
            }
            res = jpost("/api/applications", payload)
            if res["ok"]:
                n_apps += 1
                print(f"  [OK] {lt} ₹{amount:,} — {tenure}mo [{status}]", flush=True)
            else:
                print(f"  [FAIL] {res}", flush=True)

    all_applications = jget("/api/applications")
    print(f"  → {len(all_applications)} applications total", flush=True)

    # ── 5. Loan Accounts + EMI Repayments ─────────────────────────────────────
    print("\n[5/6] Creating loan accounts and EMI repayments...", flush=True)
    disbursed_apps = [a for a in all_applications if a["status"] in ("approved", "disbursed")]
    existing_accounts = jget("/api/accounts")
    existing_app_ids = {a.get("application_id") for a in existing_accounts}

    accounts_created = 0
    emis_created = 0

    for app in disbursed_apps[:10]:  # cap at 10 accounts for demo
        if app["application_id"] in existing_app_ids:
            continue

        rate = LOAN_RATES.get(app["loan_type"], 12.0)
        principal = app["amount_requested"]
        tenure = app["tenure_months"]
        emi = round(calc_emi(principal, rate, tenure), 2)
        disbursed_at = date.today() - timedelta(days=random.randint(30, 365))
        maturity_date = disbursed_at + timedelta(days=tenure * 30)

        acc_payload = {
            "application_id": app["application_id"],
            "customer_id": app["customer_id"],
            "branch_id": app["branch_id"],
            "loan_type": app["loan_type"],
            "principal_amount": principal,
            "interest_rate": rate,
            "tenure_months": tenure,
            "emi_amount": emi,
            "disbursed_at": str(disbursed_at),
            "maturity_date": str(maturity_date),
            "status": "active",
        }
        acc_res = jpost("/api/accounts", acc_payload)
        if not acc_res["ok"]:
            print(f"  [FAIL] Account: {acc_res}", flush=True)
            continue

        account_id = acc_res["data"]["account_id"]
        accounts_created += 1
        print(f"  [OK] Account: {app['loan_type']} ₹{principal:,} @ {rate}% | EMI ₹{emi:,.0f}", flush=True)

        # Generate EMI repayment history
        months_elapsed = max(1, (date.today() - disbursed_at).days // 30)
        emis_to_create = min(months_elapsed, 6)  # max 6 months of history

        remaining = float(principal)
        monthly_rate = rate / (12 * 100)

        for emi_num in range(1, emis_to_create + 1):
            interest_comp = round(remaining * monthly_rate, 2)
            principal_comp = round(emi - interest_comp, 2)
            remaining = max(0, remaining - principal_comp)

            due_date = disbursed_at + timedelta(days=emi_num * 30)
            is_late = random.random() < 0.15  # 15% late payment rate
            days_overdue = random.randint(1, 30) if is_late else 0
            penalty = round(emi * 0.02 * days_overdue / 30, 2) if is_late else 0
            paid_date = due_date + timedelta(days=days_overdue)
            status = "late" if is_late else "paid"

            emi_payload = {
                "account_id": account_id,
                "customer_id": app["customer_id"],
                "emi_number": emi_num,
                "due_date": str(due_date),
                "paid_date": str(paid_date),
                "emi_amount": emi,
                "principal_component": principal_comp,
                "interest_component": interest_comp,
                "penalty_amount": penalty,
                "total_paid": round(emi + penalty, 2),
                "payment_mode": random.choice(["online", "neft", "upi", "cash"]),
                "status": status,
                "days_overdue": days_overdue,
            }
            emi_res = jpost("/api/repayments", emi_payload)
            if emi_res["ok"]:
                emis_created += 1

    print(f"  → {accounts_created} accounts | {emis_created} EMI records", flush=True)

    # ── Summary ────────────────────────────────────────────────────────────────
    print("\n" + "=" * 60, flush=True)
    print("Seeding complete!", flush=True)
    print("=" * 60, flush=True)
    final_branches = jget("/api/branches")
    final_customers = jget("/api/customers")
    final_officers  = jget("/api/officers")
    final_apps      = jget("/api/applications")
    final_accounts  = jget("/api/accounts")
    print(f"  Branches:     {len(final_branches)}", flush=True)
    print(f"  Officers:     {len(final_officers)}", flush=True)
    print(f"  Customers:    {len(final_customers)}", flush=True)
    print(f"  Applications: {len(final_apps)}", flush=True)
    print(f"  Accounts:     {len(final_accounts)}", flush=True)
    print(f"  EMI Records:  {emis_created}", flush=True)
    print("\nCDC Pipeline: PostgreSQL -> Debezium -> Kafka -> Spark -> Iceberg", flush=True)
    print("Access frontend at http://localhost:3000", flush=True)
    sys.exit(0)


if __name__ == "__main__":
    main()
