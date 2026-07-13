import os
import requests
import pandas as pd
import streamlit as st

FASTAPI_URL  = os.getenv("FASTAPI_URL", "http://fastapi:8000")
NESSIE_URI   = os.getenv("NESSIE_URI",  "http://nessie:19120/iceberg")
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
AWS_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID", "admin")
AWS_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "minio_secret_2025")


def get_catalog():
    from pyiceberg.catalog import load_catalog
    return load_catalog("nessie", **{
        "type": "rest",
        "uri": NESSIE_URI,
        "s3.endpoint": MINIO_ENDPOINT,
        "s3.access-key-id": AWS_ACCESS_KEY,
        "s3.secret-access-key": AWS_SECRET_KEY,
        "warehouse": "warehouse",
    })


@st.cache_data(ttl=30)
def load_table(table_name: str) -> pd.DataFrame:
    try:
        cat = get_catalog()
        tbl = cat.load_table(table_name)
        return tbl.scan().to_pandas()
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=10)
def get_fastapi_stats() -> dict:
    try:
        r = requests.get(f"{FASTAPI_URL}/api/stats", timeout=5)
        return r.json()
    except Exception:
        return {"total_customers": 0, "total_applications": 0,
                "total_disbursed": 0.0, "active_loans": 0,
                "defaulted_loans": 0, "total_outstanding": 0.0}


def fmt_cr(v) -> str:
    v = float(v or 0)
    if v >= 1e7:
        return f"₹{v/1e7:.2f} Cr"
    elif v >= 1e5:
        return f"₹{v/1e5:.2f} L"
    return f"₹{v:,.0f}"
