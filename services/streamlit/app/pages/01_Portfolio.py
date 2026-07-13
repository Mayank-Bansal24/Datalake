import streamlit as st
import plotly.express as px
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils.data_loader import load_table, fmt_cr

st.set_page_config(page_title="Portfolio | Loan Lake", page_icon="📊", layout="wide")
st.title("📊 Loan Portfolio Overview")

# ── Load data ──────────────────────────────────────────────────────────────
summary = load_table("gold.portfolio_summary")
monthly = load_table("gold.monthly_disbursements")
accounts = load_table("silver.loan_accounts")

# ── KPI cards ──────────────────────────────────────────────────────────────
if not summary.empty:
    r = summary.iloc[0]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Loans",      int(r.get("total_loans", 0)))
    c2.metric("Active",           int(r.get("active_loans", 0)))
    c3.metric("Total Principal",  fmt_cr(r.get("total_principal", 0)))
    c4.metric("Outstanding",      fmt_cr(r.get("total_outstanding", 0)))
    c5.metric("NPA Count",        int(r.get("npa_count", 0)), delta=f"₹{r.get('npa_amount',0)/1e5:.1f}L NPA", delta_color="inverse")
else:
    st.info("Portfolio summary not available yet — ETL pipeline initialising.")

st.divider()

col1, col2 = st.columns(2)

# ── Monthly disbursements ──────────────────────────────────────────────────
with col1:
    st.subheader("Monthly Disbursements by Loan Type")
    if not monthly.empty and "month" in monthly.columns:
        fig = px.bar(monthly, x="month", y="total_amount", color="loan_type",
                     barmode="stack",
                     color_discrete_sequence=["#7c3aed","#3b82f6","#10b981","#f59e0b"],
                     labels={"total_amount": "Amount (₹)", "month": "Month"})
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font_color="#e2e8f0", legend_title="Loan Type")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No disbursement data yet.")

# ── Loan status donut ──────────────────────────────────────────────────────
with col2:
    st.subheader("Loan Status Distribution")
    if not accounts.empty and "status" in accounts.columns:
        status_counts = accounts["status"].value_counts().reset_index()
        status_counts.columns = ["status", "count"]
        fig2 = px.pie(status_counts, values="count", names="status", hole=0.55,
                      color_discrete_sequence=["#10b981","#6b7280","#ef4444","#7c3aed","#3b82f6"])
        fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("No account data yet.")

# ── Outstanding vs Collected ───────────────────────────────────────────────
st.subheader("Outstanding vs Collected by Loan Type")
if not accounts.empty:
    grp = accounts.groupby("loan_type").agg(
        outstanding=("outstanding_balance", "sum"),
        collected=("total_paid", "sum")
    ).reset_index()
    import pandas as pd
    melted = pd.melt(grp, id_vars="loan_type", value_vars=["outstanding", "collected"],
                     var_name="metric", value_name="amount")
    fig3 = px.bar(melted, x="loan_type", y="amount", color="metric", barmode="group",
                  color_discrete_map={"outstanding": "#ef4444", "collected": "#10b981"},
                  labels={"amount": "Amount (₹)", "loan_type": "Loan Type"})
    fig3.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
    st.plotly_chart(fig3, use_container_width=True)
else:
    st.info("No loan account data yet.")
