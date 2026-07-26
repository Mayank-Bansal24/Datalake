-- StarRocks Ad-Hoc Analytics & Hybrid Write-Back Reference Queries
-- Connect to StarRocks at localhost:9030 (MySQL Protocol)

USE CATALOG nessie_iceberg;

-- ============================================================================
-- 1. READ AD-HOC QUERIES (Running against Silver Iceberg Layer directly)
-- ============================================================================

-- Portfolio Summary
SELECT
  COUNT(*)                                         AS total_loans,
  SUM(IF(status = 'active', 1, 0))                 AS active_loans,
  SUM(IF(status = 'closed', 1, 0))                 AS closed_loans,
  SUM(IF(status = 'defaulted', 1, 0))              AS defaulted_loans,
  SUM(principal_amount)                            AS total_principal,
  SUM(outstanding_balance)                         AS total_outstanding,
  SUM(total_paid)                                  AS total_collected,
  ROUND(AVG(interest_rate), 4)                     AS avg_interest_rate
FROM nessie_iceberg.silver.loan_accounts;

-- Branch Performance
SELECT
  b.branch_id,
  b.branch_name,
  b.city,
  b.region,
  COUNT(a.application_id)                          AS total_applications,
  SUM(IF(a.status IN ('approved', 'disbursed', 'active', 'closed', 'defaulted'), 1, 0)) AS approved_count,
  SUM(IF(a.status = 'rejected', 1, 0))             AS rejected_count,
  SUM(IF(acc.status = 'active', 1, 0))            AS active_loans,
  SUM(acc.principal_amount)                        AS total_disbursed,
  SUM(acc.outstanding_balance)                     AS outstanding_balance
FROM nessie_iceberg.silver.branches b
LEFT JOIN nessie_iceberg.silver.loan_applications a ON b.branch_id = a.branch_id
LEFT JOIN nessie_iceberg.silver.loan_accounts acc ON b.branch_id = acc.branch_id
GROUP BY b.branch_id, b.branch_name, b.city, b.region;


-- ============================================================================
-- 2. WRITE-BACK LAYER 1: SCRATCH (StarRocks Native OlapTables in sr_analytics)
-- Fast, temporary/iterative analysis local to StarRocks engine
-- ============================================================================

CREATE TABLE IF NOT EXISTS sr_analytics.high_risk_borrowers AS
SELECT
  c.customer_id,
  c.full_name,
  c.credit_score,
  c.annual_income,
  SUM(acc.outstanding_balance) AS total_outstanding
FROM nessie_iceberg.silver.customers c
JOIN nessie_iceberg.silver.loan_accounts acc ON c.customer_id = acc.customer_id
WHERE c.credit_score < 600 AND acc.status = 'active'
GROUP BY c.customer_id, c.full_name, c.credit_score, c.annual_income;

-- Query the local scratch table instantly
SELECT * FROM sr_analytics.high_risk_borrowers ORDER BY total_outstanding DESC;


-- ============================================================================
-- 3. WRITE-BACK LAYER 2: PROMOTE (Write into Iceberg Analytics Namespace)
-- Promotes results back to the Iceberg datalake, making them visible to
-- Spark, PyIceberg, FastAPI, Streamlit, etc.
-- ============================================================================

-- Step 3a: Create Iceberg table under analytics namespace via StarRocks
CREATE TABLE IF NOT EXISTS nessie_iceberg.analytics.high_risk_summary (
  customer_id       VARCHAR(36),
  full_name         VARCHAR(255),
  credit_score      INT,
  annual_income     DOUBLE,
  total_outstanding DOUBLE,
  promoted_at       DATE
) ENGINE = iceberg;

-- Step 3b: Insert query results into the Iceberg table
INSERT INTO nessie_iceberg.analytics.high_risk_summary
SELECT
  customer_id,
  full_name,
  credit_score,
  annual_income,
  total_outstanding,
  CURDATE() AS promoted_at
FROM sr_analytics.high_risk_borrowers;

