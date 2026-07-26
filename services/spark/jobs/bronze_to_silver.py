"""
bronze_to_silver.py — Incremental Bronze → Silver ETL.

Algorithm per Bronze table each cycle:
  1. Read watermark (last processed snapshot ID).
  2. Compare with current Bronze snapshot ID.
  3. If unchanged → skip (zero I/O).
  4. If changed  → incremental read (only new Parquet files since watermark).
  5. Deduplicate within the batch (keep latest per entity, across ALL _op values).
  6. Split into upserts (_op != 'd') and deletes (_op == 'd').
  7. Apply type-casts + enrichment joins on upserts.
  8. MERGE INTO Silver (upsert semantics).
  9. DELETE FROM Silver for entities whose latest event was a delete.
  10. Return new snapshot IDs so orchestrator can persist updated watermarks.

First-run (watermark = None):
  Reads the full Bronze table and uses createOrReplace on Silver, building the
  initial Silver state. Subsequent runs are fully incremental.

Cascade re-enrichment:
  When silver.branches is updated (branch rename etc.), silver.customers,
  silver.loan_officers, silver.loan_applications, and silver.loan_accounts still
  hold the old branch_name. A targeted MERGE updates only the branch_name column
  in those tables without touching any other data.
"""

import logging
from typing import Optional

from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F
from pyspark.sql.window import Window

logger = logging.getLogger("bronze_to_silver")

BRONZE = "nessie.bronze"
SILVER = "nessie.silver"


# ── Low-level helpers ─────────────────────────────────────────────────────────

def _incremental_read(
    spark: SparkSession,
    table: str,
    from_snap: Optional[int],
    to_snap: int,
) -> Optional[DataFrame]:
    """
    Read CDC rows appended to a Bronze table between two snapshot IDs.

    from_snap=None → first run, reads full table.
    Returns None when no new rows exist (empty incremental range).
    """
    full = f"{BRONZE}.{table}"
    if from_snap is None:
        logger.info("    [%s] first run — reading full Bronze table", table)
        df = spark.table(full)
    else:
        logger.info("    [%s] incremental read snap %d → %d", table, from_snap, to_snap)
        df = (
            spark.read
            .format("iceberg")
            .option("start-snapshot-id", str(from_snap))
            .option("end-snapshot-id",   str(to_snap))
            .load(full)
        )
    if df.rdd.isEmpty():
        logger.info("    [%s] no new records — skipping", table)
        return None
    return df


def _dedup_and_split(df: DataFrame, pk: str) -> tuple:
    """
    Deduplicate within the batch (keep latest event per entity by _ts_ms).

    Returns:
        (upserts_df, delete_pk_list)
        upserts_df  — records to MERGE INTO Silver (CDC metadata already dropped)
        delete_pk_list — PKs to DELETE from Silver
    """
    w = Window.partitionBy(pk).orderBy(F.desc("_ts_ms"))
    latest = (
        df
        .withColumn("_rn", F.row_number().over(w))
        .filter(F.col("_rn") == 1)
        .drop("_rn")
    )
    # Collect delete PKs before stripping CDC columns
    delete_pks = [
        r[pk] for r in
        latest.filter(F.col("_op") == "d").select(pk).collect()
    ]
    upserts = (
        latest
        .filter(F.col("_op") != "d")
        .drop("_op", "_ts_ms", "_kafka_topic", "_ingested_at")
    )
    return upserts, delete_pks


def _merge(spark: SparkSession, silver_table: str, df: DataFrame, pk: str) -> int:
    """MERGE df into a Silver table and return the row count merged."""
    view = f"_src_{silver_table.replace('.', '_')}"
    df.createOrReplaceTempView(view)
    spark.sql(f"""
        MERGE INTO {SILVER}.{silver_table} AS target
        USING {view} AS source
        ON target.{pk} = source.{pk}
        WHEN MATCHED     THEN UPDATE SET *
        WHEN NOT MATCHED THEN INSERT *
    """)
    n = df.count()
    logger.info("    [silver.%s] MERGE: %d rows", silver_table, n)
    return n


