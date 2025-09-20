"""
Data loading utilities for the Datalake Analytics Dashboard.

Provides two data access paths:
1. REST API — fetches data from the FastAPI ingestion service
2. Iceberg Direct — reads Gold/Silver/Bronze tables via PyIceberg

All loaders use Streamlit's caching with a 10-second TTL so the dashboard
stays responsive while still reflecting near-real-time changes.
"""

import os
import time
import logging
from typing import Any, Dict, List, Optional

import pandas as pd
import requests
import streamlit as st
from pyiceberg.catalog import load_catalog
from pyiceberg.exceptions import (
    NoSuchNamespaceError,
    NoSuchTableError,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

FASTAPI_URL: str = os.getenv("FASTAPI_URL", "http://fastapi:8000")
NESSIE_URI: str = os.getenv("NESSIE_URI", "http://nessie:19120/iceberg")
NESSIE_API_URI: str = os.getenv("NESSIE_API_URI", "http://nessie:19120/api/v2")
MINIO_ENDPOINT: str = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
AWS_ACCESS_KEY_ID: str = os.getenv("AWS_ACCESS_KEY_ID", "admin")
AWS_SECRET_ACCESS_KEY: str = os.getenv("AWS_SECRET_ACCESS_KEY", "minio_secret_2025")
MINIO_BUCKET: str = os.getenv("MINIO_BUCKET", "warehouse")

# Plotly color palette used across all pages
COLOR_SEQUENCE: List[str] = [
    "#7c3aed", "#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#ec4899",
]

# Plotly dark-theme layout defaults
PLOTLY_LAYOUT: Dict[str, Any] = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#e2e8f0"),
    xaxis=dict(gridcolor="#2d2d5e"),
    yaxis=dict(gridcolor="#2d2d5e"),
)

# Maximum number of retry attempts for HTTP calls
MAX_RETRIES: int = 3
RETRY_DELAY_S: float = 1.0


# ---------------------------------------------------------------------------
# Iceberg Catalog
# ---------------------------------------------------------------------------


def get_catalog():
    """Return a PyIceberg REST catalog pointing at Nessie."""
    return load_catalog(
        "nessie",
        **{
            "type": "rest",
            "uri": NESSIE_URI,
            "s3.endpoint": MINIO_ENDPOINT,
            "s3.access-key-id": AWS_ACCESS_KEY_ID,
            "s3.secret-access-key": AWS_SECRET_ACCESS_KEY,
            "warehouse": MINIO_BUCKET,
        },
    )


@st.cache_data(ttl=10, show_spinner=False)
def load_iceberg_table(namespace: str, table_name: str) -> pd.DataFrame:
    """
    Load an Iceberg table into a pandas DataFrame.

    Parameters
    ----------
    namespace : str
        The Iceberg namespace (e.g. ``"gold"``, ``"silver"``, ``"bronze"``).
    table_name : str
        The table name within the namespace.

    Returns
    -------
    pd.DataFrame
        Full table scan as a DataFrame, or an empty DataFrame on failure.
    """
    try:
        catalog = get_catalog()
        table = catalog.load_table(f"{namespace}.{table_name}")
        return table.scan().to_pandas()
    except (NoSuchNamespaceError, NoSuchTableError):
        logger.warning("Table %s.%s does not exist yet.", namespace, table_name)
        return pd.DataFrame()
    except Exception as exc:
        logger.error("Failed to load %s.%s: %s", namespace, table_name, exc)
        return pd.DataFrame()


@st.cache_data(ttl=10, show_spinner=False)
def get_table_row_count(namespace: str, table_name: str) -> Optional[int]:
    """Return the row count of an Iceberg table, or None on failure."""
    try:
        catalog = get_catalog()
        table = catalog.load_table(f"{namespace}.{table_name}")
        df = table.scan().to_pandas()
        return len(df)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# FastAPI helpers (with retry)
# ---------------------------------------------------------------------------


def _api_get(path: str, params: Optional[Dict[str, Any]] = None) -> Optional[Any]:
    """
    Perform a GET request against the FastAPI service with retry logic.

    Returns the parsed JSON body on success, or ``None`` on failure.
    """
    url = f"{FASTAPI_URL}{path}"
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            logger.warning(
                "API call %s failed (attempt %d/%d): %s",
                url, attempt, MAX_RETRIES, exc,
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY_S * attempt)
    return None


