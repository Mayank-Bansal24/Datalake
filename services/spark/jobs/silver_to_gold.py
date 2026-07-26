"""
silver_to_gold.py — Spark batch job: Silver → Gold (loan analytics aggregations).

Performance optimisations (vs original):
  - Silver DataFrames are loaded ONCE with column pruning at run() level and
    cached in memory. Individual agg functions receive pre-loaded DFs instead
    of re-reading from the catalog (eliminates 3-4x redundant Parquet scans).
  - rdd.isEmpty() replaces df.count()==0 for empty-table guards — short-circuits
    after reading the first partition rather than scanning the whole table.
  - silver.branches is F.broadcast()-ed: it is tiny (~10 rows) so broadcasting
    eliminates the shuffle join entirely for branch-enriched aggregations.

Rate/ratio fields are stored as DECIMAL FRACTIONS (0.0–1.0), NOT percentages,
to match the frontend’s formatPct() which multiplies by 100 for display.
Credit band keys use UPPERCASE_WITH_UNDERSCORE to match BAND_CONFIG in the
frontend customers page.
"""

import logging

from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F

logger = logging.getLogger("silver_to_gold")


def agg_portfolio_summary(accounts: DataFrame) -> None:
    try:
        if accounts.rdd.isEmpty():
            logger.info("silver.loan_accounts empty — skipping portfolio_summary")
            return
        result = accounts.agg(
            F.count("*").alias("total_loans"),
            F.sum(F.when(F.col("status") == "active", 1).otherwise(0)).alias("active_loans"),
            F.sum(F.when(F.col("status") == "closed", 1).otherwise(0)).alias("closed_loans"),
            F.sum(F.when(F.col("status") == "defaulted", 1).otherwise(0)).alias("defaulted_loans"),
            F.sum("principal_amount").alias("total_principal"),
            F.sum("outstanding_balance").alias("total_outstanding"),
            F.sum("total_paid").alias("total_collected"),
            F.avg("interest_rate").alias("avg_interest_rate"),
            F.sum(F.when(F.col("status") == "defaulted", 1).otherwise(0)).alias("npa_count"),
            F.sum(F.when(F.col("status") == "defaulted", F.col("outstanding_balance")).otherwise(0)).alias("npa_amount"),
        ).withColumn("snapshot_date", F.current_date())
        result.writeTo("nessie.gold.portfolio_summary").createOrReplace()
        logger.info("gold.portfolio_summary: 1 row")
    except Exception as e:
        logger.error("portfolio_summary failed: %s", e)


def agg_branch_performance(apps: DataFrame, accts: DataFrame, branches: DataFrame) -> None:
    try:
        if apps.rdd.isEmpty():
            logger.info("silver.loan_applications empty — skipping branch_performance")
            return
        app_agg = apps.groupBy("branch_id", "branch_name").agg(
            F.count("*").alias("total_applications"),
            F.sum(F.when(F.col("status").isin("approved", "disbursed", "active", "closed", "defaulted"), 1).otherwise(0)).alias("approved_count"),
            F.sum(F.when(F.col("status") == "rejected", 1).otherwise(0)).alias("rejected_count"),
        )

        acct_agg = accts.groupBy(F.col("branch_id").alias("a_branch_id")).agg(
            F.sum(F.when(F.col("status") == "active", 1).otherwise(0)).alias("active_loans"),
            F.sum("principal_amount").alias("total_disbursed"),
            F.sum("outstanding_balance").alias("outstanding_balance"),
            F.sum("total_paid").alias("total_paid"),
            F.sum(F.when(F.col("status") == "defaulted", 1).otherwise(0)).alias("npa_count"),
        )

        result = (
            app_agg
            .join(acct_agg, F.col("branch_id") == F.col("a_branch_id"), "left")
            .drop("a_branch_id")
            .withColumn(
                # FIX: store as 0.0–1.0 fraction, not 0–100 percentage
                "collection_efficiency",
                F.when(
                    (F.col("total_paid") + F.col("outstanding_balance")) > 0,
                    F.round(F.col("total_paid") / (F.col("total_paid") + F.col("outstanding_balance")), 4)
                ).otherwise(F.lit(0.0))
            )
            .fillna(0)
        )

        # branches is already broadcast at run() level — join for city/region enrichment
        result = result.join(branches, "branch_id", "left")
        result.writeTo("nessie.gold.branch_performance").createOrReplace()
        logger.info("gold.branch_performance: %d rows", result.count())
    except Exception as e:
        logger.error("branch_performance failed: %s", e)


