"""
👥 Customer Insights

Customer lifetime value leaderboard, new-customers-over-time chart,
top customers by revenue, order-count distribution, and average spend metric.
Data sourced from ``gold.customer_lifetime_value`` with fallback to
``bronze.customers`` + ``bronze.orders``.
"""

import streamlit as st
import pandas as pd
import plotly.express as px

from utils.data_loader import (
    load_gold_or_fallback,
    load_iceberg_table,
    fetch_customers,
    fetch_orders,
    empty_state,
    COLOR_SEQUENCE,
    PLOTLY_LAYOUT,
)

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Customer Insights", page_icon="👥", layout="wide")
st.title("👥 Customer Insights")
st.caption("Customer lifetime value, acquisition trends, and spend patterns")

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------

clv_df = load_gold_or_fallback("customer_lifetime_value", "customers")
customers_df = fetch_customers()
if customers_df.empty:
    customers_df = load_iceberg_table("bronze", "customers")

orders_df = fetch_orders()
if orders_df.empty:
    orders_df = load_iceberg_table("bronze", "orders")

# We need at least customers or CLV data
if clv_df.empty and customers_df.empty:
    empty_state("No customer data available yet")
    st.stop()

# Prefer CLV table when available
has_clv = not clv_df.empty

# Normalise CLV columns
if has_clv:
    clv = clv_df.copy()
    rename_map: dict[str, str] = {}
    for src, dst in [
        ("customer_name", "name"), ("customer_id", "id"),
        ("total_revenue", "lifetime_value"), ("total_spent", "lifetime_value"),
        ("total_orders", "order_count"), ("num_orders", "order_count"),
    ]:
        if src in clv.columns and dst not in clv.columns:
            rename_map[src] = dst
    clv = clv.rename(columns=rename_map)
else:
    # Build a basic CLV from raw tables
    clv = customers_df.copy()
    if not orders_df.empty:
        amt_col = next(
            (c for c in orders_df.columns if c in ("amount", "total", "order_total", "total_amount")),
            None,
        )
        cid_col = next(
            (c for c in orders_df.columns if c in ("customer_id", "customerId", "customer")),
            None,
        )
        if amt_col and cid_col:
            agg = orders_df.groupby(cid_col).agg(
                lifetime_value=(amt_col, "sum"),
                order_count=(amt_col, "count"),
            ).reset_index()
            cust_id_col = next(
                (c for c in clv.columns if c in ("customer_id", "id")),
                clv.columns[0] if len(clv.columns) > 0 else None,
            )
            if cust_id_col:
                clv = clv.merge(agg, left_on=cust_id_col, right_on=cid_col, how="left")
                clv["lifetime_value"] = clv["lifetime_value"].fillna(0)
                clv["order_count"] = clv["order_count"].fillna(0).astype(int)

# ---------------------------------------------------------------------------
# KPI row
# ---------------------------------------------------------------------------

total_customers = len(clv)
total_ltv = float(clv["lifetime_value"].sum()) if "lifetime_value" in clv.columns else 0.0
avg_spend = total_ltv / total_customers if total_customers else 0.0
avg_orders = float(clv["order_count"].mean()) if "order_count" in clv.columns else 0.0

k1, k2, k3, k4 = st.columns(4)
k1.metric("👥 Total Customers", f"{total_customers:,}")
k2.metric("💰 Total CLV", f"${total_ltv:,.2f}")
k3.metric("💵 Avg Spend / Customer", f"${avg_spend:,.2f}")
k4.metric("📦 Avg Orders / Customer", f"{avg_orders:.1f}")

st.markdown("")

# ---------------------------------------------------------------------------
# Top 10 Customers by Revenue — horizontal bar
# ---------------------------------------------------------------------------

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("🏆 Top 10 Customers by Revenue")

    if "lifetime_value" in clv.columns:
        name_col = next(
            (c for c in clv.columns if c in ("name", "customer_name", "full_name", "first_name")),
            next((c for c in clv.columns if c in ("id", "customer_id")), None),
        )
        if name_col:
            top10 = clv.nlargest(10, "lifetime_value")
            fig_top = px.bar(
                top10,
                y=name_col,
                x="lifetime_value",
                orientation="h",
                color_discrete_sequence=["#7c3aed"],
                text_auto="$.2s",
            )
            fig_top.update_layout(
                **PLOTLY_LAYOUT,
                yaxis=dict(autorange="reversed", gridcolor="#2d2d5e"),
                xaxis_title="Lifetime Value ($)",
                yaxis_title="",
                height=420,
            )
            st.plotly_chart(fig_top, use_container_width=True)
        else:
            st.info("No customer name/id column found.")
    else:
        st.info("Lifetime value data not available yet.")

# ---------------------------------------------------------------------------
# Customer distribution by order count
# ---------------------------------------------------------------------------

with col_right:
    st.subheader("📊 Customers by Order Count")

    if "order_count" in clv.columns:
        order_dist = clv["order_count"].value_counts().reset_index()
        order_dist.columns = ["orders", "customers"]
        order_dist = order_dist.sort_values("orders")

        fig_dist = px.bar(
            order_dist,
            x="orders",
            y="customers",
            color_discrete_sequence=["#3b82f6"],
        )
        fig_dist.update_layout(
            **PLOTLY_LAYOUT,
            xaxis_title="Number of Orders",
            yaxis_title="Number of Customers",
            height=420,
        )
        st.plotly_chart(fig_dist, use_container_width=True)
    else:
        st.info("Order count data not available yet.")

st.markdown("")

# ---------------------------------------------------------------------------
# New customers over time
# ---------------------------------------------------------------------------

st.subheader("📈 New Customers Over Time")

source = customers_df if not customers_df.empty else clv

date_col = next(
    (c for c in source.columns if c in ("created_at", "signup_date", "registered_at", "date", "ingested_at")),
    None,
)

if date_col:
    temp = source.copy()
    temp[date_col] = pd.to_datetime(temp[date_col], errors="coerce")
    daily_new = (
        temp.dropna(subset=[date_col])
        .groupby(temp[date_col].dt.date)
        .size()
        .reset_index(name="new_customers")
    )
    daily_new.columns = ["date", "new_customers"]
    daily_new = daily_new.sort_values("date")

    # Cumulative line
    daily_new["cumulative"] = daily_new["new_customers"].cumsum()

    fig_new = px.area(
        daily_new,
        x="date",
        y="cumulative",
        color_discrete_sequence=["#10b981"],
    )
    fig_new.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Date",
        yaxis_title="Cumulative Customers",
        hovermode="x unified",
    )
    fig_new.update_traces(line=dict(width=3))
    st.plotly_chart(fig_new, use_container_width=True)
else:
    st.info("No date column found in customer data — acquisition chart will appear once timestamps are available.")

st.markdown("")

# ---------------------------------------------------------------------------
# CLV Leaderboard
# ---------------------------------------------------------------------------

st.subheader("📋 Customer Lifetime Value Leaderboard")

if "lifetime_value" in clv.columns:
    leaderboard = clv.sort_values("lifetime_value", ascending=False).head(25)
    show_cols = [c for c in leaderboard.columns if not c.startswith("_")][:6]
    st.dataframe(
        leaderboard[show_cols].reset_index(drop=True),
        use_container_width=True,
        hide_index=True,
    )
else:
    display_cols = [c for c in clv.columns if not c.startswith("_")][:6]
    st.dataframe(
        clv[display_cols].head(25).reset_index(drop=True),
        use_container_width=True,
        hide_index=True,
    )
