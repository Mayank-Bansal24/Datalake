"""
bronze_to_silver.py — Spark batch job: Bronze CDC events → Silver (cleaned & enriched).

Reads raw CDC events from Bronze, deduplicates to latest state per entity,
casts to proper types, enriches with joins, and overwrites Silver tables.
"""

import logging

from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F
from pyspark.sql.window import Window

logger = logging.getLogger("bronze_to_silver")


def deduplicate(df: DataFrame, id_col: str) -> DataFrame:
    """
    Keep the latest CDC record per entity ID based on _ts_ms.

    Correctly handles deletes: if the latest event for an entity is _op='d'
    (deleted from PostgreSQL), that entity is excluded from Silver entirely.

    Previous bug: filtering out 'd' BEFORE the window meant deletes were
    invisible to the deduplication logic, so deleted entities stayed in Silver
    forever even after being removed from the source database.
    """
    w = Window.partitionBy(id_col).orderBy(F.desc("_ts_ms"))
    return (
        df
        # Step 1: rank ALL ops (including 'd') by recency — no pre-filter
        .withColumn("_rn", F.row_number().over(w))
        # Step 2: keep only the single latest event per entity
        .filter(F.col("_rn") == 1)
        # Step 3: NOW exclude entities whose latest event is a delete
        .filter(F.col("_op") != "d")
        .drop("_rn", "_op", "_ts_ms", "_kafka_topic", "_ingested_at")
    )


def transform_branches(spark: SparkSession) -> None:
    df = spark.table("nessie.bronze.cdc_branches")
    if df.count() == 0:
        logger.info("bronze.cdc_branches is empty — skipping")
        return
    result = (
        deduplicate(df, "branch_id")
        .withColumn("is_active", F.col("is_active").cast("boolean"))
        .withColumn("created_at", F.to_timestamp("created_at"))
        .withColumn("updated_at", F.to_timestamp("updated_at"))
        .select("branch_id", "branch_name", "city", "region", "ifsc_code",
                "address", "phone", "is_active", "created_at", "updated_at")
    )
    result.writeTo("nessie.silver.branches").createOrReplace()
    logger.info("silver.branches: %d rows", result.count())


def transform_loan_officers(spark: SparkSession) -> None:
    df = spark.table("nessie.bronze.cdc_loan_officers")
    if df.count() == 0:
        logger.info("bronze.cdc_loan_officers is empty — skipping")
        return
    branches = spark.table("nessie.silver.branches").select(
        F.col("branch_id").alias("b_id"),
        F.col("branch_name")
    )
    result = (
        deduplicate(df, "officer_id")
        .withColumn("is_active", F.col("is_active").cast("boolean"))
        .withColumn("joined_at", F.to_date("joined_at"))
        .withColumn("created_at", F.to_timestamp("created_at"))
        .join(branches, F.col("branch_id") == F.col("b_id"), "left")
        .drop("b_id")
        .select("officer_id", "employee_id", "full_name", "email",
                "designation", "branch_id", "branch_name", "is_active",
                "joined_at", "created_at")
    )
    result.writeTo("nessie.silver.loan_officers").createOrReplace()
    logger.info("silver.loan_officers: %d rows", result.count())


def transform_customers(spark: SparkSession) -> None:
    df = spark.table("nessie.bronze.cdc_customers")
    if df.count() == 0:
        logger.info("bronze.cdc_customers is empty — skipping")
        return
    branches = spark.table("nessie.silver.branches").select(
        F.col("branch_id").alias("b_id"),
        F.col("branch_name")
    )
    result = (
        deduplicate(df, "customer_id")
        .withColumn("date_of_birth", F.to_date("date_of_birth"))
        .withColumn("annual_income", F.col("annual_income").cast("double"))
        .withColumn("credit_score", F.col("credit_score").cast("int"))
        .withColumn("created_at", F.to_timestamp("created_at"))
        .withColumn("age", (F.datediff(F.current_date(), F.to_date("date_of_birth")) / 365).cast("int"))
        .join(branches, F.col("branch_id") == F.col("b_id"), "left")
        .drop("b_id")
        .select("customer_id", "customer_code", "full_name", "date_of_birth",
                "gender", "pan_number", "email", "phone", "city", "state",
                "annual_income", "credit_score", "kyc_status",
                "branch_id", "branch_name", "age", "created_at")
    )
    result.writeTo("nessie.silver.customers").createOrReplace()
    logger.info("silver.customers: %d rows", result.count())


