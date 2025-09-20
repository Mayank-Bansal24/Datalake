"""
📦 Order Analytics

Order status distribution, orders-over-time bar chart, top products,
recent orders table with search, and order-value histogram.
Data sourced from ``gold.order_status_summary`` with fallback to ``bronze.orders``.
"""

import streamlit as st
import pandas as pd
import plotly.express as px

from utils.data_loader import (
    load_gold_or_fallback,
    load_iceberg_table,
    fetch_orders,
    empty_state,
    COLOR_SEQUENCE,
    PLOTLY_LAYOUT,
)

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Order Analytics", page_icon="📦", layout="wide")
st.title("📦 Order Analytics")
st.caption("Order distribution, trends, and product-level breakdowns")

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------

# Status summary from Gold
status_df = load_gold_or_fallback("order_status_summary", "orders")

# Full order data for deeper analysis
orders_df = fetch_orders()
if orders_df.empty:
    orders_df = load_iceberg_table("bronze", "orders")

# Use whichever is available
if status_df.empty and orders_df.empty:
    empty_state("No order data available yet")
    st.stop()

# Prefer orders_df for most charts; use status_df for pie if it has status info
working_df = orders_df if not orders_df.empty else status_df

# Normalise column names
col_map: dict[str, str] = {}
for candidate, target in [
    ("order_date", "date"), ("created_at", "date"), ("timestamp", "date"),
    ("amount", "total"), ("order_total", "total"), ("total_amount", "total"),
    ("order_status", "status"),
]:
    if candidate in working_df.columns and target not in working_df.columns:
        col_map[candidate] = target
working_df = working_df.rename(columns=col_map)

if "date" in working_df.columns:
    working_df["date"] = pd.to_datetime(working_df["date"], errors="coerce")

# ---------------------------------------------------------------------------
# KPI row
# ---------------------------------------------------------------------------

total_orders = len(working_df)
total_value = float(working_df["total"].sum()) if "total" in working_df.columns else 0.0
avg_value = total_value / total_orders if total_orders else 0.0

k1, k2, k3 = st.columns(3)
k1.metric("📦 Total Orders", f"{total_orders:,}")
k2.metric("💰 Total Order Value", f"${total_value:,.2f}")
k3.metric("🧾 Avg Order Value", f"${avg_value:,.2f}")

st.markdown("")

# ---------------------------------------------------------------------------
# Order status distribution — Pie chart
# ---------------------------------------------------------------------------

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Order Status Distribution")

    if "status" in working_df.columns:
        status_counts = working_df["status"].value_counts().reset_index()
        status_counts.columns = ["status", "count"]

        fig_pie = px.pie(
            status_counts,
            names="status",
            values="count",
            color_discrete_sequence=COLOR_SEQUENCE,
            hole=0.45,
        )
        fig_pie.update_layout(**PLOTLY_LAYOUT)
        fig_pie.update_traces(textinfo="percent+label", textfont_size=13)
        st.plotly_chart(fig_pie, use_container_width=True)
    elif "status" in status_df.columns:
        # Gold summary may already have counts
        count_col = next(
            (c for c in status_df.columns if c in ("count", "order_count", "total_orders")),
            None,
        )
        if count_col:
            fig_pie = px.pie(
                status_df,
                names="status",
                values=count_col,
                color_discrete_sequence=COLOR_SEQUENCE,
                hole=0.45,
            )
            fig_pie.update_layout(**PLOTLY_LAYOUT)
            fig_pie.update_traces(textinfo="percent+label", textfont_size=13)
            st.plotly_chart(fig_pie, use_container_width=True)
        else:
            st.info("Status count column not found in the summary table.")
    else:
        st.info("No status column detected in the data.")

# ---------------------------------------------------------------------------
# Order-value histogram
# ---------------------------------------------------------------------------

with col_right:
    st.subheader("Order Value Distribution")

    if "total" in working_df.columns:
        fig_hist = px.histogram(
            working_df,
            x="total",
            nbins=30,
            color_discrete_sequence=["#7c3aed"],
        )
        fig_hist.update_layout(
            **PLOTLY_LAYOUT,
            xaxis_title="Order Value ($)",
            yaxis_title="Frequency",
            bargap=0.05,
        )
        st.plotly_chart(fig_hist, use_container_width=True)
    else:
        st.info("Order value column not found.")

# ---------------------------------------------------------------------------
# Orders over time
# ---------------------------------------------------------------------------

if "date" in working_df.columns:
    st.subheader("Orders Over Time")

    orders_by_day = (
        working_df.dropna(subset=["date"])
        .groupby(working_df["date"].dt.date)
        .size()
        .reset_index(name="orders")
    )
    orders_by_day.columns = ["date", "orders"]

    fig_bar = px.bar(
        orders_by_day.sort_values("date"),
        x="date",
        y="orders",
        color_discrete_sequence=["#3b82f6"],
    )
    fig_bar.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Date",
        yaxis_title="Number of Orders",
    )
    st.plotly_chart(fig_bar, use_container_width=True)

st.markdown("")

# ---------------------------------------------------------------------------
# Top products table
# ---------------------------------------------------------------------------

st.subheader("🏆 Top Products")

items_col = next(
    (c for c in working_df.columns if c in ("items", "order_items", "products", "product_name", "product")),
    None,
)

if items_col:
    # If items is a string representation of a list, try to parse
    try:
        import ast

        exploded = (
            working_df[items_col]
            .dropna()
            .apply(lambda x: ast.literal_eval(x) if isinstance(x, str) else x)
        )
        all_items = exploded.explode()
        if all_items.dtype == "object":
            product_counts = all_items.value_counts().head(10).reset_index()
            product_counts.columns = ["Product", "Orders"]
            st.dataframe(product_counts, use_container_width=True, hide_index=True)
        else:
            st.info("Could not parse product information.")
    except Exception:
        # Simple value counts
        product_counts = working_df[items_col].value_counts().head(10).reset_index()
        product_counts.columns = ["Product", "Orders"]
        st.dataframe(product_counts, use_container_width=True, hide_index=True)
else:
    st.info("Product/items column not found — top products will appear when order items are ingested.")

st.markdown("")

# ---------------------------------------------------------------------------
# Recent orders table with search
# ---------------------------------------------------------------------------

st.subheader("🔍 Recent Orders")

search_query = st.text_input("Search orders", placeholder="Type to filter…")

display_df = working_df.copy()
if search_query:
    mask = display_df.astype(str).apply(lambda row: row.str.contains(search_query, case=False).any(), axis=1)
    display_df = display_df[mask]

if "date" in display_df.columns:
    display_df = display_df.sort_values("date", ascending=False)

# Limit columns to keep it readable
show_cols = [c for c in display_df.columns if not c.startswith("_")][:8]

st.dataframe(
    display_df[show_cols].head(50).reset_index(drop=True),
    use_container_width=True,
    hide_index=True,
)
