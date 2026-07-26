"""
init_tables.py — Create all Bronze, Silver, and Gold Iceberg namespaces and tables.
Called once on pipeline startup to ensure schema exists before ETL runs.
"""

import logging

from pyspark.sql import SparkSession

logger = logging.getLogger("init_tables")


def init_tables(spark: SparkSession) -> None:
    logger.info("Creating namespaces ...")
    for ns in ["nessie.bronze", "nessie.silver", "nessie.gold", "nessie._meta", "nessie.analytics"]:
        spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {ns}")
        logger.info("  namespace: %s", ns)

    ddl_statements = [
        # ──────────────── BRONZE ────────────────────────────────────────────
        """CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_branches (
            branch_id STRING, branch_name STRING, city STRING,
            region STRING, ifsc_code STRING, address STRING,
            phone STRING, is_active STRING,
            created_at STRING, updated_at STRING,
            _op STRING, _ts_ms BIGINT, _kafka_topic STRING, _ingested_at TIMESTAMP
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_customers (
            customer_id STRING, customer_code STRING, full_name STRING,
            date_of_birth STRING, gender STRING, pan_number STRING,
            aadhar_number STRING, email STRING, phone STRING,
            address STRING, city STRING, state STRING, pincode STRING,
            annual_income STRING, credit_score STRING, kyc_status STRING,
            branch_id STRING, created_at STRING, updated_at STRING,
            _op STRING, _ts_ms BIGINT, _kafka_topic STRING, _ingested_at TIMESTAMP
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_loan_officers (
            officer_id STRING, employee_id STRING, full_name STRING,
            email STRING, phone STRING, designation STRING,
            branch_id STRING, is_active STRING, joined_at STRING,
            created_at STRING, updated_at STRING,
            _op STRING, _ts_ms BIGINT, _kafka_topic STRING, _ingested_at TIMESTAMP
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_loan_applications (
            application_id STRING, application_number STRING,
            customer_id STRING, officer_id STRING, branch_id STRING,
            loan_type STRING, amount_requested STRING, tenure_months STRING,
            purpose STRING, status STRING, applied_at STRING,
            reviewed_at STRING, decision_at STRING, rejection_reason STRING,
            created_at STRING, updated_at STRING,
            _op STRING, _ts_ms BIGINT, _kafka_topic STRING, _ingested_at TIMESTAMP
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_loan_accounts (
            account_id STRING, account_number STRING, application_id STRING,
            customer_id STRING, branch_id STRING, loan_type STRING,
            principal_amount STRING, interest_rate STRING, tenure_months STRING,
            emi_amount STRING, disbursed_at STRING, maturity_date STRING,
            outstanding_balance STRING, total_paid STRING, status STRING,
            created_at STRING, updated_at STRING,
            _op STRING, _ts_ms BIGINT, _kafka_topic STRING, _ingested_at TIMESTAMP
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_emi_repayments (
            repayment_id STRING, account_id STRING, customer_id STRING,
            emi_number STRING, due_date STRING, paid_date STRING,
            emi_amount STRING, principal_component STRING,
            interest_component STRING, penalty_amount STRING,
            total_paid STRING, payment_mode STRING,
            status STRING, days_overdue STRING,
            created_at STRING, updated_at STRING,
            _op STRING, _ts_ms BIGINT, _kafka_topic STRING, _ingested_at TIMESTAMP
        ) USING iceberg""",

        # ──────────────── SILVER ────────────────────────────────────────────
        """CREATE TABLE IF NOT EXISTS nessie.silver.branches (
            branch_id STRING, branch_name STRING, city STRING,
            region STRING, ifsc_code STRING, address STRING,
            phone STRING, is_active BOOLEAN,
            created_at TIMESTAMP, updated_at TIMESTAMP
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.silver.customers (
            customer_id STRING, customer_code STRING, full_name STRING,
            date_of_birth DATE, gender STRING, pan_number STRING,
            email STRING, phone STRING, city STRING, state STRING,
            annual_income DOUBLE, credit_score INT, kyc_status STRING,
            branch_id STRING, branch_name STRING, age INT,
            created_at TIMESTAMP
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.silver.loan_officers (
            officer_id STRING, employee_id STRING, full_name STRING,
            email STRING, designation STRING, branch_id STRING,
            branch_name STRING, is_active BOOLEAN,
            joined_at DATE, created_at TIMESTAMP
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.silver.loan_applications (
            application_id STRING, application_number STRING,
            customer_id STRING, customer_name STRING,
            officer_id STRING, officer_name STRING,
            branch_id STRING, branch_name STRING,
            loan_type STRING, amount_requested DOUBLE,
            tenure_months INT, purpose STRING, status STRING,
            applied_at TIMESTAMP, decision_at TIMESTAMP,
            rejection_reason STRING
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.silver.loan_accounts (
            account_id STRING, account_number STRING, application_id STRING,
            customer_id STRING, customer_name STRING,
            branch_id STRING, branch_name STRING, loan_type STRING,
            principal_amount DOUBLE, interest_rate DOUBLE,
            tenure_months INT, emi_amount DOUBLE,
            disbursed_at TIMESTAMP, maturity_date DATE,
            outstanding_balance DOUBLE, total_paid DOUBLE, status STRING
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.silver.emi_repayments (
            repayment_id STRING, account_id STRING, account_number STRING,
            customer_id STRING, customer_name STRING, loan_type STRING,
            emi_number INT, due_date DATE, paid_date DATE,
            emi_amount DOUBLE, principal_component DOUBLE,
            interest_component DOUBLE, penalty_amount DOUBLE,
            total_paid DOUBLE, payment_mode STRING,
            status STRING, days_overdue INT
        ) USING iceberg""",

        # ──────────────── GOLD ──────────────────────────────────────────────
        """CREATE TABLE IF NOT EXISTS nessie.gold.portfolio_summary (
            total_loans LONG, active_loans LONG, closed_loans LONG,
            defaulted_loans LONG, total_principal DOUBLE,
            total_outstanding DOUBLE, total_collected DOUBLE,
            avg_interest_rate DOUBLE, npa_count LONG,
            npa_amount DOUBLE, snapshot_date DATE
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.gold.branch_performance (
            branch_id STRING, branch_name STRING, city STRING, region STRING,
            total_applications LONG, approved_count LONG, rejected_count LONG,
            active_loans LONG, total_disbursed DOUBLE,
            outstanding_balance DOUBLE, collection_efficiency DOUBLE,
            npa_count LONG
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.gold.application_funnel (
            loan_type STRING, applied_count LONG, under_review_count LONG,
            approved_count LONG, rejected_count LONG, disbursed_count LONG,
            active_count LONG, closed_count LONG, defaulted_count LONG,
            approval_rate DOUBLE, disbursement_rate DOUBLE
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.gold.repayment_health (
            loan_type STRING, total_emis LONG, on_time_count LONG,
            late_count LONG, defaulted_count LONG, prepaid_count LONG,
            on_time_rate DOUBLE, default_rate DOUBLE,
            total_penalty DOUBLE, avg_days_overdue DOUBLE
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.gold.customer_credit_profile (
            credit_band STRING, customer_count LONG, avg_income DOUBLE,
            total_loan_amount DOUBLE, avg_loan_amount DOUBLE, default_rate DOUBLE
        ) USING iceberg""",
        """CREATE TABLE IF NOT EXISTS nessie.gold.monthly_disbursements (
            month STRING, loan_type STRING,
            disbursement_count LONG, total_amount DOUBLE, avg_amount DOUBLE
        ) USING iceberg""",

        # ──────────────── META (ETL watermarks for incremental Bronze→Silver) ─
        """CREATE TABLE IF NOT EXISTS nessie._meta.etl_watermarks (
            table_name        STRING  NOT NULL,
            last_snapshot_id  BIGINT,
            processed_at      TIMESTAMP
        ) USING iceberg""",
    ]

    for ddl in ddl_statements:
        table_name = ddl.strip().split("nessie.")[1].split(" ")[0]
        try:
            spark.sql(ddl)
            logger.info("  ✓ %s", table_name)
        except Exception as e:
            logger.warning("  skipped %s: %s", table_name, e)

    logger.info("Schema initialization complete.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    spark = SparkSession.builder.appName("init_tables").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    init_tables(spark)
    spark.stop()
