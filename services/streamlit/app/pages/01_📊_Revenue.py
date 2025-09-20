"""
📊 Revenue Analytics

Visualises daily revenue trends, average order value, revenue by day-of-week,
and month-over-month comparisons.  Data sourced from ``gold.revenue_daily``
with a fallback to ``bronze.orders``.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from utils.data_loader import (
    load_gold_or_fallback,
    fetch_orders,
    empty_state,
    COLOR_SEQUENCE,
    PLOTLY_LAYOUT,
)

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Revenue Analytics", page_icon="📊", layout="wide")
st.title("📊 Revenue Analytics")
st.caption("Daily revenue trends and breakdowns from the Gold layer")

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------

revenue_df = load_gold_or_fallback("revenue_daily", "orders")

# If we got raw orders instead of pre-aggregated gold table, aggregate here
if revenue_df.empty:
    revenue_df = fetch_orders()

if revenue_df.empty:
    empty_state("No revenue data available yet")
    st.stop()


def prepare_revenue(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise column names and ensure we have a date + revenue column."""
    df = df.copy()

    # Detect date column
    date_col = next(
        (c for c in df.columns if c in ("date", "order_date", "created_at", "day", "revenue_date")),
        None,
    )
    if date_col and date_col != "date":
        df = df.rename(columns={date_col: "date"})

    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date"])

    # Detect revenue column
    rev_col = next(
        (c for c in df.columns if c in ("revenue", "total_revenue", "amount", "total", "order_total", "total_amount")),
        None,
    )
    if rev_col and rev_col != "revenue":
        df = df.rename(columns={rev_col: "revenue"})

    if "revenue" not in df.columns:
        # Last resort: try numeric columns
        numeric = df.select_dtypes("number").columns.tolist()
        if numeric:
            df = df.rename(columns={numeric[0]: "revenue"})

    # Detect order count column
    cnt_col = next(
        (c for c in df.columns if c in ("order_count", "orders", "num_orders", "count")),
        None,
    )
    if cnt_col and cnt_col != "order_count":
        df = df.rename(columns={cnt_col: "order_count"})

    return df


df = prepare_revenue(revenue_df)

has_date = "date" in df.columns
has_revenue = "revenue" in df.columns

if not has_revenue:
    empty_state("Revenue column not found in the data")
    st.stop()

# ---------------------------------------------------------------------------
# Summary KPIs
# ---------------------------------------------------------------------------

total_rev = float(df["revenue"].sum())
avg_rev = float(df["revenue"].mean()) if has_date else total_rev

if "order_count" in df.columns:
    total_orders = int(df["order_count"].sum())
    avg_order_value = total_rev / total_orders if total_orders else 0
else:
    total_orders = len(df)
    avg_order_value = total_rev / total_orders if total_orders else 0

k1, k2, k3, k4 = st.columns(4)
k1.metric("💰 Total Revenue", f"${total_rev:,.2f}")
k2.metric("📈 Avg Daily Revenue", f"${avg_rev:,.2f}")
k3.metric("🛒 Total Orders", f"{total_orders:,}")
k4.metric("🧾 Avg Order Value", f"${avg_order_value:,.2f}")

st.markdown("")

# ---------------------------------------------------------------------------
# Daily revenue line chart
# ---------------------------------------------------------------------------

if has_date:
    st.subheader("Daily Revenue Trend")

    daily = df.groupby("date", as_index=False)["revenue"].sum().sort_values("date")

    fig_line = px.line(
        daily,
        x="date",
        y="revenue",
        markers=True,
        color_discrete_sequence=COLOR_SEQUENCE,
    )
    fig_line.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Date",
        yaxis_title="Revenue ($)",
        hovermode="x unified",
    )
    fig_line.update_traces(
        line=dict(width=3),
        marker=dict(size=7),
        fill="tozeroy",
        fillcolor="rgba(124,58,237,0.08)",
    )
    st.plotly_chart(fig_line, use_container_width=True)

    # ------------------------------------------------------------------
    # Average order value trend
    # ------------------------------------------------------------------

    if "order_count" in df.columns:
        st.subheader("Average Order Value Trend")

        daily_aov = df.groupby("date", as_index=False).agg(
            revenue=("revenue", "sum"),
            order_count=("order_count", "sum"),
        )
        daily_aov["aov"] = daily_aov["revenue"] / daily_aov["order_count"].replace(0, 1)
        daily_aov = daily_aov.sort_values("date")

        fig_aov = px.line(
            daily_aov,
            x="date",
            y="aov",
            markers=True,
            color_discrete_sequence=["#3b82f6"],
        )
        fig_aov.update_layout(
            **PLOTLY_LAYOUT,
            xaxis_title="Date",
            yaxis_title="Avg Order Value ($)",
            hovermode="x unified",
        )
        fig_aov.update_traces(line=dict(width=3), marker=dict(size=7))
        st.plotly_chart(fig_aov, use_container_width=True)

    # ------------------------------------------------------------------
    # Revenue by day-of-week
    # ------------------------------------------------------------------

    st.subheader("Revenue by Day of Week")

    daily["dow"] = daily["date"].dt.day_name()
    dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    dow_rev = daily.groupby("dow", as_index=False)["revenue"].sum()
    dow_rev["dow"] = pd.Categorical(dow_rev["dow"], categories=dow_order, ordered=True)
    dow_rev = dow_rev.sort_values("dow").dropna(subset=["dow"])

    fig_dow = px.bar(
        dow_rev,
        x="dow",
        y="revenue",
        color_discrete_sequence=COLOR_SEQUENCE,
    )
    fig_dow.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Day of Week",
        yaxis_title="Revenue ($)",
    )
    st.plotly_chart(fig_dow, use_container_width=True)

    # ------------------------------------------------------------------
    # Month-over-month comparison
    # ------------------------------------------------------------------

    daily["month"] = daily["date"].dt.to_period("M").astype(str)
    months = daily["month"].nunique()

    if months >= 2:
        st.subheader("Month-over-Month Revenue")

        monthly = daily.groupby("month", as_index=False)["revenue"].sum().sort_values("month")

        fig_mom = px.bar(
            monthly,
            x="month",
            y="revenue",
            color_discrete_sequence=["#10b981"],
            text_auto="$.2s",
        )
        fig_mom.update_layout(
            **PLOTLY_LAYOUT,
            xaxis_title="Month",
            yaxis_title="Revenue ($)",
        )
        st.plotly_chart(fig_mom, use_container_width=True)
    else:
        st.info("📅 Month-over-month comparison will appear once there are at least 2 months of data.")

else:
    # No date column — just show totals
    st.info("Date column not detected. Showing aggregate totals only.")