def _delete(spark: SparkSession, silver_table: str, pk: str, pks: list) -> None:
    """DELETE Silver rows whose latest CDC event was a delete."""
    if not pks:
        return
    id_list = ", ".join(f"'{x}'" for x in pks)
    spark.sql(f"DELETE FROM {SILVER}.{silver_table} WHERE {pk} IN ({id_list})")
    logger.info("    [silver.%s] DELETE: %d rows", silver_table, len(pks))


# ── Cascade re-enrichment ─────────────────────────────────────────────────────

def _reenrich_branch_name(spark: SparkSession, silver_table: str, pk: str) -> None:
    """
    Update branch_name in a Silver table after silver.branches was modified.
    Only the branch_name column is touched — all other data is preserved.
    """
    logger.info("    [cascade] re-enriching branch_name in silver.%s", silver_table)
    branches = (
        spark.table(f"{SILVER}.branches")
        .select("branch_id", F.col("branch_name").alias("_new_branch_name"))
    )
    src = (
        spark.table(f"{SILVER}.{silver_table}")
        .select(pk, "branch_id")
        .join(F.broadcast(branches), "branch_id", "left")
    )
    view = f"_reenrich_{silver_table}"
    src.createOrReplaceTempView(view)
    spark.sql(f"""
        MERGE INTO {SILVER}.{silver_table} AS target
        USING {view} AS source
        ON target.{pk} = source.{pk}
        WHEN MATCHED THEN UPDATE SET target.branch_name = source._new_branch_name
    """)


# ── Per-table transform functions ─────────────────────────────────────────────

def _transform_branches(spark, from_snap, to_snap, is_first_run) -> bool:
    """Returns True if silver.branches was modified."""
    df = _incremental_read(spark, "cdc_branches", from_snap, to_snap)
    if df is None:
        return False

    upserts, delete_pks = _dedup_and_split(df, "branch_id")

    result = (
        upserts
        .withColumn("is_active",  F.col("is_active").cast("boolean"))
        .withColumn("created_at", F.to_timestamp("created_at"))
        .withColumn("updated_at", F.to_timestamp("updated_at"))
        .select("branch_id", "branch_name", "city", "region", "ifsc_code",
                "address", "phone", "is_active", "created_at", "updated_at")
    )

    if is_first_run:
        result.writeTo(f"{SILVER}.branches").createOrReplace()
        logger.info("    [silver.branches] createOrReplace (first run): %d rows", result.count())
    else:
        if not result.rdd.isEmpty():
            _merge(spark, "branches", result, "branch_id")
        _delete(spark, "branches", "branch_id", delete_pks)
    return True


def _transform_loan_officers(spark, from_snap, to_snap, is_first_run, branches_changed) -> bool:
    df = _incremental_read(spark, "cdc_loan_officers", from_snap, to_snap)
    modified = False

    if df is not None:
        upserts, delete_pks = _dedup_and_split(df, "officer_id")
        branches = (
            spark.table(f"{SILVER}.branches")
            .select(F.col("branch_id").alias("b_id"), "branch_name")
        )
        result = (
            upserts
            .withColumn("is_active",  F.col("is_active").cast("boolean"))
            .withColumn("joined_at",  F.to_date("joined_at"))
            .withColumn("created_at", F.to_timestamp("created_at"))
            .join(F.broadcast(branches), F.col("branch_id") == F.col("b_id"), "left")
            .drop("b_id")
            .select("officer_id", "employee_id", "full_name", "email",
                    "designation", "branch_id", "branch_name", "is_active",
                    "joined_at", "created_at")
        )
        if is_first_run:
            result.writeTo(f"{SILVER}.loan_officers").createOrReplace()
            logger.info("    [silver.loan_officers] createOrReplace (first run): %d rows", result.count())
        else:
            if not result.rdd.isEmpty():
                _merge(spark, "loan_officers", result, "officer_id")
            _delete(spark, "loan_officers", "officer_id", delete_pks)
        modified = True

    if branches_changed and not is_first_run:
        _reenrich_branch_name(spark, "loan_officers", "officer_id")
        modified = True

    return modified


