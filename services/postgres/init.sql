-- Enable logical replication publication for Debezium CDC
CREATE PUBLICATION debezium_pub FOR ALL TABLES;

-- ─── Branches ───
CREATE TABLE branches (
    branch_id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    branch_name VARCHAR(100) NOT NULL,
    city        VARCHAR(100) NOT NULL,
    region      VARCHAR(50)  NOT NULL,
    ifsc_code   VARCHAR(11)  UNIQUE NOT NULL,
    address     TEXT,
    phone       VARCHAR(15),
    is_active   BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ─── Loan Officers ───
CREATE TABLE loan_officers (
    officer_id  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id VARCHAR(20)  UNIQUE NOT NULL,
    full_name   VARCHAR(100) NOT NULL,
    email       VARCHAR(100) UNIQUE NOT NULL,
    phone       VARCHAR(15),
    designation VARCHAR(50)  NOT NULL,
    branch_id   UUID REFERENCES branches(branch_id),
    is_active   BOOLEAN DEFAULT TRUE,
    joined_at   DATE NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ─── Customers ───
CREATE TABLE customers (
    customer_id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_code VARCHAR(20)  UNIQUE NOT NULL,
    full_name     VARCHAR(100) NOT NULL,
    date_of_birth DATE NOT NULL,
    gender        VARCHAR(10),
    pan_number    VARCHAR(10)  UNIQUE NOT NULL,
    aadhar_number VARCHAR(12),
    email         VARCHAR(100) UNIQUE NOT NULL,
    phone         VARCHAR(15)  NOT NULL,
    address       TEXT,
    city          VARCHAR(100),
    state         VARCHAR(100),
    pincode       VARCHAR(6),
    annual_income NUMERIC(15,2),
    credit_score  INTEGER CHECK (credit_score BETWEEN 300 AND 900),
    kyc_status    VARCHAR(20) DEFAULT 'pending',
    branch_id     UUID REFERENCES branches(branch_id),
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ DEFAULT NOW()
);

-- ─── Loan Applications ───
CREATE TABLE loan_applications (
    application_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_number VARCHAR(20) UNIQUE NOT NULL,
    customer_id        UUID REFERENCES customers(customer_id) NOT NULL,
    officer_id         UUID REFERENCES loan_officers(officer_id),
    branch_id          UUID REFERENCES branches(branch_id) NOT NULL,
    loan_type          VARCHAR(30) NOT NULL,
    amount_requested   NUMERIC(15,2) NOT NULL,
    tenure_months      INTEGER NOT NULL,
    purpose            TEXT,
    status             VARCHAR(30) DEFAULT 'applied',
    applied_at         TIMESTAMPTZ DEFAULT NOW(),
    reviewed_at        TIMESTAMPTZ,
    decision_at        TIMESTAMPTZ,
    rejection_reason   TEXT,
    created_at         TIMESTAMPTZ DEFAULT NOW(),
    updated_at         TIMESTAMPTZ DEFAULT NOW()
);

-- ─── Loan Accounts ───
CREATE TABLE loan_accounts (
    account_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_number      VARCHAR(20) UNIQUE NOT NULL,
    application_id      UUID REFERENCES loan_applications(application_id) UNIQUE NOT NULL,
    customer_id         UUID REFERENCES customers(customer_id) NOT NULL,
    branch_id           UUID REFERENCES branches(branch_id) NOT NULL,
    loan_type           VARCHAR(30) NOT NULL,
    principal_amount    NUMERIC(15,2) NOT NULL,
    interest_rate       NUMERIC(5,2)  NOT NULL,
    tenure_months       INTEGER NOT NULL,
    emi_amount          NUMERIC(15,2) NOT NULL,
    disbursed_at        TIMESTAMPTZ DEFAULT NOW(),
    maturity_date       DATE NOT NULL,
    outstanding_balance NUMERIC(15,2) NOT NULL,
    total_paid          NUMERIC(15,2) DEFAULT 0,
    status              VARCHAR(20) DEFAULT 'active',
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ─── EMI Repayments ───
CREATE TABLE emi_repayments (
    repayment_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id          UUID REFERENCES loan_accounts(account_id) NOT NULL,
    customer_id         UUID REFERENCES customers(customer_id) NOT NULL,
    emi_number          INTEGER NOT NULL,
    due_date            DATE NOT NULL,
    paid_date           DATE,
    emi_amount          NUMERIC(15,2) NOT NULL,
    principal_component NUMERIC(15,2),
    interest_component  NUMERIC(15,2),
    penalty_amount      NUMERIC(15,2) DEFAULT 0,
    total_paid          NUMERIC(15,2),
    payment_mode        VARCHAR(20),
    status              VARCHAR(20) NOT NULL,
    days_overdue        INTEGER DEFAULT 0,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(account_id, emi_number)
);

-- ─── Indexes ───
CREATE INDEX idx_customers_branch       ON customers(branch_id);
CREATE INDEX idx_customers_credit_score ON customers(credit_score);
CREATE INDEX idx_loan_apps_customer     ON loan_applications(customer_id);
CREATE INDEX idx_loan_apps_status       ON loan_applications(status);
CREATE INDEX idx_loan_apps_branch       ON loan_applications(branch_id);
CREATE INDEX idx_loan_accounts_customer ON loan_accounts(customer_id);
CREATE INDEX idx_loan_accounts_status   ON loan_accounts(status);
CREATE INDEX idx_emi_account            ON emi_repayments(account_id);
CREATE INDEX idx_emi_due_date           ON emi_repayments(due_date);
CREATE INDEX idx_emi_status             ON emi_repayments(status);

-- ─── updated_at trigger ───
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN NEW.updated_at = NOW(); RETURN NEW; END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER set_updated_at BEFORE UPDATE ON branches          FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER set_updated_at BEFORE UPDATE ON loan_officers     FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER set_updated_at BEFORE UPDATE ON customers         FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER set_updated_at BEFORE UPDATE ON loan_applications FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER set_updated_at BEFORE UPDATE ON loan_accounts     FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER set_updated_at BEFORE UPDATE ON emi_repayments    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
