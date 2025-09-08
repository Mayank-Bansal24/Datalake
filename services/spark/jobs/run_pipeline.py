"""
run_pipeline.py — Continuous ETL orchestrator for the Medallion Architecture.

Lifecycle:
  1. Initialise all Iceberg namespaces and tables (idempotent).
  2. Enter an infinite loop:
     a. Run Bronze → Silver transformations.
     b. Run Silver → Gold aggregations.
     c. Print a summary with row counts per layer.
     d. Sleep for ETL_INTERVAL_SECONDS (env var, default 30).
  3. Errors inside a cycle are caught and logged; the loop continues.
"""

import os
import sys
import time
import logging
import traceback

from pyspark.sql import SparkSession

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("etl_pipeline")

# ---------------------------------------------------------------------------
# Import sibling modules — they live in the same /opt/spark/jobs/ directory
# ---------------------------------------------------------------------------

# Ensure the jobs directory is on sys.path so we can import siblings
_jobs_dir = os.path.dirname(os.path.abspath(__file__))
if _jobs_dir not in sys.path:
    sys.path.insert(0, _jobs_dir)

from init_tables import initialize_all          # noqa: E402
from bronze_to_silver import run_bronze_to_silver  # noqa: E402
from silver_to_gold import run_silver_to_gold      # noqa: E402


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

ETL_INTERVAL_SECONDS: int = int(os.environ.get("ETL_INTERVAL_SECONDS", "30"))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _print_summary(
    cycle: int,
    silver_counts: dict[str, int],
    gold_counts: dict[str, int],
    elapsed: float,
) -> None:
    """Log a human-readable summary table after each ETL cycle."""
    border = "═" * 55
    logger.info(border)
    logger.info("  ETL Cycle #%d complete  (%.1fs)", cycle, elapsed)
    logger.info(border)

    logger.info("  %-38s %8s", "Silver Layer", "Rows")
    logger.info("  %s", "─" * 48)
    for table, count in silver_counts.items():
        logger.info("  %-38s %8d", table, count)

    logger.info("")
    logger.info("  %-38s %8s", "Gold Layer", "Rows")
    logger.info("  %s", "─" * 48)
    for table, count in gold_counts.items():
        logger.info("  %-38s %8d", table, count)

    logger.info(border)


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------


def main() -> None:
    """Entry-point: build SparkSession, init tables, run ETL loop."""
    spark = SparkSession.builder.appName("etl_pipeline").getOrCreate()

    # ------------------------------------------------------------------
    # Step 1 — Initialise namespaces & tables (safe to call every start)
    # ------------------------------------------------------------------
    logger.info("▶ Pipeline starting — initialising tables …")
    try:
        initialize_all(spark)
    except Exception:
        logger.error(
            "Failed to initialise tables — will retry next cycle.\n%s",
            traceback.format_exc(),
        )

    # ------------------------------------------------------------------
    # Step 2 — Continuous ETL loop
    # ------------------------------------------------------------------
    cycle: int = 0
    logger.info(
        "▶ Entering ETL loop  (interval = %ds)", ETL_INTERVAL_SECONDS
    )

    while True:
        cycle += 1
        logger.info("━━━ Cycle #%d started ━━━", cycle)
        cycle_start = time.time()

        silver_counts: dict[str, int] = {}
        gold_counts: dict[str, int] = {}

        try:
            # Bronze → Silver
            silver_counts = run_bronze_to_silver(spark)
        except Exception:
            logger.error(
                "Bronze → Silver failed in cycle #%d:\n%s",
                cycle,
                traceback.format_exc(),
            )

        try:
            # Silver → Gold
            gold_counts = run_silver_to_gold(spark)
        except Exception:
            logger.error(
                "Silver → Gold failed in cycle #%d:\n%s",
                cycle,
                traceback.format_exc(),
            )

        elapsed = time.time() - cycle_start
        _print_summary(cycle, silver_counts, gold_counts, elapsed)

        logger.info(
            "💤 Sleeping %ds until next cycle …", ETL_INTERVAL_SECONDS
        )
        time.sleep(ETL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