def agg_application_funnel(apps: DataFrame) -> None:
    try:
        if apps.rdd.isEmpty():
            logger.info("silver.loan_applications empty — skipping application_funnel")
            return
        result = apps.groupBy("loan_type").agg(
            F.count("*").alias("applied_count"),
            F.sum(F.when(F.col("status") == "under_review", 1).otherwise(0)).alias("under_review_count"),
            F.sum(F.when(F.col("status") == "approved", 1).otherwise(0)).alias("approved_count"),
            F.sum(F.when(F.col("status") == "rejected", 1).otherwise(0)).alias("rejected_count"),
            F.sum(F.when(F.col("status") == "disbursed", 1).otherwise(0)).alias("disbursed_count"),
            F.sum(F.when(F.col("status") == "active", 1).otherwise(0)).alias("active_count"),
            F.sum(F.when(F.col("status") == "closed", 1).otherwise(0)).alias("closed_count"),
            F.sum(F.when(F.col("status") == "defaulted", 1).otherwise(0)).alias("defaulted_count"),
        ).withColumn(
            # FIX: 0.0–1.0 fraction
            "approval_rate",
            F.round(F.col("approved_count") / F.col("applied_count"), 4)
        ).withColumn(
            # FIX: 0.0–1.0 fraction
            "disbursement_rate",
            F.round(
                (F.col("disbursed_count") + F.col("active_count") + F.col("closed_count")) / F.col("applied_count"),
                4
            )
        )
        result.writeTo("nessie.gold.application_funnel").createOrReplace()
        logger.info("gold.application_funnel: %d rows", result.count())
    except Exception as e:
        logger.error("application_funnel failed: %s", e)


def agg_repayment_health(repayments: DataFrame) -> None:
    try:
        if repayments.rdd.isEmpty():
            logger.info("silver.emi_repayments empty — skipping repayment_health")
            return
        result = repayments.groupBy("loan_type").agg(
            F.count("*").alias("total_emis"),
            F.sum(F.when(F.col("status") == "on_time", 1).otherwise(0)).alias("on_time_count"),
            F.sum(F.when(F.col("status") == "late", 1).otherwise(0)).alias("late_count"),
            F.sum(F.when(F.col("status") == "defaulted", 1).otherwise(0)).alias("defaulted_count"),
            F.sum(F.when(F.col("status") == "prepaid", 1).otherwise(0)).alias("prepaid_count"),
            F.sum(F.coalesce("penalty_amount", F.lit(0))).alias("total_penalty"),
            F.avg(F.coalesce("days_overdue", F.lit(0))).alias("avg_days_overdue"),
        ).withColumn(
            # FIX: 0.0–1.0 fraction
            "on_time_rate", F.round(F.col("on_time_count") / F.col("total_emis"), 4)
        ).withColumn(
            # FIX: 0.0–1.0 fraction
            "default_rate", F.round(F.col("defaulted_count") / F.col("total_emis"), 4)
        )
        result.writeTo("nessie.gold.repayment_health").createOrReplace()
        logger.info("gold.repayment_health: %d rows", result.count())
    except Exception as e:
        logger.error("repayment_health failed: %s", e)