def _transform_customers(spark, from_snap, to_snap, is_first_run, branches_changed) -> bool:
    df = _incremental_read(spark, "cdc_customers", from_snap, to_snap)
    modified = False

    if df is not None:
        upserts, delete_pks = _dedup_and_split(df, "customer_id")
        branches = (
            spark.table(f"{SILVER}.branches")
            .select(F.col("branch_id").alias("b_id"), "branch_name")
        )
        result = (
            upserts
            .withColumn("date_of_birth",  F.to_date("date_of_birth"))
            .withColumn("annual_income",  F.col("annual_income").cast("double"))
            .withColumn("credit_score",   F.col("credit_score").cast("int"))
            .withColumn("created_at",     F.to_timestamp("created_at"))
            .withColumn("age", (F.datediff(F.current_date(), F.to_date("date_of_birth")) / 365).cast("int"))
            .join(F.broadcast(branches), F.col("branch_id") == F.col("b_id"), "left")
            .drop("b_id")
            .select("customer_id", "customer_code", "full_name", "date_of_birth",
                    "gender", "pan_number", "email", "phone", "city", "state",
                    "annual_income", "credit_score", "kyc_status",
                    "branch_id", "branch_name", "age", "created_at")
        )
        if is_first_run:
            result.writeTo(f"{SILVER}.customers").createOrReplace()
            logger.info("    [silver.customers] createOrReplace (first run): %d rows", result.count())
        else:
            if not result.rdd.isEmpty():
                _merge(spark, "customers", result, "customer_id")
            _delete(spark, "customers", "customer_id", delete_pks)
        modified = True

    if branches_changed and not is_first_run:
        _reenrich_branch_name(spark, "customers", "customer_id")
        modified = True

    return modified


def _transform_loan_applications(spark, from_snap, to_snap, is_first_run, branches_changed) -> bool:
    df = _incremental_read(spark, "cdc_loan_applications", from_snap, to_snap)
    modified = False

    if df is not None:
        upserts, delete_pks = _dedup_and_split(df, "application_id")
        customers = spark.table(f"{SILVER}.customers").select(
            F.col("customer_id").alias("c_id"), F.col("full_name").alias("customer_name")
        )
        officers = spark.table(f"{SILVER}.loan_officers").select(
            F.col("officer_id").alias("o_id"), F.col("full_name").alias("officer_name")
        )
        branches = spark.table(f"{SILVER}.branches").select(
            F.col("branch_id").alias("b_id"), "branch_name"
        )
        result = (
            upserts
            .withColumn("amount_requested", F.col("amount_requested").cast("double"))
            .withColumn("tenure_months",     F.col("tenure_months").cast("int"))
            .withColumn("applied_at",        F.to_timestamp("applied_at"))
            .withColumn("decision_at",       F.to_timestamp("decision_at"))
            .join(customers, F.col("customer_id") == F.col("c_id"), "left")
            .join(F.broadcast(officers), F.col("officer_id") == F.col("o_id"), "left")
            .join(F.broadcast(branches), F.col("branch_id") == F.col("b_id"), "left")
            .drop("c_id", "o_id", "b_id")
            .select("application_id", "application_number", "customer_id",
                    "customer_name", "officer_id", "officer_name",
                    "branch_id", "branch_name", "loan_type", "amount_requested",
                    "tenure_months", "purpose", "status", "applied_at",
                    "decision_at", "rejection_reason")
        )
        if is_first_run:
            result.writeTo(f"{SILVER}.loan_applications").createOrReplace()
            logger.info("    [silver.loan_applications] createOrReplace (first run): %d rows", result.count())
        else:
            if not result.rdd.isEmpty():
                _merge(spark, "loan_applications", result, "application_id")
            _delete(spark, "loan_applications", "application_id", delete_pks)
        modified = True

    if branches_changed and not is_first_run:
        _reenrich_branch_name(spark, "loan_applications", "application_id")
        modified = True

    return modified


