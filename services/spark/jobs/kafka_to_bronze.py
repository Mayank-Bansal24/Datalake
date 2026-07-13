"""
kafka_to_bronze.py — PySpark Structured Streaming: Kafka CDC → Bronze Iceberg.

Reads Debezium JSON CDC events from Kafka topics and writes raw data
into Bronze Iceberg tables, one table per loan domain entity.

Runs as an always-on streaming job submitted via spark-submit.
"""

import logging
import os

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("kafka_to_bronze")

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")

# ─── Topic → (iceberg_table, [columns]) mapping ───────────────────────────
TOPICS = {
    "cdc.public.branches": (
        "bronze.cdc_branches",
        ["branch_id", "branch_name", "city", "region", "ifsc_code",
         "address", "phone", "is_active", "created_at", "updated_at"],
    ),
    "cdc.public.customers": (
        "bronze.cdc_customers",
        ["customer_id", "customer_code", "full_name", "date_of_birth", "gender",
         "pan_number", "aadhar_number", "email", "phone", "address", "city",
         "state", "pincode", "annual_income", "credit_score", "kyc_status",
         "branch_id", "created_at", "updated_at"],
    ),
    "cdc.public.loan_officers": (
        "bronze.cdc_loan_officers",
        ["officer_id", "employee_id", "full_name", "email", "phone",
         "designation", "branch_id", "is_active", "joined_at",
         "created_at", "updated_at"],
    ),
    "cdc.public.loan_applications": (
        "bronze.cdc_loan_applications",
        ["application_id", "application_number", "customer_id", "officer_id",
         "branch_id", "loan_type", "amount_requested", "tenure_months",
         "purpose", "status", "applied_at", "reviewed_at", "decision_at",
         "rejection_reason", "created_at", "updated_at"],
    ),
    "cdc.public.loan_accounts": (
        "bronze.cdc_loan_accounts",
        ["account_id", "account_number", "application_id", "customer_id",
         "branch_id", "loan_type", "principal_amount", "interest_rate",
         "tenure_months", "emi_amount", "disbursed_at", "maturity_date",
         "outstanding_balance", "total_paid", "status",
         "created_at", "updated_at"],
    ),
    "cdc.public.emi_repayments": (
        "bronze.cdc_emi_repayments",
        ["repayment_id", "account_id", "customer_id", "emi_number",
         "due_date", "paid_date", "emi_amount", "principal_component",
         "interest_component", "penalty_amount", "total_paid",
         "payment_mode", "status", "days_overdue",
         "created_at", "updated_at"],
    ),
}


# ─── DDL for Bronze tables (all STRING + CDC metadata) ────────────────────

BRONZE_DDL = {
    "bronze.cdc_branches": """
        CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_branches (
            branch_id    STRING, branch_name STRING, city STRING,
            region       STRING, ifsc_code STRING, address STRING,
            phone        STRING, is_active STRING,
            created_at   STRING, updated_at STRING,
            _op          STRING, _ts_ms BIGINT,
            _kafka_topic STRING, _ingested_at TIMESTAMP
        ) USING iceberg
    """,
    "bronze.cdc_customers": """
        CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_customers (
            customer_id   STRING, customer_code STRING, full_name STRING,
            date_of_birth STRING, gender STRING, pan_number STRING,
            aadhar_number STRING, email STRING, phone STRING,
            address       STRING, city STRING, state STRING,
            pincode       STRING, annual_income STRING,
            credit_score  STRING, kyc_status STRING, branch_id STRING,
            created_at    STRING, updated_at STRING,
            _op           STRING, _ts_ms BIGINT,
            _kafka_topic  STRING, _ingested_at TIMESTAMP
        ) USING iceberg
    """,
    "bronze.cdc_loan_officers": """
        CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_loan_officers (
            officer_id   STRING, employee_id STRING, full_name STRING,
            email        STRING, phone STRING, designation STRING,
            branch_id    STRING, is_active STRING, joined_at STRING,
            created_at   STRING, updated_at STRING,
            _op          STRING, _ts_ms BIGINT,
            _kafka_topic STRING, _ingested_at TIMESTAMP
        ) USING iceberg
    """,
    "bronze.cdc_loan_applications": """
        CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_loan_applications (
            application_id     STRING, application_number STRING,
            customer_id        STRING, officer_id STRING, branch_id STRING,
            loan_type          STRING, amount_requested STRING,
            tenure_months      STRING, purpose STRING, status STRING,
            applied_at         STRING, reviewed_at STRING,
            decision_at        STRING, rejection_reason STRING,
            created_at         STRING, updated_at STRING,
            _op                STRING, _ts_ms BIGINT,
            _kafka_topic       STRING, _ingested_at TIMESTAMP
        ) USING iceberg
    """,
    "bronze.cdc_loan_accounts": """
        CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_loan_accounts (
            account_id          STRING, account_number STRING,
            application_id      STRING, customer_id STRING, branch_id STRING,
            loan_type           STRING, principal_amount STRING,
            interest_rate       STRING, tenure_months STRING,
            emi_amount          STRING, disbursed_at STRING,
            maturity_date       STRING, outstanding_balance STRING,
            total_paid          STRING, status STRING,
            created_at          STRING, updated_at STRING,
            _op                 STRING, _ts_ms BIGINT,
            _kafka_topic        STRING, _ingested_at TIMESTAMP
        ) USING iceberg
    """,
    "bronze.cdc_emi_repayments": """
        CREATE TABLE IF NOT EXISTS nessie.bronze.cdc_emi_repayments (
            repayment_id        STRING, account_id STRING, customer_id STRING,
            emi_number          STRING, due_date STRING, paid_date STRING,
            emi_amount          STRING, principal_component STRING,
            interest_component  STRING, penalty_amount STRING,
            total_paid          STRING, payment_mode STRING,
            status              STRING, days_overdue STRING,
            created_at          STRING, updated_at STRING,
            _op                 STRING, _ts_ms BIGINT,
            _kafka_topic        STRING, _ingested_at TIMESTAMP
        ) USING iceberg
    """,
}


