import uuid
from datetime import datetime, date
from sqlalchemy import Column, String, Numeric, Integer, Boolean, Date, Text, ForeignKey, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import relationship
from .database import Base


class Branch(Base):
    __tablename__ = "branches"

    branch_id   = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    branch_name = Column(String(100), nullable=False)
    city        = Column(String(100), nullable=False)
    region      = Column(String(50),  nullable=False)
    ifsc_code   = Column(String(11),  unique=True, nullable=False)
    address     = Column(Text)
    phone       = Column(String(15))
    is_active   = Column(Boolean, default=True)
    created_at  = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)
    updated_at  = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)


class LoanOfficer(Base):
    __tablename__ = "loan_officers"

    officer_id  = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    employee_id = Column(String(20),  unique=True, nullable=False)
    full_name   = Column(String(100), nullable=False)
    email       = Column(String(100), unique=True, nullable=False)
    phone       = Column(String(15))
    designation = Column(String(50),  nullable=False)
    branch_id   = Column(PGUUID(as_uuid=True), ForeignKey("branches.branch_id"))
    is_active   = Column(Boolean, default=True)
    joined_at   = Column(Date, nullable=False)
    created_at  = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)
    updated_at  = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)


class Customer(Base):
    __tablename__ = "customers"

    customer_id   = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_code = Column(String(20),  unique=True, nullable=False)
    full_name     = Column(String(100), nullable=False)
    date_of_birth = Column(Date, nullable=False)
    gender        = Column(String(10))
    pan_number    = Column(String(10),  unique=True, nullable=False)
    aadhar_number = Column(String(12))
    email         = Column(String(100), unique=True, nullable=False)
    phone         = Column(String(15),  nullable=False)
    address       = Column(Text)
    city          = Column(String(100))
    state         = Column(String(100))
    pincode       = Column(String(6))
    annual_income = Column(Numeric(15, 2))
    credit_score  = Column(Integer)
    kyc_status    = Column(String(20), default="pending")
    branch_id     = Column(PGUUID(as_uuid=True), ForeignKey("branches.branch_id"))
    created_at    = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)
    updated_at    = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)


class LoanApplication(Base):
    __tablename__ = "loan_applications"

    application_id     = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_number = Column(String(20), unique=True, nullable=False)
    customer_id        = Column(PGUUID(as_uuid=True), ForeignKey("customers.customer_id"), nullable=False)
    officer_id         = Column(PGUUID(as_uuid=True), ForeignKey("loan_officers.officer_id"))
    branch_id          = Column(PGUUID(as_uuid=True), ForeignKey("branches.branch_id"), nullable=False)
    loan_type          = Column(String(30), nullable=False)
    amount_requested   = Column(Numeric(15, 2), nullable=False)
    tenure_months      = Column(Integer, nullable=False)
    purpose            = Column(Text)
    status             = Column(String(30), default="applied")
    applied_at         = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)
    reviewed_at        = Column(TIMESTAMP(timezone=True))
    decision_at        = Column(TIMESTAMP(timezone=True))
    rejection_reason   = Column(Text)
    created_at         = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)
    updated_at         = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)


class LoanAccount(Base):
    __tablename__ = "loan_accounts"

    account_id          = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_number      = Column(String(20), unique=True, nullable=False)
    application_id      = Column(PGUUID(as_uuid=True), ForeignKey("loan_applications.application_id"), unique=True, nullable=False)
    customer_id         = Column(PGUUID(as_uuid=True), ForeignKey("customers.customer_id"), nullable=False)
    branch_id           = Column(PGUUID(as_uuid=True), ForeignKey("branches.branch_id"), nullable=False)
    loan_type           = Column(String(30), nullable=False)
    principal_amount    = Column(Numeric(15, 2), nullable=False)
    interest_rate       = Column(Numeric(5, 2),  nullable=False)
    tenure_months       = Column(Integer, nullable=False)
    emi_amount          = Column(Numeric(15, 2), nullable=False)
    disbursed_at        = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)
    maturity_date       = Column(Date, nullable=False)
    outstanding_balance = Column(Numeric(15, 2), nullable=False)
    total_paid          = Column(Numeric(15, 2), default=0)
    status              = Column(String(20), default="active")
    created_at          = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)
    updated_at          = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)


class EmiRepayment(Base):
    __tablename__ = "emi_repayments"

    repayment_id        = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id          = Column(PGUUID(as_uuid=True), ForeignKey("loan_accounts.account_id"), nullable=False)
    customer_id         = Column(PGUUID(as_uuid=True), ForeignKey("customers.customer_id"), nullable=False)
    emi_number          = Column(Integer, nullable=False)
    due_date            = Column(Date, nullable=False)
    paid_date           = Column(Date)
    emi_amount          = Column(Numeric(15, 2), nullable=False)
    principal_component = Column(Numeric(15, 2))
    interest_component  = Column(Numeric(15, 2))
    penalty_amount      = Column(Numeric(15, 2), default=0)
    total_paid          = Column(Numeric(15, 2))
    payment_mode        = Column(String(20))
    status              = Column(String(20), nullable=False)
    days_overdue        = Column(Integer, default=0)
    created_at          = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)
    updated_at          = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)
