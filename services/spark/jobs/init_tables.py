"""
init_tables.py — Initialize all Iceberg namespaces and tables.

Creates the bronze, silver, and gold namespaces and all tables
required by the Medallion Architecture ETL pipeline. Safe to run
repeatedly thanks to IF NOT EXISTS guards.
"""

import logging
from pyspark.sql import SparkSession

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("init_tables")


# ---------------------------------------------------------------------------
# Schema definitions per layer
# ---------------------------------------------------------------------------

NAMESPACES: list[str] = ["bronze", "silver", "gold"]

BRONZE_TABLES: dict[str, str] = {
    "bronze.raw_customers": """
        CREATE TABLE IF NOT EXISTS bronze.raw_customers (
            customer_id   STRING,
            name          STRING,
            email         STRING,
            phone         STRING,
            address       STRING,
            created_at    STRING
        ) USING iceberg
    """,
    "bronze.raw_orders": """
        CREATE TABLE IF NOT EXISTS bronze.raw_orders (
            order_id      STRING,
            customer_id   STRING,
            status        STRING,
            total_amount  DOUBLE,
            items_json    STRING,
            created_at    STRING
        ) USING iceberg
    """,
    "bronze.raw_payments": """
        CREATE TABLE IF NOT EXISTS bronze.raw_payments (
            payment_id      STRING,
            order_id        STRING,
            amount          DOUBLE,
            payment_method  STRING,
            status          STRING,
            created_at      STRING
        ) USING iceberg
    """,
}

SILVER_TABLES: dict[str, str] = {
    "silver.customers": """
        CREATE TABLE IF NOT EXISTS silver.customers (
            customer_id   STRING,
            name          STRING,
            email         STRING,
            phone         STRING,
            address       STRING,
            created_at    TIMESTAMP
        ) USING iceberg
    """,
    "silver.orders": """
        CREATE TABLE IF NOT EXISTS silver.orders (
            order_id        STRING,
            customer_id     STRING,
            customer_name   STRING,
            customer_email  STRING,
            status          STRING,
            total_amount    DOUBLE,
            items_json      STRING,
            created_at      TIMESTAMP
        ) USING iceberg
    """,
    "silver.payments": """
        CREATE TABLE IF NOT EXISTS silver.payments (
            payment_id      STRING,
            order_id        STRING,
            customer_id     STRING,
            order_status    STRING,
            order_amount    DOUBLE,
            amount          DOUBLE,
            payment_method  STRING,
            status          STRING,
            created_at      TIMESTAMP
        ) USING iceberg
    """,
}

GOLD_TABLES: dict[str, str] = {
    "gold.revenue_daily": """
        CREATE TABLE IF NOT EXISTS gold.revenue_daily (
            date             DATE,
            total_revenue    DOUBLE,
            order_count      LONG,
            avg_order_value  DOUBLE
        ) USING iceberg
    """,
    "gold.customer_lifetime_value": """
        CREATE TABLE IF NOT EXISTS gold.customer_lifetime_value (
            customer_id      STRING,
            customer_name    STRING,
            total_orders     LONG,
            total_spent      DOUBLE,
            avg_order_value  DOUBLE,
            first_order_date DATE,
            last_order_date  DATE
        ) USING iceberg
    """,
    "gold.order_status_summary": """
        CREATE TABLE IF NOT EXISTS gold.order_status_summary (
            status         STRING,
            order_count    LONG,
            total_revenue  DOUBLE
        ) USING iceberg
    """,
    "gold.payment_analytics": """
        CREATE TABLE IF NOT EXISTS gold.payment_analytics (
            payment_method  STRING,
            total_payments  LONG,
            total_amount    DOUBLE,
            success_rate    DOUBLE
        ) USING iceberg
    """,
    "gold.daily_customer_orders": """
        CREATE TABLE IF NOT EXISTS gold.daily_customer_orders (
            date            DATE,
            new_customers   LONG,
            total_orders    LONG,
            total_revenue   DOUBLE
        ) USING iceberg
    """,
}

ALL_TABLES: dict[str, str] = {**BRONZE_TABLES, **SILVER_TABLES, **GOLD_TABLES}


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------


def create_namespaces(spark: SparkSession) -> None:
    """Create bronze / silver / gold namespaces if they don't exist."""
    for ns in NAMESPACES:
        spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {ns}")
        logger.info("✓ Namespace '%s' ready", ns)


def create_tables(spark: SparkSession) -> None:
    """Create every table across all three layers."""
    for table_name, ddl in ALL_TABLES.items():
        spark.sql(ddl)
        logger.info("✓ Table '%s' ready", table_name)


def initialize_all(spark: SparkSession) -> None:
    """One-shot convenience: namespaces + tables."""
    logger.info("═══ Initializing Iceberg namespaces & tables ═══")
    create_namespaces(spark)
    create_tables(spark)
    logger.info("═══ Initialization complete ═══")


# ---------------------------------------------------------------------------
# Standalone entry-point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    spark = SparkSession.builder.appName("init_tables").getOrCreate()
    try:
        initialize_all(spark)
    finally:
        spark.stop()
