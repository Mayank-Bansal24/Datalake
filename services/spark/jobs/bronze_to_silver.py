"""
bronze_to_silver.py — Transform raw Bronze data into cleaned Silver tables.

Transformations performed:
  • Customers: deduplicate by customer_id (keep latest), validate email,
    coalesce nulls with sensible defaults.
  • Orders: enrich with customer name/email from silver.customers,
    validate status values, pass through items_json.
  • Payments: enrich with order details from silver.orders,
    validate amounts > 0, normalise payment_method to lowercase.
"""

import logging

from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F
from pyspark.sql.window import Window

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("bronze_to_silver")

# Valid order statuses — anything outside this set is tagged as "unknown"
VALID_ORDER_STATUSES: set[str] = {
    "pending",
    "confirmed",
    "processing",
    "shipped",
    "delivered",
    "cancelled",
    "refunded",
}


# ---------------------------------------------------------------------------
# Individual transformations
# ---------------------------------------------------------------------------


def transform_customers(spark: SparkSession) -> int:
    """Deduplicate and clean raw customers → silver.customers.

    Returns:
        Number of rows written, or 0 if the source table is empty.
    """
    logger.info("── Customers: Bronze → Silver ──")

    raw: DataFrame = spark.table("bronze.raw_customers")
    if raw.head(1) is None or raw.count() == 0:
        logger.info("   ⏭  bronze.raw_customers is empty — skipping")
        return 0

    # Deduplicate: keep the row with the latest created_at per customer_id
    window = Window.partitionBy("customer_id").orderBy(F.col("created_at").desc())
    deduped = (
        raw.withColumn("_row_num", F.row_number().over(window))
        .filter(F.col("_row_num") == 1)
        .drop("_row_num")
    )

    # Validate email with a basic regex pattern
    email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    cleaned = deduped.withColumn(
        "email",
        F.when(F.col("email").rlike(email_regex), F.col("email")).otherwise(None),
    )

    # Coalesce nulls with defaults
    cleaned = (
        cleaned.withColumn("name", F.coalesce(F.col("name"), F.lit("Unknown")))
        .withColumn("phone", F.coalesce(F.col("phone"), F.lit("")))
        .withColumn("address", F.coalesce(F.col("address"), F.lit("")))
    )

    row_count: int = cleaned.count()
    cleaned.writeTo("silver.customers").overwritePartitions()
    logger.info("   ✓ Wrote %d rows to silver.customers", row_count)
    return row_count


def transform_orders(spark: SparkSession) -> int:
    """Enrich and validate raw orders → silver.orders.

    Returns:
        Number of rows written, or 0 if the source table is empty.
    """
    logger.info("── Orders: Bronze → Silver ──")

    raw: DataFrame = spark.table("bronze.raw_orders")
    if raw.head(1) is None or raw.count() == 0:
        logger.info("   ⏭  bronze.raw_orders is empty — skipping")
        return 0

    customers: DataFrame = spark.table("silver.customers").select(
        F.col("customer_id"),
        F.col("name").alias("customer_name"),
        F.col("email").alias("customer_email"),
    )

    # Left-join so we keep orders even when the customer record is missing
    enriched = raw.join(customers, on="customer_id", how="left")

    # Fill missing customer info
    enriched = enriched.withColumn(
        "customer_name", F.coalesce(F.col("customer_name"), F.lit("Unknown"))
    ).withColumn(
        "customer_email", F.coalesce(F.col("customer_email"), F.lit(""))
    )

    # Validate / normalise status
    enriched = enriched.withColumn("status", F.lower(F.col("status")))
    valid_statuses_col = F.array(*[F.lit(s) for s in VALID_ORDER_STATUSES])
    enriched = enriched.withColumn(
        "status",
        F.when(
            F.array_contains(valid_statuses_col, F.col("status")),
            F.col("status"),
        ).otherwise(F.lit("unknown")),
    )

    # Select final columns in schema order
    result = enriched.select(
        "order_id",
        "customer_id",
        "customer_name",
        "customer_email",
        "status",
        "total_amount",
        "items_json",
        "created_at",
    )

    row_count: int = result.count()
    result.writeTo("silver.orders").overwritePartitions()
    logger.info("   ✓ Wrote %d rows to silver.orders", row_count)
    return row_count


def transform_payments(spark: SparkSession) -> int:
    """Enrich and validate raw payments → silver.payments.

    Returns:
        Number of rows written, or 0 if the source table is empty.
    """
    logger.info("── Payments: Bronze → Silver ──")

    raw: DataFrame = spark.table("bronze.raw_payments")
    if raw.head(1) is None or raw.count() == 0:
        logger.info("   ⏭  bronze.raw_payments is empty — skipping")
        return 0

    orders: DataFrame = spark.table("silver.orders").select(
        F.col("order_id"),
        F.col("customer_id"),
        F.col("status").alias("order_status"),
        F.col("total_amount").alias("order_amount"),
    )

    # Left-join with orders for enrichment
    enriched = raw.join(orders, on="order_id", how="left")

    # Fill missing order info
    enriched = (
        enriched.withColumn(
            "customer_id", F.coalesce(F.col("customer_id"), F.lit(""))
        )
        .withColumn(
            "order_status", F.coalesce(F.col("order_status"), F.lit("unknown"))
        )
        .withColumn(
            "order_amount", F.coalesce(F.col("order_amount"), F.lit(0.0))
        )
    )

    # Validate: keep only positive amounts
    enriched = enriched.filter(F.col("amount") > 0)

    # Normalise payment_method to lowercase
    enriched = enriched.withColumn(
        "payment_method", F.lower(F.col("payment_method"))
    )

    # Normalise status to lowercase
    enriched = enriched.withColumn("status", F.lower(F.col("status")))

    # Select final columns in schema order
    result = enriched.select(
        "payment_id",
        "order_id",
        "customer_id",
        "order_status",
        "order_amount",
        "amount",
        "payment_method",
        "status",
        "created_at",
    )

    row_count: int = result.count()
    result.writeTo("silver.payments").overwritePartitions()
    logger.info("   ✓ Wrote %d rows to silver.payments", row_count)
    return row_count


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def run_bronze_to_silver(spark: SparkSession) -> dict[str, int]:
    """Execute all Bronze → Silver transformations.

    Returns:
        Dict mapping table name → row count written.
    """
    logger.info("═══ Starting Bronze → Silver ETL ═══")

    counts: dict[str, int] = {}
    counts["silver.customers"] = transform_customers(spark)
    counts["silver.orders"] = transform_orders(spark)
    counts["silver.payments"] = transform_payments(spark)

    logger.info("═══ Bronze → Silver complete ═══")
    return counts


# ---------------------------------------------------------------------------
# Standalone entry-point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    spark = SparkSession.builder.appName("bronze_to_silver").getOrCreate()
    try:
        run_bronze_to_silver(spark)
    finally:
        spark.stop()
