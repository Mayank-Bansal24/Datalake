"""
run_pipeline.py — ETL orchestrator: Bronze → Silver → Gold.

Event-driven trigger: instead of sleeping a fixed interval, the loop
watches Iceberg Bronze table snapshot IDs. When kafka-to-bronze writes
new CDC data, the snapshot IDs change. The pipeline detects this and
processes the new batch immediately.

Fallback: if no new Bronze data arrives for ETL_MAX_IDLE_SECONDS
(default: 300), the pipeline runs anyway to catch any drift.
"""

import logging
import os
import time

from pyspark.sql import SparkSession

from init_tables import init_tables
from bronze_to_silver import run as bronze_to_silver
from silver_to_gold import run as silver_to_gold
from compact_tables import run as compact_tables
import watermark_store

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("run_pipeline")

# ── Config ────────────────────────────────────────────────────────────────────
POLL_INTERVAL         = int(os.getenv("ETL_POLL_INTERVAL_SECONDS", "10"))    # how often to check snapshots
ETL_MAX_IDLE          = int(os.getenv("ETL_MAX_IDLE_SECONDS", "300"))        # force-run even if no new data
COMPACTION_INTERVAL   = int(os.getenv("COMPACTION_INTERVAL_HOURS", "24")) * 3600  # compaction cadence
LOG_ROW_COUNT_EVERY_N = int(os.getenv("LOG_ROW_COUNT_EVERY_N_CYCLES", "10"))  # throttle row-count logging

BRONZE_TABLES = [
    "nessie.bronze.cdc_branches",
    "nessie.bronze.cdc_customers",
    "nessie.bronze.cdc_loan_officers",
    "nessie.bronze.cdc_loan_applications",
    "nessie.bronze.cdc_loan_accounts",
    "nessie.bronze.cdc_emi_repayments",
]

SILVER_TABLES = [
    "nessie.silver.branches",
    "nessie.silver.customers",
    "nessie.silver.loan_officers",
    "nessie.silver.loan_applications",
    "nessie.silver.loan_accounts",
    "nessie.silver.emi_repayments",
]


# ── Snapshot fingerprint ──────────────────────────────────────────────────────

def get_snapshot_fingerprint(spark: SparkSession, tables: list) -> dict:
    """
    Return a dict of {table_name: current_snapshot_id} for the given tables.
    Snapshot ID changes whenever new data is appended to a table.
    Uses Iceberg metadata — no full table scan needed.
    """
    fingerprint = {}
    for table in tables:
        try:
            rows = spark.sql(
                f"SELECT snapshot_id FROM {table}.snapshots ORDER BY committed_at DESC LIMIT 1"
            ).collect()
            fingerprint[table] = rows[0]["snapshot_id"] if rows else None
        except Exception:
            fingerprint[table] = None
    return fingerprint


def has_new_data(old: dict, new: dict, tables: list) -> bool:
    """Return True if any table in the given list has a new snapshot since last check."""
    for table in tables:
        if old.get(table) != new.get(table):
            logger.info("New data detected in %s (snapshot changed)", table)
            return True
    return False


# ── Row count logger ──────────────────────────────────────────────────────────

def log_row_counts(spark: SparkSession) -> None:
    all_tables = BRONZE_TABLES + [
        "nessie.silver.branches", "nessie.silver.customers",
        "nessie.silver.loan_officers", "nessie.silver.loan_applications",
        "nessie.silver.loan_accounts", "nessie.silver.emi_repayments",
        "nessie.gold.portfolio_summary", "nessie.gold.branch_performance",
        "nessie.gold.application_funnel", "nessie.gold.repayment_health",
        "nessie.gold.customer_credit_profile", "nessie.gold.monthly_disbursements",
    ]
    logger.info("─── Row counts ───")
    for t in all_tables:
        try:
            count = spark.table(t).count()
            logger.info("  %-50s %d", t, count)
        except Exception:
            logger.info("  %-50s (not yet available)", t)


