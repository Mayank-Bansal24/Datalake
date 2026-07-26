"""
compact_tables.py — Iceberg table maintenance: compaction + snapshot expiry.

Runs periodically (default every 24h) within the existing long-lived Spark
session in run_pipeline.py. No separate spark-submit needed.

Steps per table:
  1. rewrite_data_files  — bin-pack many small Parquet files into larger target-sized files
  2. rewrite_manifests   — compact Iceberg manifest lists (reduces metadata overhead)
  3. expire_snapshots    — delete snapshot metadata + orphaned data files beyond retention

All behaviour is controlled exclusively via environment variables.
"""

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from pyspark.sql import SparkSession

logger = logging.getLogger("compact_tables")

# ── Config (all tunable via env vars) ────────────────────────────────────────
COMPACTION_ENABLED      = os.getenv("COMPACTION_ENABLED", "true").lower() == "true"
TARGET_FILE_SIZE_BYTES  = int(os.getenv("COMPACTION_TARGET_FILE_SIZE_MB", "128")) * 1024 * 1024
MIN_INPUT_FILES         = int(os.getenv("COMPACTION_MIN_INPUT_FILES", "2"))

SNAPSHOT_EXPIRY_ENABLED = os.getenv("SNAPSHOT_EXPIRY_ENABLED", "true").lower() == "true"
SNAPSHOT_EXPIRY_DAYS    = int(os.getenv("SNAPSHOT_EXPIRY_OLDER_THAN_DAYS", "7"))
SNAPSHOT_MIN_KEEP       = int(os.getenv("SNAPSHOT_MIN_KEEP", "2"))

# ── All tables under maintenance ──────────────────────────────────────────────
ALL_TABLES = [
    # Bronze layer (high write frequency — most benefit from compaction)
    "nessie.bronze.cdc_branches",
    "nessie.bronze.cdc_customers",
    "nessie.bronze.cdc_loan_officers",
    "nessie.bronze.cdc_loan_applications",
    "nessie.bronze.cdc_loan_accounts",
    "nessie.bronze.cdc_emi_repayments",
    # Silver layer
    "nessie.silver.branches",
    "nessie.silver.customers",
    "nessie.silver.loan_officers",
    "nessie.silver.loan_applications",
    "nessie.silver.loan_accounts",
    "nessie.silver.emi_repayments",
    # Gold layer (small tables, but snapshots accumulate)
    "nessie.gold.portfolio_summary",
    "nessie.gold.branch_performance",
    "nessie.gold.application_funnel",
    "nessie.gold.repayment_health",
    "nessie.gold.customer_credit_profile",
    "nessie.gold.monthly_disbursements",
    # Meta layer
    "nessie._meta.etl_watermarks",
]


def _rewrite_data_files(spark: SparkSession, table: str) -> None:
    """Bin-pack small files into target-sized Parquet files."""
    try:
        rows = spark.sql(f"""
            CALL nessie.system.rewrite_data_files(
                table    => '{table}',
                strategy => 'binpack',
                options  => map(
                    'target-file-size-bytes', '{TARGET_FILE_SIZE_BYTES}',
                    'min-input-files',        '{MIN_INPUT_FILES}'
                )
            )
        """).collect()
        if rows:
            r = rows[0].asDict()
            rewritten = r.get("rewritten-data-files-count", 0)
            added     = r.get("added-data-files-count", 0)
            saved_mb  = r.get("rewritten-bytes-count", 0) // (1024 * 1024)
            logger.info(
                "    [compact] %s → %d files → %d files (%d MB processed)",
                table, rewritten, added, saved_mb,
            )
        else:
            logger.info(
                "    [compact] %s — nothing to compact (fewer than %d input files)",
                table, MIN_INPUT_FILES,
            )
    except Exception as exc:
        logger.warning("    [compact] rewrite_data_files failed for %s: %s", table, exc)


def _rewrite_manifests(spark: SparkSession, table: str) -> None:
    """Rewrite Iceberg manifest lists to reduce scan overhead."""
    try:
        spark.sql(f"CALL nessie.system.rewrite_manifests(table => '{table}')")
        logger.info("    [manifest] %s — manifests rewritten", table)
    except Exception as exc:
        logger.warning("    [manifest] rewrite_manifests failed for %s: %s", table, exc)


def _expire_snapshots(spark: SparkSession, table: str) -> None:
    """Delete snapshots older than retention window; always keep SNAPSHOT_MIN_KEEP recent ones."""
    try:
        cutoff     = datetime.now(timezone.utc) - timedelta(days=SNAPSHOT_EXPIRY_DAYS)
        cutoff_str = cutoff.strftime("%Y-%m-%d %H:%M:%S")
        rows = spark.sql(f"""
            CALL nessie.system.expire_snapshots(
                table       => '{table}',
                older_than  => TIMESTAMP '{cutoff_str}',
                retain_last => {SNAPSHOT_MIN_KEEP}
            )
        """).collect()
        if rows:
            r = rows[0].asDict()
            deleted_files     = r.get("deleted-data-files-count", 0)
            deleted_manifests = r.get("deleted-manifest-files-count", 0)
            logger.info(
                "    [expire] %s — %d data files + %d manifests deleted",
                table, deleted_files, deleted_manifests,
            )
        else:
            logger.info("    [expire] %s — no snapshots eligible for expiry", table)
    except Exception as exc:
        logger.warning("    [expire] expire_snapshots failed for %s: %s", table, exc)


def compact_table(spark: SparkSession, table: str) -> None:
    """Run full maintenance cycle on one Iceberg table."""
    if COMPACTION_ENABLED:
        _rewrite_data_files(spark, table)
        _rewrite_manifests(spark, table)
    if SNAPSHOT_EXPIRY_ENABLED:
        _expire_snapshots(spark, table)


def run(spark: SparkSession, tables: Optional[List[str]] = None) -> None:
    """
    Run maintenance on all (or a specific subset of) Iceberg tables.

    Args:
        spark:  Active SparkSession with Iceberg extensions configured.
        tables: Optional list to compact a specific subset. Defaults to ALL_TABLES.
    """
    target_tables = tables or ALL_TABLES
    logger.info("════ Table Maintenance START ════")
    logger.info(
        "  compaction      : %s | target : %d MB | min input files : %d",
        COMPACTION_ENABLED,
        TARGET_FILE_SIZE_BYTES // (1024 * 1024),
        MIN_INPUT_FILES,
    )
    logger.info(
        "  snapshot expiry : %s | older than : %d days | min keep : %d",
        SNAPSHOT_EXPIRY_ENABLED,
        SNAPSHOT_EXPIRY_DAYS,
        SNAPSHOT_MIN_KEEP,
    )
    logger.info("  tables          : %d", len(target_tables))

    success = 0
    failed  = 0
    for table in target_tables:
        try:
            logger.info("  ── %s", table)
            compact_table(spark, table)
            success += 1
        except Exception as exc:
            logger.error("  maintenance failed for %s: %s", table, exc)
            failed += 1

    logger.info("════ Table Maintenance DONE — %d ok / %d failed ════", success, failed)
