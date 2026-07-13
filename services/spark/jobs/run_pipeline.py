"""
run_pipeline.py — ETL orchestrator: Bronze → Silver → Gold in a continuous loop.

Initializes all tables on startup, then runs the full ETL pipeline every
ETL_INTERVAL_SECONDS seconds (default: 30).
"""

import logging
import os
import time

from pyspark.sql import SparkSession

from init_tables import init_tables
from bronze_to_silver import run as bronze_to_silver
from silver_to_gold import run as silver_to_gold

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("run_pipeline")

ETL_INTERVAL = int(os.getenv("ETL_INTERVAL_SECONDS", "30"))


def get_row_counts(spark: SparkSession) -> None:
    """Log row counts for all Iceberg layers."""
    tables = [
        # Bronze
        "nessie.bronze.cdc_branches", "nessie.bronze.cdc_customers",
        "nessie.bronze.cdc_loan_officers", "nessie.bronze.cdc_loan_applications",
        "nessie.bronze.cdc_loan_accounts", "nessie.bronze.cdc_emi_repayments",
        # Silver
        "nessie.silver.branches", "nessie.silver.customers",
        "nessie.silver.loan_officers", "nessie.silver.loan_applications",
        "nessie.silver.loan_accounts", "nessie.silver.emi_repayments",
        # Gold
        "nessie.gold.portfolio_summary", "nessie.gold.branch_performance",
        "nessie.gold.application_funnel", "nessie.gold.repayment_health",
        "nessie.gold.customer_credit_profile", "nessie.gold.monthly_disbursements",
    ]
    logger.info("─── Row counts ───")
    for t in tables:
        try:
            count = spark.table(t).count()
            logger.info("  %-50s %d", t, count)
        except Exception:
            logger.info("  %-50s (not yet available)", t)


def main() -> None:
    spark = (
        SparkSession.builder
        .appName("etl_pipeline")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    logger.info("ETL Pipeline starting. Interval: %ds", ETL_INTERVAL)
    logger.info("Initializing schema ...")
    init_tables(spark)

    cycle = 0
    while True:
        cycle += 1
        logger.info("════ Cycle %d ════", cycle)
        try:
            bronze_to_silver(spark)
        except Exception as e:
            logger.error("bronze_to_silver failed: %s", e)
        try:
            silver_to_gold(spark)
        except Exception as e:
            logger.error("silver_to_gold failed: %s", e)

        get_row_counts(spark)
        logger.info("Sleeping %ds ...", ETL_INTERVAL)
        time.sleep(ETL_INTERVAL)


if __name__ == "__main__":
    main()