@st.cache_data(ttl=10, show_spinner=False)
def fetch_customers() -> pd.DataFrame:
    """Fetch customer records from FastAPI ``/api/customers``."""
    data = _api_get("/api/customers")
    if data and isinstance(data, list):
        return pd.DataFrame(data)
    if data and isinstance(data, dict) and "data" in data:
        return pd.DataFrame(data["data"])
    return pd.DataFrame()


@st.cache_data(ttl=10, show_spinner=False)
def fetch_orders() -> pd.DataFrame:
    """Fetch order records from FastAPI ``/api/orders``."""
    data = _api_get("/api/orders")
    if data and isinstance(data, list):
        return pd.DataFrame(data)
    if data and isinstance(data, dict) and "data" in data:
        return pd.DataFrame(data["data"])
    return pd.DataFrame()


@st.cache_data(ttl=10, show_spinner=False)
def fetch_payments() -> pd.DataFrame:
    """Fetch payment records from FastAPI ``/api/payments``."""
    data = _api_get("/api/payments")
    if data and isinstance(data, list):
        return pd.DataFrame(data)
    if data and isinstance(data, dict) and "data" in data:
        return pd.DataFrame(data["data"])
    return pd.DataFrame()


@st.cache_data(ttl=10, show_spinner=False)
def fetch_stats() -> Dict[str, Any]:
    """Fetch summary statistics from FastAPI ``/api/stats``."""
    data = _api_get("/api/stats")
    if data and isinstance(data, dict):
        return data
    return {}


# ---------------------------------------------------------------------------
# Nessie API helpers
# ---------------------------------------------------------------------------


@st.cache_data(ttl=10, show_spinner=False)
def fetch_nessie_branches() -> List[Dict[str, Any]]:
    """Fetch branch list from the Nessie v2 API."""
    try:
        resp = requests.get(f"{NESSIE_API_URI}/trees", timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return data.get("references", [])
    except Exception as exc:
        logger.error("Failed to fetch Nessie branches: %s", exc)
        return []


@st.cache_data(ttl=10, show_spinner=False)
def fetch_nessie_commit_log(branch: str = "main", max_records: int = 20) -> List[Dict[str, Any]]:
    """Fetch the commit log for a Nessie branch."""
    try:
        resp = requests.get(
            f"{NESSIE_API_URI}/trees/{branch}/history",
            params={"maxRecords": max_records},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("logEntries", [])
    except Exception as exc:
        logger.error("Failed to fetch Nessie commit log: %s", exc)
        return []


@st.cache_data(ttl=10, show_spinner=False)
def fetch_nessie_tables() -> List[str]:
    """List all table entries from the Nessie catalog via content listing."""
    try:
        resp = requests.get(
            f"{NESSIE_API_URI}/trees/main/entries",
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        entries = data.get("entries", [])
        return [
            ".".join(e.get("name", {}).get("elements", []))
            for e in entries
            if e.get("type") in ("ICEBERG_TABLE", "TABLE")
        ]
    except Exception as exc:
        logger.error("Failed to list Nessie tables: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Convenience loaders — Gold layer with Bronze fallback
# ---------------------------------------------------------------------------


@st.cache_data(ttl=10, show_spinner=False)
def load_gold_or_fallback(
    gold_table: str,
    bronze_table: Optional[str] = None,
) -> pd.DataFrame:
    """
    Try loading a Gold table; if it doesn't exist, fall back to Bronze.

    Parameters
    ----------
    gold_table : str
        Table name in the ``gold`` namespace.
    bronze_table : str, optional
        Fallback table name in the ``bronze`` namespace.

    Returns
    -------
    pd.DataFrame
    """
    df = load_iceberg_table("gold", gold_table)
    if df.empty and bronze_table:
        df = load_iceberg_table("bronze", bronze_table)
    return df


def empty_state(message: str = "No data available yet.") -> None:
    """Display a friendly empty-state placeholder."""
    st.info(
        f"📭 **{message}**\n\n"
        "Data will appear here once the ETL pipeline processes the first batch. "
        "Ingest some records via the FastAPI service to get started!",
        icon="ℹ️",
    )
