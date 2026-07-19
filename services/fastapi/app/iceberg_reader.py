"""
iceberg_reader.py — reads Gold Iceberg tables from Nessie/MinIO.

Exactly the same PyIceberg approach the original Streamlit frontend used,
but returns plain Python dicts/lists instead of Pandas DataFrames.
"""
import os
import logging
from typing import Any

logger = logging.getLogger("iceberg_reader")

# ── Lazy catalog singleton ────────────────────────────────────────────────────
_catalog = None


def _get_catalog():
    global _catalog
    if _catalog is not None:
        return _catalog
    try:
        from pyiceberg.catalog import load_catalog

        _catalog = load_catalog(
            "nessie",
            **{
                "type": "rest",
                "uri": os.getenv("NESSIE_URI", "http://nessie:19120/iceberg"),
                "s3.endpoint": os.getenv("MINIO_ENDPOINT", "http://minio:9000"),
                "s3.access-key-id": os.getenv("AWS_ACCESS_KEY_ID", "admin"),
                "s3.secret-access-key": os.getenv("AWS_SECRET_ACCESS_KEY", "minio_secret_2025"),
                "s3.path-style-access": "true",
                "py-io-impl": "pyiceberg.io.pyarrow.PyArrowFileIO",
            },
        )
        logger.info("Iceberg catalog connected via Nessie REST")
    except Exception as exc:
        logger.warning("Iceberg catalog not available: %s", exc)
        _catalog = None
    return _catalog


# ── Public helper ─────────────────────────────────────────────────────────────

def _arrow_to_rows(table) -> list[dict[str, Any]]:
    """Convert a PyArrow Table to a list of plain Python dicts."""
    import pyarrow as pa  # noqa: F401 — ensure it's importable
    batch = table.to_pydict()          # {col: [values, ...]}
    keys = list(batch.keys())
    length = len(batch[keys[0]]) if keys else 0
    rows = []
    for i in range(length):
        row = {}
        for k in keys:
            val = batch[k][i]
            # Convert non-JSON-safe types
            if hasattr(val, "item"):   # numpy scalar
                val = val.item()
            elif hasattr(val, "isoformat"):  # date / datetime
                val = val.isoformat()
            row[k] = val
        rows.append(row)
    return rows


def read_table(iceberg_table_name: str) -> list[dict[str, Any]]:
    """
    Read the latest snapshot of an Iceberg table and return rows as dicts.

    iceberg_table_name: e.g. "gold.portfolio_summary"

    Returns [] if the table does not exist yet (Spark hasn't populated it).
    """
    catalog = _get_catalog()
    if catalog is None:
        logger.warning("read_table(%s): catalog unavailable, returning []", iceberg_table_name)
        return []
    try:
        tbl = catalog.load_table(iceberg_table_name)
        arrow_table = tbl.scan().to_arrow()
        rows = _arrow_to_rows(arrow_table)
        logger.info("read_table(%s): %d rows", iceberg_table_name, len(rows))
        return rows
    except Exception as exc:
        logger.warning("read_table(%s) failed: %s", iceberg_table_name, exc)
        return []
