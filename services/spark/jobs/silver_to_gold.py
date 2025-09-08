"""
silver_to_gold.py — Aggregate Silver data into Gold analytics tables.

Aggregations produced:
  • gold.revenue_daily          — daily revenue, order count, avg order value
  • gold.customer_lifetime_value — per-customer spend totals and averages
  • gold.order_status_summary   — counts and totals grouped by status
  • gold.payment_analytics      — payment method totals and success rate
  • gold.daily_customer_orders  — daily new-customer count, orders, revenue
"""

import logging

from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("silver_to_gold")


# ---------------------------------------------------------------------------
# Individual aggregations
# ---------------------------------------------------------------------------


def aggregate_revenue_daily(spark: SparkSession) -> int:
    """Daily revenue metrics from silver.orders → gold.revenue_daily."""
    logger.info("── Revenue Daily ──")

    orders: DataFrame = spark.table("silver.orders")
    if orders.head(1) is None or orders.count() == 0:
        logger.info("   ⏭  silver.orders is empty — skipping revenue_daily")
        return 0

    result = (
        orders.withColumn("date", F.to_date("created_at"))
        .groupBy("date")
        .agg(
            F.sum("total_amount").alias("total_revenue"),
            F.count("order_id").alias("order_count"),
            F.avg("total_amount").alias("avg_order_value"),
        )
        .orderBy("date")
    )

    row_count: int = result.count()
    result.writeTo("gold.revenue_daily").overwritePartitions()
    logger.info("   ✓ Wrote %d rows to gold.revenue_daily", row_count)
    return row_count


def aggregate_customer_lifetime_value(spark: SparkSession) -> int:
    """Per-customer spend metrics → gold.customer_lifetime_value."""
    logger.info("── Customer Lifetime Value ──")

    orders: DataFrame = spark.table("silver.orders")
    if orders.head(1) is None or orders.count() == 0:
        logger.info("   ⏭  silver.orders is empty — skipping customer_lifetime_value")
        return 0

    result = (
        orders.groupBy("customer_id", "customer_name")
        .agg(
            F.count("order_id").alias("total_orders"),
            F.sum("total_amount").alias("total_spent"),
            F.avg("total_amount").alias("avg_order_value"),
            F.min(F.to_date("created_at")).alias("first_order_date"),
            F.max(F.to_date("created_at")).alias("last_order_date"),
        )
        .orderBy(F.col("total_spent").desc())
    )

    row_count: int = result.count()
    result.writeTo("gold.customer_lifetime_value").overwritePartitions()
    logger.info("   ✓ Wrote %d rows to gold.customer_lifetime_value", row_count)
    return row_count


def aggregate_order_status_summary(spark: SparkSession) -> int:
    """Order counts and revenue grouped by status → gold.order_status_summary."""
    logger.info("── Order Status Summary ──")

    orders: DataFrame = spark.table("silver.orders")
    if orders.head(1) is None or orders.count() == 0:
        logger.info("   ⏭  silver.orders is empty — skipping order_status_summary")
        return 0

    result = orders.groupBy("status").agg(
        F.count("order_id").alias("order_count"),
        F.sum("total_amount").alias("total_revenue"),
    )

    row_count: int = result.count()
    result.writeTo("gold.order_status_summary").overwritePartitions()
    logger.info("   ✓ Wrote %d rows to gold.order_status_summary", row_count)
    return row_count


def aggregate_payment_analytics(spark: SparkSession) -> int:
    """Payment method metrics and success rate → gold.payment_analytics."""
    logger.info("── Payment Analytics ──")

    payments: DataFrame = spark.table("silver.payments")
    if payments.head(1) is None or payments.count() == 0:
        logger.info("   ⏭  silver.payments is empty — skipping payment_analytics")
        return 0

    result = payments.groupBy("payment_method").agg(
        F.count("payment_id").alias("total_payments"),
        F.sum("amount").alias("total_amount"),
        # Success rate = fraction of payments where status is "completed" or "success"
        F.avg(
            F.when(
                F.col("status").isin("completed", "success", "paid"), F.lit(1.0)
            ).otherwise(F.lit(0.0))
        ).alias("success_rate"),
    )

    row_count: int = result.count()
    result.writeTo("gold.payment_analytics").overwritePartitions()
    logger.info("   ✓ Wrote %d rows to gold.payment_analytics", row_count)
    return row_count


def aggregate_daily_customer_orders(spark: SparkSession) -> int:
    """Daily new-customer count, order count, revenue → gold.daily_customer_orders."""
    logger.info("── Daily Customer Orders ──")

    orders: DataFrame = spark.table("silver.orders")
    customers: DataFrame = spark.table("silver.customers")

    if orders.head(1) is None or orders.count() == 0:
        logger.info("   ⏭  silver.orders is empty — skipping daily_customer_orders")
        return 0

    # Daily order metrics
    daily_orders = (
        orders.withColumn("date", F.to_date("created_at"))
        .groupBy("date")
        .agg(
            F.count("order_id").alias("total_orders"),
            F.sum("total_amount").alias("total_revenue"),
        )
    )

    # Daily new customers (based on customer created_at)
    if customers.head(1) is not None and customers.count() > 0:
        daily_new_customers = (
            customers.withColumn("date", F.to_date("created_at"))
            .groupBy("date")
            .agg(F.countDistinct("customer_id").alias("new_customers"))
        )
    else:
        # No customer data — synthesise an empty frame with matching schema
        daily_new_customers = spark.createDataFrame(
            [], "date DATE, new_customers LONG"
        )

    # Full outer join so we capture days with only new customers or only orders
    result = (
        daily_orders.join(daily_new_customers, on="date", how="full_outer")
        .withColumn("new_customers", F.coalesce(F.col("new_customers"), F.lit(0)))
        .withColumn("total_orders", F.coalesce(F.col("total_orders"), F.lit(0)))
        .withColumn("total_revenue", F.coalesce(F.col("total_revenue"), F.lit(0.0)))
        .select("date", "new_customers", "total_orders", "total_revenue")
        .orderBy("date")
    )

    row_count: int = result.count()
    result.writeTo("gold.daily_customer_orders").overwritePartitions()
    logger.info("   ✓ Wrote %d rows to gold.daily_customer_orders", row_count)
    return row_count


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def run_silver_to_gold(spark: SparkSession) -> dict[str, int]:
    """Execute all Silver → Gold aggregations.

    Returns:
        Dict mapping table name → row count written.
    """
    logger.info("═══ Starting Silver → Gold ETL ═══")

    counts: dict[str, int] = {}
    counts["gold.revenue_daily"] = aggregate_revenue_daily(spark)
    counts["gold.customer_lifetime_value"] = aggregate_customer_lifetime_value(spark)
    counts["gold.order_status_summary"] = aggregate_order_status_summary(spark)
    counts["gold.payment_analytics"] = aggregate_payment_analytics(spark)
    counts["gold.daily_customer_orders"] = aggregate_daily_customer_orders(spark)

    logger.info("═══ Silver → Gold complete ═══")
    return counts


# ---------------------------------------------------------------------------
# Standalone entry-point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    spark = SparkSession.builder.appName("silver_to_gold").getOrCreate()
    try:
        run_silver_to_gold(spark)
    finally:
        spark.stop()