def init_bronze_tables(spark: SparkSession) -> None:
    """Create Bronze namespaces and tables if they don't exist."""
    logger.info("Initializing Bronze tables ...")
    spark.sql("CREATE NAMESPACE IF NOT EXISTS nessie.bronze")
    for table_name, ddl in BRONZE_DDL.items():
        spark.sql(ddl)
        logger.info("  ✓ %s", table_name)


def make_process_batch(table_name: str, columns: list):
    """Return a foreachBatch function that parses CDC JSON and appends to Iceberg."""

    def process_batch(batch_df, batch_id):
        if batch_df.isEmpty():
            return
        try:
            value_col = F.col("value").cast("string")
            parsed = batch_df.select(
                F.get_json_object(value_col, "$.payload.op").alias("_op"),
                F.get_json_object(value_col, "$.payload.ts_ms").cast("long").alias("_ts_ms"),
                F.lit(table_name).alias("_kafka_topic"),
                F.current_timestamp().alias("_ingested_at"),
                *[
                    F.get_json_object(value_col, f"$.payload.after.{col}").alias(col)
                    for col in columns
                ],
            ).filter(F.col("_op").isin("c", "u", "r"))

            if not parsed.isEmpty():
                count = parsed.count()
                parsed.writeTo(f"nessie.{table_name}").append()
                logger.info("Batch %d → %s: wrote %d rows", batch_id, table_name, count)
        except Exception as e:
            logger.error("Error in batch %d for %s: %s", batch_id, table_name, e)

    return process_batch


def main() -> None:
    spark = SparkSession.builder.appName("kafka_to_bronze").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")

    logger.info("Starting Kafka → Bronze streaming pipeline")
    logger.info("Kafka brokers: %s", KAFKA_BOOTSTRAP_SERVERS)

    init_bronze_tables(spark)

    queries = []
    for topic, (table_name, columns) in TOPICS.items():
        logger.info("Starting stream for topic: %s → %s", topic, table_name)

        raw_stream = (
            spark.readStream.format("kafka")
            .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP_SERVERS)
            .option("subscribe", topic)
            .option("startingOffsets", "earliest")
            .option("failOnDataLoss", "false")
            .option("kafka.request.timeout.ms", "60000")
            .option("kafka.session.timeout.ms", "30000")
            .load()
        )

        query = (
            raw_stream.writeStream
            .foreachBatch(make_process_batch(table_name, columns))
            .option("checkpointLocation", f"/tmp/checkpoints/bronze/{table_name.replace('.', '_')}")
            .trigger(processingTime="10 seconds")
            .start()
        )
        queries.append(query)
        logger.info("  Stream started for %s", topic)

    logger.info("All %d streaming queries started. Waiting ...", len(queries))
    spark.streams.awaitAnyTermination()


if __name__ == "__main__":
    main()
