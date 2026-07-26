"""
watermark_store.py — Persist ETL watermarks in nessie._meta.etl_watermarks.

Each row records the last Iceberg snapshot ID that was fully processed for a
Bronze table. On the next ETL cycle, bronze_to_silver reads only files appended
AFTER that snapshot, making the pipeline incremental.

The watermarks table lives in MinIO (via the Nessie catalog) so watermarks
survive container restarts and Spark session recreations.
"""

import logging
from datetime import datetime, timezone

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    LongType, StringType, StructField, StructType, TimestampType,
)

logger = logging.getLogger("watermark_store")

META_TABLE = "nessie._meta.etl_watermarks"

_SCHEMA = StructType([
    StructField("table_name",       StringType(),    nullable=False),
    StructField("last_snapshot_id", LongType(),      nullable=True),
    StructField("processed_at",     TimestampType(), nullable=False),
])


def read(spark: SparkSession) -> dict:
    """
    Read all watermarks from the metadata table.

    Returns:
        dict mapping table_name -> last_snapshot_id (int or None).
        Empty dict on first run (table exists but has no rows).
    """
    try:
        rows = spark.table(META_TABLE).collect()
        result = {r["table_name"]: r["last_snapshot_id"] for r in rows}
        logger.info("Watermarks loaded: %d entries", len(result))
        return result
    except Exception as exc:
        logger.warning("Could not read watermarks (first run?): %s", exc)
        return {}


def write(spark: SparkSession, updates: dict) -> None:
    """
    Upsert watermark entries into the metadata table.

    Args:
        updates: dict mapping table_name -> new_snapshot_id
    """
    if not updates:
        return

    now = datetime.now(timezone.utc)
    rows = [
        (table_name, snapshot_id, now)
        for table_name, snapshot_id in updates.items()
    ]
    df = spark.createDataFrame(rows, _SCHEMA)
    df.createOrReplaceTempView("_watermark_updates")

    spark.sql(f"""
        MERGE INTO {META_TABLE} AS target
        USING _watermark_updates AS source
        ON target.table_name = source.table_name
        WHEN MATCHED THEN UPDATE SET
            target.last_snapshot_id = source.last_snapshot_id,
            target.processed_at     = source.processed_at
        WHEN NOT MATCHED THEN INSERT *
    """)
    logger.info("Watermarks updated: %s", list(updates.keys()))