def transform_loan_applications(spark: SparkSession) -> None:
    df = spark.table("nessie.bronze.cdc_loan_applications")
    if df.count() == 0:
        logger.info("bronze.cdc_loan_applications is empty — skipping")
        return
    customers = spark.table("nessie.silver.customers").select(
        F.col("customer_id").alias("c_id"), F.col("full_name").alias("customer_name")
    )
    officers = spark.table("nessie.silver.loan_officers").select(
        F.col("officer_id").alias("o_id"), F.col("full_name").alias("officer_name")
    )
    branches = spark.table("nessie.silver.branches").select(
        F.col("branch_id").alias("b_id"), F.col("branch_name")
    )
    result = (
        deduplicate(df, "application_id")
        .withColumn("amount_requested", F.col("amount_requested").cast("double"))
        .withColumn("tenure_months", F.col("tenure_months").cast("int"))
        .withColumn("applied_at", F.to_timestamp("applied_at"))
        .withColumn("decision_at", F.to_timestamp("decision_at"))
        .join(customers, F.col("customer_id") == F.col("c_id"), "left")
        .join(officers, F.col("officer_id") == F.col("o_id"), "left")
        .join(branches, F.col("branch_id") == F.col("b_id"), "left")
        .drop("c_id", "o_id", "b_id")
        .select("application_id", "application_number", "customer_id",
                "customer_name", "officer_id", "officer_name",
                "branch_id", "branch_name", "loan_type", "amount_requested",
                "tenure_months", "purpose", "status", "applied_at",
                "decision_at", "rejection_reason")
    )
    result.writeTo("nessie.silver.loan_applications").createOrReplace()
    logger.info("silver.loan_applications: %d rows", result.count())


def transform_loan_accounts(spark: SparkSession) -> None:
    df = spark.table("nessie.bronze.cdc_loan_accounts")
    if df.count() == 0:
        logger.info("bronze.cdc_loan_accounts is empty — skipping")
        return
    customers = spark.table("nessie.silver.customers").select(
        F.col("customer_id").alias("c_id"), F.col("full_name").alias("customer_name")
    )
    branches = spark.table("nessie.silver.branches").select(
        F.col("branch_id").alias("b_id"), F.col("branch_name")
    )
    result = (
        deduplicate(df, "account_id")
        .withColumn("principal_amount", F.col("principal_amount").cast("double"))
        .withColumn("interest_rate", F.col("interest_rate").cast("double"))
        .withColumn("tenure_months", F.col("tenure_months").cast("int"))
        .withColumn("emi_amount", F.col("emi_amount").cast("double"))
        .withColumn("disbursed_at", F.to_timestamp("disbursed_at"))
        .withColumn("maturity_date", F.to_date("maturity_date"))
        .withColumn("outstanding_balance", F.col("outstanding_balance").cast("double"))
        .withColumn("total_paid", F.col("total_paid").cast("double"))
        .join(customers, F.col("customer_id") == F.col("c_id"), "left")
        .join(branches, F.col("branch_id") == F.col("b_id"), "left")
        .drop("c_id", "b_id")
        .select("account_id", "account_number", "application_id",
                "customer_id", "customer_name", "branch_id", "branch_name",
                "loan_type", "principal_amount", "interest_rate",
                "tenure_months", "emi_amount", "disbursed_at", "maturity_date",
                "outstanding_balance", "total_paid", "status")
    )
    result.writeTo("nessie.silver.loan_accounts").createOrReplace()
    logger.info("silver.loan_accounts: %d rows", result.count())


def transform_emi_repayments(spark: SparkSession) -> None:
    df = spark.table("nessie.bronze.cdc_emi_repayments")
    if df.count() == 0:
        logger.info("bronze.cdc_emi_repayments is empty — skipping")
        return
    accounts = spark.table("nessie.silver.loan_accounts").select(
        F.col("account_id").alias("a_id"),
        F.col("account_number"),
        F.col("loan_type"),
        F.col("customer_name"),
    )
    result = (
        deduplicate(df, "repayment_id")
        .withColumn("emi_number", F.col("emi_number").cast("int"))
        .withColumn("due_date", F.to_date("due_date"))
        .withColumn("paid_date", F.to_date("paid_date"))
        .withColumn("emi_amount", F.col("emi_amount").cast("double"))
        .withColumn("principal_component", F.col("principal_component").cast("double"))
        .withColumn("interest_component", F.col("interest_component").cast("double"))
        .withColumn("penalty_amount", F.col("penalty_amount").cast("double"))
        .withColumn("total_paid", F.col("total_paid").cast("double"))
        .withColumn("days_overdue", F.col("days_overdue").cast("int"))
        .join(accounts, F.col("account_id") == F.col("a_id"), "left")
        .drop("a_id")
        .select("repayment_id", "account_id", "account_number",
                "customer_id", "customer_name", "loan_type",
                "emi_number", "due_date", "paid_date", "emi_amount",
                "principal_component", "interest_component", "penalty_amount",
                "total_paid", "payment_mode", "status", "days_overdue")
    )
    result.writeTo("nessie.silver.emi_repayments").createOrReplace()
    logger.info("silver.emi_repayments: %d rows", result.count())


def run(spark: SparkSession) -> None:
    logger.info("--- Bronze → Silver ---")
    try:
        transform_branches(spark)
    except Exception as e:
        logger.error("branches failed: %s", e)
    try:
        transform_loan_officers(spark)
    except Exception as e:
        logger.error("loan_officers failed: %s", e)
    try:
        transform_customers(spark)
    except Exception as e:
        logger.error("customers failed: %s", e)
    try:
        transform_loan_applications(spark)
    except Exception as e:
        logger.error("loan_applications failed: %s", e)
    try:
        transform_loan_accounts(spark)
    except Exception as e:
        logger.error("loan_accounts failed: %s", e)
    try:
        transform_emi_repayments(spark)
    except Exception as e:
        logger.error("emi_repayments failed: %s", e)
    logger.info("--- Bronze → Silver complete ---")