def agg_customer_credit_profile(customers: DataFrame, accounts: DataFrame) -> None:
    try:
        if customers.rdd.isEmpty():
            logger.info("silver.customers empty — skipping customer_credit_profile")
            return

        # FIX: band keys now match frontend BAND_CONFIG exactly (UPPERCASE_UNDERSCORE)
        # Thresholds aligned with frontend label descriptions
        c_with_band = customers.withColumn(
            "credit_band",
            F.when(F.col("credit_score") >= 750, "EXCELLENT")
            .when(F.col("credit_score") >= 700, "GOOD")
            .when(F.col("credit_score") >= 650, "FAIR")
            .when(F.col("credit_score") >= 600, "POOR")
            .otherwise("VERY_POOR")
        )

        acct_agg = accounts.groupBy(F.col("customer_id").alias("a_cid")).agg(
            F.sum("principal_amount").alias("total_loan_amount"),
            F.max(F.when(F.col("status") == "defaulted", 1).otherwise(0)).alias("has_default"),
        )

        joined = c_with_band.join(acct_agg, F.col("customer_id") == F.col("a_cid"), "left").drop("a_cid")

        result = joined.groupBy("credit_band").agg(
            F.count("*").alias("customer_count"),
            F.avg("annual_income").alias("avg_income"),
            F.sum(F.coalesce("total_loan_amount", F.lit(0))).alias("total_loan_amount"),
            F.avg(F.coalesce("total_loan_amount", F.lit(0))).alias("avg_loan_amount"),
            # FIX: 0.0–1.0 fraction
            F.round(F.avg(F.coalesce(F.col("has_default").cast("double"), F.lit(0))), 4).alias("default_rate"),
        )
        result.writeTo("nessie.gold.customer_credit_profile").createOrReplace()
        logger.info("gold.customer_credit_profile: %d rows", result.count())
    except Exception as e:
        logger.error("customer_credit_profile failed: %s", e)


def agg_monthly_disbursements(accounts: DataFrame) -> None:
    try:
        if accounts.rdd.isEmpty():
            logger.info("silver.loan_accounts empty — skipping monthly_disbursements")
            return
        result = accounts.withColumn(
            "month", F.date_format("disbursed_at", "yyyy-MM")
        ).groupBy("month", "loan_type").agg(
            F.count("*").alias("disbursement_count"),
            F.sum("principal_amount").alias("total_amount"),
            F.avg("principal_amount").alias("avg_amount"),
        ).orderBy("month", "loan_type")
        result.writeTo("nessie.gold.monthly_disbursements").createOrReplace()
        logger.info("gold.monthly_disbursements: %d rows", result.count())
    except Exception as e:
        logger.error("monthly_disbursements failed: %s", e)


def run(spark: SparkSession) -> None:
    logger.info("--- Silver → Gold ---")

    # ── Load & cache Silver DataFrames once with column pruning ────────────
    # Each DF is cached so repeated actions (count, write) don’t re-scan Parquet.
    # Column pruning pushes down to the Parquet reader — unneeded columns are
    # never read from disk.
    accounts = (
        spark.table("nessie.silver.loan_accounts")
        .select("account_id", "branch_id", "customer_id", "loan_type",
                "principal_amount", "outstanding_balance", "total_paid",
                "status", "interest_rate", "disbursed_at")
        .cache()
    )
    apps = (
        spark.table("nessie.silver.loan_applications")
        .select("application_id", "branch_id", "branch_name",
                "customer_id", "loan_type", "amount_requested", "status")
        .cache()
    )
    customers = (
        spark.table("nessie.silver.customers")
        .select("customer_id", "credit_score", "annual_income", "branch_id")
        .cache()
    )
    repayments = (
        spark.table("nessie.silver.emi_repayments")
        .select("repayment_id", "loan_type", "status",
                "penalty_amount", "days_overdue")
        .cache()
    )
    # Branches is tiny (~10 rows) — broadcast eliminates shuffle in all joins
    branches = F.broadcast(
        spark.table("nessie.silver.branches")
        .select("branch_id", "branch_name", "city", "region")
    )

    # ── Run aggregations ───────────────────────────────────────────
    agg_portfolio_summary(accounts)
    agg_branch_performance(apps, accounts, branches)
    agg_application_funnel(apps)
    agg_repayment_health(repayments)
    agg_customer_credit_profile(customers, accounts)
    agg_monthly_disbursements(accounts)

    # ── Release cached memory ───────────────────────────────────────
    for df in [accounts, apps, customers, repayments]:
        df.unpersist()

    logger.info("--- Silver → Gold complete ---")