# ── ETL run ───────────────────────────────────────────────────────────────────

def run_etl(spark: SparkSession, cycle: int) -> None:
    logger.info("════ Cycle %d — Bronze → Silver → Gold ════", cycle)

    # ── 1. Load persisted watermarks ────────────────────────────────
    watermarks = watermark_store.read(spark)

    # ── 2. Snapshot Silver BEFORE Bronze→Silver ─────────────────────
    silver_before = get_snapshot_fingerprint(spark, SILVER_TABLES)

    # ── 3. Get current Bronze snapshot IDs (already fetched in main loop) ───
    current_bronze = get_snapshot_fingerprint(spark, BRONZE_TABLES)

    # ── 4. Run incremental Bronze → Silver, get new watermarks ──────────
    try:
        new_watermarks = bronze_to_silver(spark, watermarks, current_bronze)
    except Exception as e:
        logger.error("bronze_to_silver failed: %s", e)
        new_watermarks = {}

    # ── 5. Persist updated watermarks ────────────────────────────
    if new_watermarks:
        try:
            watermark_store.write(spark, new_watermarks)
        except Exception as e:
            logger.error("watermark write failed: %s", e)

    # ── 6. Skip Gold if Silver unchanged ───────────────────────────
    silver_after = get_snapshot_fingerprint(spark, SILVER_TABLES)
    if has_new_data(silver_before, silver_after, SILVER_TABLES):
        try:
            silver_to_gold(spark)
        except Exception as e:
            logger.error("silver_to_gold failed: %s", e)
    else:
        logger.info("Silver unchanged this cycle — skipping Gold aggregations")

    # ── 7. Periodic row count logging ─────────────────────────────
    if cycle % LOG_ROW_COUNT_EVERY_N == 0:
        log_row_counts(spark)


# ── Main loop ─────────────────────────────────────────────────────────────────

def main() -> None:
    spark = (
        SparkSession.builder
        .appName("etl_pipeline")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    logger.info("ETL Pipeline starting (event-driven mode)")
    logger.info("  Poll interval : %ds (snapshot check)", POLL_INTERVAL)
    logger.info("  Max idle      : %ds (force-run fallback)", ETL_MAX_IDLE)
    logger.info("  Compaction    : every %dh", COMPACTION_INTERVAL // 3600)
    logger.info("  Row count log : every %d cycles", LOG_ROW_COUNT_EVERY_N)

    logger.info("Initializing schema ...")
    init_tables(spark)

    last_fingerprint: dict    = {}
    last_etl_time: float      = 0.0
    last_compaction_time: float = 0.0   # 0 → compaction runs on first cycle
    cycle = 0

    while True:
        now = time.monotonic()
        current_fingerprint = get_snapshot_fingerprint(spark, BRONZE_TABLES)

        new_data      = has_new_data(last_fingerprint, current_fingerprint, BRONZE_TABLES)
        idle_too_long = (now - last_etl_time) >= ETL_MAX_IDLE

        if new_data or idle_too_long:
            if idle_too_long and not new_data:
                logger.info("No new Bronze data for %ds — running ETL anyway (idle fallback)", ETL_MAX_IDLE)

            cycle += 1
            run_etl(spark, cycle)
            last_fingerprint = current_fingerprint
            last_etl_time = time.monotonic()
        else:
            remaining = int(ETL_MAX_IDLE - (now - last_etl_time))
            logger.debug("No new data. Next forced run in ~%ds. Polling again in %ds.", remaining, POLL_INTERVAL)

        # ── Compaction: runs every COMPACTION_INTERVAL_HOURS ──────────────────
        if (time.monotonic() - last_compaction_time) >= COMPACTION_INTERVAL:
            try:
                compact_tables(spark)
            except Exception as exc:
                logger.error("Compaction cycle failed: %s", exc)
            last_compaction_time = time.monotonic()

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