def _transform_loan_accounts(spark, from_snap, to_snap, is_first_run, branches_changed) -> bool:
    df = _incremental_read(spark, "cdc_loan_accounts", from_snap, to_snap)
    modified = False

    if df is not None:
        upserts, delete_pks = _dedup_and_split(df, "account_id")
        customers = spark.table(f"{SILVER}.customers").select(
            F.col("customer_id").alias("c_id"), F.col("full_name").alias("customer_name")
        )
        branches = spark.table(f"{SILVER}.branches").select(
            F.col("branch_id").alias("b_id"), "branch_name"
        )
        result = (
            upserts
            .withColumn("principal_amount",    F.col("principal_amount").cast("double"))
            .withColumn("interest_rate",        F.col("interest_rate").cast("double"))
            .withColumn("tenure_months",        F.col("tenure_months").cast("int"))
            .withColumn("emi_amount",           F.col("emi_amount").cast("double"))
            .withColumn("disbursed_at",         F.to_timestamp("disbursed_at"))
            .withColumn("maturity_date",        F.to_date("maturity_date"))
            .withColumn("outstanding_balance",  F.col("outstanding_balance").cast("double"))
            .withColumn("total_paid",           F.col("total_paid").cast("double"))
            .join(customers, F.col("customer_id") == F.col("c_id"), "left")
            .join(F.broadcast(branches), F.col("branch_id") == F.col("b_id"), "left")
            .drop("c_id", "b_id")
            .select("account_id", "account_number", "application_id",
                    "customer_id", "customer_name", "branch_id", "branch_name",
                    "loan_type", "principal_amount", "interest_rate",
                    "tenure_months", "emi_amount", "disbursed_at", "maturity_date",
                    "outstanding_balance", "total_paid", "status")
        )
        if is_first_run:
            result.writeTo(f"{SILVER}.loan_accounts").createOrReplace()
            logger.info("    [silver.loan_accounts] createOrReplace (first run): %d rows", result.count())
        else:
            if not result.rdd.isEmpty():
                _merge(spark, "loan_accounts", result, "account_id")
            _delete(spark, "loan_accounts", "account_id", delete_pks)
        modified = True

    if branches_changed and not is_first_run:
        _reenrich_branch_name(spark, "loan_accounts", "account_id")
        modified = True

    return modified


def _transform_emi_repayments(spark, from_snap, to_snap, is_first_run) -> bool:
    df = _incremental_read(spark, "cdc_emi_repayments", from_snap, to_snap)
    if df is None:
        return False

    upserts, delete_pks = _dedup_and_split(df, "repayment_id")
    accounts = spark.table(f"{SILVER}.loan_accounts").select(
        F.col("account_id").alias("a_id"),
        "account_number", "loan_type", "customer_name",
    )
    result = (
        upserts
        .withColumn("emi_number",          F.col("emi_number").cast("int"))
        .withColumn("due_date",            F.to_date("due_date"))
        .withColumn("paid_date",           F.to_date("paid_date"))
        .withColumn("emi_amount",          F.col("emi_amount").cast("double"))
        .withColumn("principal_component", F.col("principal_component").cast("double"))
        .withColumn("interest_component",  F.col("interest_component").cast("double"))
        .withColumn("penalty_amount",      F.col("penalty_amount").cast("double"))
        .withColumn("total_paid",          F.col("total_paid").cast("double"))
        .withColumn("days_overdue",        F.col("days_overdue").cast("int"))
        .join(accounts, F.col("account_id") == F.col("a_id"), "left")
        .drop("a_id")
        .select("repayment_id", "account_id", "account_number",
                "customer_id", "customer_name", "loan_type",
                "emi_number", "due_date", "paid_date", "emi_amount",
                "principal_component", "interest_component", "penalty_amount",
                "total_paid", "payment_mode", "status", "days_overdue")
    )
    if is_first_run:
        result.writeTo(f"{SILVER}.emi_repayments").createOrReplace()
        logger.info("    [silver.emi_repayments] createOrReplace (first run): %d rows", result.count())
    else:
        if not result.rdd.isEmpty():
            _merge(spark, "emi_repayments", result, "repayment_id")
        _delete(spark, "emi_repayments", "repayment_id", delete_pks)
    return True


# ── Public entry point ────────────────────────────────────────────────────────

