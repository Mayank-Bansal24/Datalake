"""PyIceberg catalog connection and Bronze-layer table initialization.

This module provides helper functions to:
  1. Connect to the Nessie REST catalog backed by MinIO / S3.
  2. Create the ``bronze`` namespace and the three raw tables
     (``raw_customers``, ``raw_orders``, ``raw_payments``) if they do not
     already exist.
  3. Append PyArrow record-batches to the relevant Iceberg tables.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Optional

import pyarrow as pa
from pyiceberg.catalog import Catalog, load_catalog
from pyiceberg.exceptions import (
    NamespaceAlreadyExistsError,
    NoSuchTableError,
    TableAlreadyExistsError,
)
from pyiceberg.schema import Schema
from pyiceberg.table import Table
from pyiceberg.types import (
    DoubleType,
    NestedField,
    StringType,
    TimestampType,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Iceberg schemas for the three Bronze-layer tables
# ---------------------------------------------------------------------------

CUSTOMERS_SCHEMA = Schema(
    NestedField(field_id=1, name="customer_id", field_type=StringType(), required=True),
    NestedField(field_id=2, name="name", field_type=StringType(), required=True),
    NestedField(field_id=3, name="email", field_type=StringType(), required=True),
    NestedField(field_id=4, name="phone", field_type=StringType(), required=False),
    NestedField(field_id=5, name="address", field_type=StringType(), required=False),
    NestedField(field_id=6, name="created_at", field_type=StringType(), required=True),
)

ORDERS_SCHEMA = Schema(
    NestedField(field_id=1, name="order_id", field_type=StringType(), required=True),
    NestedField(field_id=2, name="customer_id", field_type=StringType(), required=True),
    NestedField(field_id=3, name="status", field_type=StringType(), required=True),
    NestedField(field_id=4, name="total_amount", field_type=DoubleType(), required=True),
    NestedField(field_id=5, name="items_json", field_type=StringType(), required=True),
    NestedField(field_id=6, name="created_at", field_type=StringType(), required=True),
)

PAYMENTS_SCHEMA = Schema(
    NestedField(field_id=1, name="payment_id", field_type=StringType(), required=True),
    NestedField(field_id=2, name="order_id", field_type=StringType(), required=True),
    NestedField(field_id=3, name="amount", field_type=DoubleType(), required=True),
    NestedField(field_id=4, name="payment_method", field_type=StringType(), required=True),
    NestedField(field_id=5, name="status", field_type=StringType(), required=True),
    NestedField(field_id=6, name="created_at", field_type=StringType(), required=True),
)


# ---------------------------------------------------------------------------
# Catalog singleton
# ---------------------------------------------------------------------------

_catalog: Optional[Catalog] = None


def get_catalog() -> Catalog:
    """Return a cached Iceberg REST catalog instance.

    The catalog connects to Nessie's Iceberg REST interface and uses MinIO
    as the backing S3-compatible object store.
    """
    global _catalog
    if _catalog is None:
        _catalog = load_catalog(
            "nessie",
            **{
                "type": "rest",
                "uri": os.getenv("NESSIE_URI", "http://nessie:19120/iceberg"),
                "s3.endpoint": os.getenv("MINIO_ENDPOINT", "http://minio:9000"),
                "s3.access-key-id": os.getenv("AWS_ACCESS_KEY_ID", "admin"),
                "s3.secret-access-key": os.getenv(
                    "AWS_SECRET_ACCESS_KEY", "minio_secret_2025"
                ),
                "warehouse": os.getenv("MINIO_BUCKET", "warehouse"),
            },
        )
    return _catalog


# ---------------------------------------------------------------------------
# Table helpers
# ---------------------------------------------------------------------------

def _ensure_namespace(catalog: Catalog, namespace: str) -> None:
    """Create *namespace* if it does not already exist."""
    try:
        catalog.create_namespace(namespace)
        logger.info("Created namespace '%s'", namespace)
    except NamespaceAlreadyExistsError:
        logger.debug("Namespace '%s' already exists", namespace)
    except Exception as exc:
        # Some catalog implementations raise generic errors when the
        # namespace already exists.  We tolerate those and re-raise
        # everything else.
        if "already exists" in str(exc).lower():
            logger.debug("Namespace '%s' already exists (generic exc)", namespace)
        else:
            raise


def _ensure_table(
    catalog: Catalog, identifier: str, schema: Schema
) -> Table:
    """Create an Iceberg table if it does not already exist, then return it."""
    try:
        table = catalog.create_table(identifier, schema=schema)
        logger.info("Created table '%s'", identifier)
        return table
    except TableAlreadyExistsError:
        logger.debug("Table '%s' already exists", identifier)
        return catalog.load_table(identifier)
    except Exception as exc:
        if "already exists" in str(exc).lower():
            logger.debug("Table '%s' already exists (generic exc)", identifier)
            return catalog.load_table(identifier)
        raise


def init_tables(max_retries: int = 30, retry_delay: float = 2.0) -> None:
    """Initialise the Bronze namespace and raw tables with retry logic.

    Nessie / MinIO may not be healthy when the FastAPI container starts so
    we retry until the catalog is reachable.
    """
    for attempt in range(1, max_retries + 1):
        try:
            catalog = get_catalog()
            _ensure_namespace(catalog, "bronze")
            _ensure_table(catalog, "bronze.raw_customers", CUSTOMERS_SCHEMA)
            _ensure_table(catalog, "bronze.raw_orders", ORDERS_SCHEMA)
            _ensure_table(catalog, "bronze.raw_payments", PAYMENTS_SCHEMA)
            logger.info("All Bronze tables initialised successfully")
            return
        except Exception:
            if attempt == max_retries:
                logger.exception(
                    "Failed to initialise tables after %d attempts", max_retries
                )
                raise
            logger.warning(
                "Catalog not ready (attempt %d/%d) — retrying in %.1fs …",
                attempt,
                max_retries,
                retry_delay,
            )
            # Reset the cached catalog so we get a fresh connection next try
            global _catalog
            _catalog = None
            time.sleep(retry_delay)


# ---------------------------------------------------------------------------
# CRUD helpers
# ---------------------------------------------------------------------------

def load_table(identifier: str) -> Table:
    """Load an Iceberg table by fully-qualified name (e.g. ``bronze.raw_customers``)."""
    return get_catalog().load_table(identifier)


def append_to_table(identifier: str, table_data: pa.Table) -> None:
    """Append a PyArrow Table to the given Iceberg table."""
    iceberg_table = load_table(identifier)
    iceberg_table.append(table_data)


def scan_table(identifier: str) -> pa.Table:
    """Full-scan an Iceberg table and return the result as a PyArrow Table.

    Returns an empty table with the correct schema when the table is empty
    or not yet created.
    """
    try:
        iceberg_table = load_table(identifier)
        return iceberg_table.scan().to_arrow()
    except NoSuchTableError:
        logger.warning("Table '%s' not found — returning empty result", identifier)
        return pa.table({})
    except Exception as exc:
        logger.error("Error scanning table '%s': %s", identifier, exc)
        return pa.table({})
