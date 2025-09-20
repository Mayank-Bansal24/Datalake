"""
🏔️ Datalake Analytics Dashboard — Home

Main landing page with KPI metrics, recent activity feed, and auto-refresh
controls. Pulls summary stats from the FastAPI service and falls back to
direct Iceberg reads when the API is unavailable.
"""

import time
from datetime import datetime

import streamlit as st
import pandas as pd

from utils.data_loader import (
    fetch_stats,
    fetch_orders,
    fetch_customers,
    fetch_payments,
    load_iceberg_table,
    empty_state,
    FASTAPI_URL,
)

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Datalake Analytics",
    page_icon="🏔️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS for polished dark UI
# ---------------------------------------------------------------------------

st.markdown(
    """
    <style>
    /* KPI cards */
    div[data-testid="stMetric"] {
        background: linear-gradient(135deg, #1a1a3e 0%, #2d1b69 100%);
        border: 1px solid #7c3aed33;
        border-radius: 12px;
        padding: 20px 16px 16px 16px;
        box-shadow: 0 4px 24px rgba(124,58,237,0.10);
    }
    div[data-testid="stMetric"] label {
        color: #a5b4fc !important;
        font-size: 0.85rem !important;
        font-weight: 600 !important;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        font-size: 2rem !important;
        font-weight: 700 !important;
    }

    /* Sidebar branding */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f0f23 0%, #1a1a3e 100%);
    }

    /* Links section */
    .link-card {
        background: #1a1a3e;
        border: 1px solid #2d2d5e;
        border-radius: 8px;
        padding: 12px 16px;
        margin-bottom: 8px;
        transition: border-color 0.2s;
    }
    .link-card:hover {
        border-color: #7c3aed;
    }
    .link-card a {
        color: #a5b4fc !important;
        text-decoration: none !important;
        font-weight: 500;
    }

    /* Activity feed rows */
    .activity-row {
        background: #1a1a3e;
        border-left: 3px solid #7c3aed;
        border-radius: 0 8px 8px 0;
        padding: 10px 14px;
        margin-bottom: 6px;
        font-size: 0.9rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar — refresh controls
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown("### ⚡ Auto-Refresh")
    auto_refresh = st.toggle("Enable auto-refresh", value=False)
    refresh_interval = st.selectbox(
        "Interval",
        options=[5, 10, 30, 60],
        index=1,
        format_func=lambda x: f"{x} seconds",
        disabled=not auto_refresh,
    )
    if st.button("🔄 Refresh Now", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.divider()
    st.markdown(
        f"🕐 Last refreshed  \n"
        f"**{datetime.now().strftime('%H:%M:%S')}**"
    )

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.markdown(
    """
    <div style="text-align:center; padding: 10px 0 4px 0;">
        <h1 style="margin-bottom:0; font-size:2.4rem;">
            🏔️ Datalake Analytics Dashboard
        </h1>
        <p style="color:#94a3b8; font-size:1.05rem; margin-top:4px;">
            Real-time insights from the Medallion architecture &nbsp;·&nbsp; Bronze → Silver → Gold
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("")

# ---------------------------------------------------------------------------
# KPI Metrics
# ---------------------------------------------------------------------------

stats = fetch_stats()

# If the stats endpoint returned data, use it; otherwise aggregate from raw data
total_customers = stats.get("total_customers")
total_orders = stats.get("total_orders")
total_revenue = stats.get("total_revenue")
total_payments = stats.get("total_payments")

# Fall back to fetching individual endpoints / Iceberg tables
if total_customers is None:
    customers_df = fetch_customers()
    if customers_df.empty:
        customers_df = load_iceberg_table("gold", "customer_lifetime_value")
    if customers_df.empty:
        customers_df = load_iceberg_table("bronze", "customers")
    total_customers = len(customers_df) if not customers_df.empty else 0

if total_orders is None:
    orders_df = fetch_orders()
    if orders_df.empty:
        orders_df = load_iceberg_table("gold", "order_status_summary")
    if orders_df.empty:
        orders_df = load_iceberg_table("bronze", "orders")
    total_orders = len(orders_df) if not orders_df.empty else 0
else:
    orders_df = fetch_orders()

if total_revenue is None:
    if not stats:
        # Try gold table
        rev_df = load_iceberg_table("gold", "revenue_daily")
        if not rev_df.empty and "revenue" in rev_df.columns:
            total_revenue = float(rev_df["revenue"].sum())
        elif not orders_df.empty:
            amt_col = next(
                (c for c in orders_df.columns if c in ("amount", "total", "order_total", "total_amount")),
                None,
            )
            if amt_col:
                total_revenue = float(orders_df[amt_col].sum())
            else:
                total_revenue = 0.0
        else:
            total_revenue = 0.0

if total_payments is None:
    payments_df = fetch_payments()
    if payments_df.empty:
        payments_df = load_iceberg_table("bronze", "payments")
    total_payments = len(payments_df) if not payments_df.empty else 0

# Render
kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("👥 Total Customers", f"{total_customers:,}")
kpi2.metric("📦 Total Orders", f"{total_orders:,}")
kpi3.metric("💰 Total Revenue", f"${total_revenue:,.2f}" if isinstance(total_revenue, (int, float)) else "$0.00")
kpi4.metric("💳 Total Payments", f"{total_payments:,}")

st.markdown("")

# ---------------------------------------------------------------------------
# Recent Activity Feed
# ---------------------------------------------------------------------------

st.subheader("📋 Recent Activity")

if orders_df is None or (isinstance(orders_df, pd.DataFrame) and orders_df.empty):
    orders_df = fetch_orders()
if orders_df is None or (isinstance(orders_df, pd.DataFrame) and orders_df.empty):
    orders_df = load_iceberg_table("bronze", "orders")

if isinstance(orders_df, pd.DataFrame) and not orders_df.empty:
    # Determine the timestamp column for sorting
    time_col = next(
        (c for c in orders_df.columns if c in ("created_at", "order_date", "timestamp", "ingested_at")),
        None,
    )
    display_df = orders_df.copy()
    if time_col:
        display_df[time_col] = pd.to_datetime(display_df[time_col], errors="coerce")
        display_df = display_df.sort_values(time_col, ascending=False)

    recent = display_df.head(10)

    # Pick useful columns to display
    show_cols = [c for c in recent.columns if c not in ("_ingested_at",)]
    if len(show_cols) > 8:
        show_cols = show_cols[:8]

    st.dataframe(
        recent[show_cols].reset_index(drop=True),
        use_container_width=True,
        hide_index=True,
    )
else:
    empty_state("No orders recorded yet")

st.markdown("")

# ---------------------------------------------------------------------------
# Quick Links footer
# ---------------------------------------------------------------------------

st.subheader("🔗 Quick Links")
link_cols = st.columns(4)

with link_cols[0]:
    st.markdown(
        """
        <div class="link-card">
            <a href="http://localhost:8000/docs" target="_blank">📡 FastAPI Docs</a>
            <br/><small style="color:#64748b">REST API & Swagger UI</small>
        </div>
        """,
        unsafe_allow_html=True,
    )

with link_cols[1]:
    st.markdown(
        """
        <div class="link-card">
            <a href="http://localhost:9001" target="_blank">🗄️ MinIO Console</a>
            <br/><small style="color:#64748b">Object storage browser</small>
        </div>
        """,
        unsafe_allow_html=True,
    )

with link_cols[2]:
    st.markdown(
        """
        <div class="link-card">
            <a href="http://localhost:8080" target="_blank">⚡ Spark UI</a>
            <br/><small style="color:#64748b">Cluster & job monitoring</small>
        </div>
        """,
        unsafe_allow_html=True,
    )

with link_cols[3]:
    st.markdown(
        """
        <div class="link-card">
            <a href="http://localhost:19120" target="_blank">🌿 Nessie</a>
            <br/><small style="color:#64748b">Catalog & version control</small>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Auto-refresh loop
# ---------------------------------------------------------------------------

if auto_refresh:
    time.sleep(refresh_interval)
    st.rerun()