def run(
    spark: SparkSession,
    watermarks: dict,
    current_snapshots: dict,
) -> dict:
    """
    Run incremental Bronze → Silver for all tables.

    Args:
        spark:             Active SparkSession.
        watermarks:        {table_name: last_processed_snapshot_id} from watermark_store.
        current_snapshots: {table_name: current_snapshot_id} from get_snapshot_fingerprint().

    Returns:
        new_watermarks dict — only tables that were actually processed.
        The orchestrator merges this into the stored watermarks.
    """
    logger.info("--- Bronze → Silver (incremental) ---")
    new_watermarks = {}

    def snap(key: str) -> Optional[int]:
        """Shorthand: get current snapshot for a Bronze table."""
        return current_snapshots.get(key)

    def wm(key: str) -> Optional[int]:
        """Shorthand: get last-processed snapshot for a Bronze table."""
        return watermarks.get(key)

    def is_first(key: str) -> bool:
        return wm(key) is None

    def changed(key: str) -> bool:
        return snap(key) is not None and snap(key) != wm(key)

    # ── Branches (reference table — drives cascade) ───────────────────────────
    branches_key = "nessie.bronze.cdc_branches"
    branches_changed = False
    if changed(branches_key):
        try:
            modified = _transform_branches(spark, wm(branches_key), snap(branches_key), is_first(branches_key))
            if modified:
                branches_changed = True
                new_watermarks[branches_key] = snap(branches_key)
        except Exception as exc:
            logger.error("branches failed: %s", exc)

    # ── Loan Officers (depends on branches) ──────────────────────────────────
    officers_key = "nessie.bronze.cdc_loan_officers"
    if changed(officers_key) or branches_changed:
        try:
            _transform_loan_officers(
                spark, wm(officers_key), snap(officers_key),
                is_first(officers_key), branches_changed,
            )
            if changed(officers_key):
                new_watermarks[officers_key] = snap(officers_key)
        except Exception as exc:
            logger.error("loan_officers failed: %s", exc)

    # ── Customers (depends on branches) ──────────────────────────────────────
    customers_key = "nessie.bronze.cdc_customers"
    if changed(customers_key) or branches_changed:
        try:
            _transform_customers(
                spark, wm(customers_key), snap(customers_key),
                is_first(customers_key), branches_changed,
            )
            if changed(customers_key):
                new_watermarks[customers_key] = snap(customers_key)
        except Exception as exc:
            logger.error("customers failed: %s", exc)

    # ── Loan Applications (depends on branches, customers, officers) ──────────
    apps_key = "nessie.bronze.cdc_loan_applications"
    if changed(apps_key) or branches_changed:
        try:
            _transform_loan_applications(
                spark, wm(apps_key), snap(apps_key),
                is_first(apps_key), branches_changed,
            )
            if changed(apps_key):
                new_watermarks[apps_key] = snap(apps_key)
        except Exception as exc:
            logger.error("loan_applications failed: %s", exc)

    # ── Loan Accounts (depends on branches, customers) ────────────────────────
    accounts_key = "nessie.bronze.cdc_loan_accounts"
    if changed(accounts_key) or branches_changed:
        try:
            _transform_loan_accounts(
                spark, wm(accounts_key), snap(accounts_key),
                is_first(accounts_key), branches_changed,
            )
            if changed(accounts_key):
                new_watermarks[accounts_key] = snap(accounts_key)
        except Exception as exc:
            logger.error("loan_accounts failed: %s", exc)

    # ── EMI Repayments (depends on loan_accounts) ─────────────────────────────
    repayments_key = "nessie.bronze.cdc_emi_repayments"
    if changed(repayments_key):
        try:
            _transform_emi_repayments(
                spark, wm(repayments_key), snap(repayments_key),
                is_first(repayments_key),
            )
            new_watermarks[repayments_key] = snap(repayments_key)
        except Exception as exc:
            logger.error("emi_repayments failed: %s", exc)

    tables_processed = len(new_watermarks)
    logger.info("--- Bronze → Silver complete — %d table(s) updated ---", tables_processed)
    return new_watermarks

