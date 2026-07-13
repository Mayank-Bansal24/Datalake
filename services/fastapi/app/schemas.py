import random
import string
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel


def random_digits(n: int) -> str:
    return "".join(random.choices(string.digits, k=n))


def gen_customer_code() -> str:
    return f"CUST{random_digits(6)}"


def gen_application_number() -> str:
    return f"APP{datetime.now().strftime('%Y%m%d')}{random_digits(4)}"


def gen_account_number() -> str:
    return f"ACC{datetime.now().strftime('%Y%m%d')}{random_digits(4)}"


class BranchCreate(BaseModel):
    branch_name: str
    city: str
    region: str
    ifsc_code: str
    address: Optional[str] = ""
    phone: Optional[str] = ""


class OfficerCreate(BaseModel):
    employee_id: str
    full_name: str
    email: str
    phone: Optional[str] = ""
    designation: str
    branch_id: str
    joined_at: date


class CustomerCreate(BaseModel):
    customer_code: Optional[str] = None
    full_name: str
    date_of_birth: date
    gender: Optional[str] = ""
    pan_number: str
    aadhar_number: Optional[str] = ""
    email: str
    phone: str
    address: Optional[str] = ""
    city: Optional[str] = ""
    state: Optional[str] = ""
    pincode: Optional[str] = ""
    annual_income: Optional[float] = None
    credit_score: Optional[int] = None
    kyc_status: Optional[str] = "pending"
    branch_id: Optional[str] = None


class LoanApplicationCreate(BaseModel):
    application_number: Optional[str] = None
    customer_id: str
    officer_id: Optional[str] = None
    branch_id: str
    loan_type: str
    amount_requested: float
    tenure_months: int
    purpose: Optional[str] = ""


class ApplicationStatusUpdate(BaseModel):
    status: str
    rejection_reason: Optional[str] = ""


class LoanAccountCreate(BaseModel):
    application_id: str
    interest_rate: float
    emi_amount: float
    maturity_date: date


class EmiRepaymentCreate(BaseModel):
    account_id: str
    customer_id: str
    emi_number: int
    due_date: date
    paid_date: Optional[date] = None
    emi_amount: float
    principal_component: Optional[float] = None
    interest_component: Optional[float] = None
    penalty_amount: Optional[float] = 0.0
    total_paid: Optional[float] = None
    payment_mode: Optional[str] = ""
    status: str
    days_overdue: Optional[int] = 0
