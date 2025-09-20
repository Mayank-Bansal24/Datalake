"""
🔧 Pipeline Health

Medallion layer row counts, data-freshness indicators, Nessie catalog info
(branches, commit log, table listing), and MinIO storage overview.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List

import streamlit as st
import pandas as pd
import requests

from utils.data_loader import (
    get_table_row_count,
    fetch_nessie_branches,
    fetch_nessie_commit_log,
    fetch_nessie_tables,
    load_iceberg_table,
    get_catalog,
    NESSIE_API_URI,
    MINIO_ENDPOINT,
    PLOTLY_LAYOUT,
    COLOR_SEQUENCE,
    FASTAPI_URL,
)

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Pipeline Health", page_icon="🔧", layout="wide")
st.title("🔧 Pipeline Health")
st.caption("Medallion architecture status, Nessie catalog, and infrastructure health")

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------

st.markdown(
    """
    <style>
    .health-good { color: #10b981; font-weight: 700; }
    .health-warn { color: #f59e0b; font-weight: 700; }
    .health-bad  { color: #ef4444; font-weight: 700; }
    .layer-card {
        background: linear-gradient(135deg, #1a1a3e 0%, #2d1b69 100%);
        border: 1px solid #7c3aed33;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
    }
    .layer-card h3 { margin-bottom: 4px; }
    .layer-card .count { font-size: 2rem; font-weight: 700; color: #e2e8f0; }
    .commit-entry {
        background: #1a1a3e;
        border-left: 3px solid #7c3aed;
        border-radius: 0 8px 8px 0;
        padding: 10px 14px;
        margin-bottom: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Medallion layer row counts
# ---------------------------------------------------------------------------

st.subheader("📊 Medallion Layer Row Counts")

# Define known tables per layer
LAYER_TABLES: Dict[str, List[str]] = {
    "bronze": ["customers", "orders", "payments"],
    "silver": ["customers", "orders", "payments"],
    "gold": ["customer_lifetime_value", "order_status_summary", "revenue_daily"],
}

layer_cols = st.columns(3)

for idx, (layer, tables) in enumerate(LAYER_TABLES.items()):
    with layer_cols[idx]:
        emoji = {"bronze": "🥉", "silver": "🥈", "gold": "🥇"}[layer]
        st.markdown(f"### {emoji} {layer.title()}")

        total_rows = 0
        table_info = []

        for table_name in tables:
            count = get_table_row_count(layer, table_name)
            if count is not None:
                total_rows += count
                table_info.append({"Table": table_name, "Rows": f"{count:,}"})
            else:
                table_info.append({"Table": table_name, "Rows": "—"})

        st.metric(f"Total Rows", f"{total_rows:,}")

        if table_info:
            st.dataframe(
                pd.DataFrame(table_info),
                use_container_width=True,
                hide_index=True,
            )

st.markdown("")

# ---------------------------------------------------------------------------
# Data freshness indicators
# ---------------------------------------------------------------------------

st.subheader("⏱️ Data Freshness")

freshness_data = []

for layer in ["bronze", "silver", "gold"]:
    for table_name in LAYER_TABLES.get(layer, []):
        try:
            catalog = get_catalog()
            table = catalog.load_table(f"{layer}.{table_name}")
            # Try to get snapshot info
            current = table.current_snapshot()
            if current and current.timestamp_ms:
                ts = datetime.fromtimestamp(current.timestamp_ms / 1000, tz=timezone.utc)
                age = datetime.now(tz=timezone.utc) - ts
                age_str = (
                    f"{int(age.total_seconds() // 60)} min ago"
                    if age.total_seconds() < 3600
                    else f"{int(age.total_seconds() // 3600)} hr ago"
                )
                freshness_data.append({
                    "Layer": layer.title(),
                    "Table": table_name,
                    "Last Updated": ts.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "Age": age_str,
                })
            else:
                freshness_data.append({
                    "Layer": layer.title(),
                    "Table": table_name,
                    "Last Updated": "No snapshots",
                    "Age": "—",
                })
        except Exception:
            freshness_data.append({
                "Layer": layer.title(),
                "Table": table_name,
                "Last Updated": "Table not found",
                "Age": "—",
            })

if freshness_data:
    st.dataframe(
        pd.DataFrame(freshness_data),
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("No freshness data available yet.")

st.markdown("")

# ---------------------------------------------------------------------------
# Nessie catalog info
# ---------------------------------------------------------------------------

st.subheader("🌿 Nessie Catalog")

nessie_left, nessie_right = st.columns(2)

# Branches
with nessie_left:
    st.markdown("#### Branches")
    branches = fetch_nessie_branches()
    if branches:
        branch_rows = []
        for b in branches:
            bname = b.get("name", "unknown")
            btype = b.get("type", "BRANCH")
            bhash = b.get("hash", "")[:12]
            branch_rows.append({
                "Name": bname,
                "Type": btype,
                "Hash": bhash,
            })
        st.dataframe(
            pd.DataFrame(branch_rows),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No branches found or Nessie is not reachable.")

# Table listing
with nessie_right:
    st.markdown("#### Registered Tables")
    tables = fetch_nessie_tables()
    if tables:
        table_rows = [{"Table": t} for t in sorted(tables)]
        st.dataframe(
            pd.DataFrame(table_rows),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No tables registered in Nessie yet.")

st.markdown("")

# ---------------------------------------------------------------------------
# Nessie commit log
# ---------------------------------------------------------------------------

st.subheader("📜 Recent Commits (main)")

commits = fetch_nessie_commit_log("main", max_records=15)

if commits:
    for entry in commits:
        commit_meta = entry.get("commitMeta", {})
        msg = commit_meta.get("message", "No message")
        author = commit_meta.get("authors", ["unknown"])
        if isinstance(author, list):
            author = ", ".join(author) if author else "system"
        ts_ms = commit_meta.get("commitTime")
        if ts_ms:
            try:
                # commitTime may be ISO string or epoch ms
                if isinstance(ts_ms, str):
                    ts_display = ts_ms[:19]
                else:
                    ts_display = datetime.fromtimestamp(
                        ts_ms / 1000, tz=timezone.utc
                    ).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                ts_display = str(ts_ms)
        else:
            ts_display = "—"

        commit_hash = commit_meta.get("hash", entry.get("commitHash", ""))[:12]

        st.markdown(
            f"""
            <div class="commit-entry">
                <strong>{msg}</strong><br/>
                <small style="color:#94a3b8">
                    🕐 {ts_display} &nbsp;·&nbsp; 👤 {author} &nbsp;·&nbsp;
                    <code>{commit_hash}</code>
                </small>
            </div>
            """,
            unsafe_allow_html=True,
        )
else:
    st.info("No commits found — the commit log will populate after the ETL pipeline runs.")

st.markdown("")

# ---------------------------------------------------------------------------
# Service connectivity check
# ---------------------------------------------------------------------------

st.subheader("🌐 Service Connectivity")

services = {
    "FastAPI": f"{FASTAPI_URL}/health",
    "Nessie": f"{NESSIE_API_URI}/config",
    "MinIO": f"{MINIO_ENDPOINT}/minio/health/live",
}

svc_cols = st.columns(len(services))

for idx, (name, url) in enumerate(services.items()):
    with svc_cols[idx]:
        try:
            resp = requests.get(url, timeout=5)
            if resp.status_code < 400:
                st.markdown(f'<span class="health-good">✅ {name}</span>', unsafe_allow_html=True)
                st.caption(f"HTTP {resp.status_code}")
            else:
                st.markdown(f'<span class="health-warn">⚠️ {name}</span>', unsafe_allow_html=True)
                st.caption(f"HTTP {resp.status_code}")
        except Exception:
            st.markdown(f'<span class="health-bad">❌ {name}</span>', unsafe_allow_html=True)
            st.caption("Unreachable")
