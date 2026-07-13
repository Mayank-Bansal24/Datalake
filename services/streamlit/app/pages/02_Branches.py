import streamlit as st
import plotly.express as px
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils.data_loader import load_table, fmt_cr

st.set_page_config(page_title="Branches | Loan Lake", page_icon="🏢", layout="wide")
st.title("🏢 Branch Performance")

df = load_table("gold.branch_performance")

if df.empty:
    st.info("Branch performance data not available yet — ETL pipeline may still be initialising.")
    st.stop()

# ── Summary cards ──────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Branches",  len(df))
c2.metric("Total Disbursed", fmt_cr(df["total_disbursed"].sum() if "total_disbursed" in df else 0))
c3.metric("Active Loans",    int(df["active_loans"].sum() if "active_loans" in df else 0))
c4.metric("NPA Accounts",    int(df["npa_count"].sum() if "npa_count" in df else 0))

st.divider()
col1, col2 = st.columns(2)

# ── Applications by branch ─────────────────────────────────────────────────
with col1:
    st.subheader("Applications by Branch")
    if "total_applications" in df.columns and "branch_name" in df.columns:
        fig = px.bar(df.sort_values("total_applications", ascending=True),
                     x="total_applications", y="branch_name", orientation="h",
                     color="total_applications",
                     color_continuous_scale=["#1a1a3e", "#7c3aed"],
                     labels={"total_applications": "Applications", "branch_name": "Branch"})
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font_color="#e2e8f0", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

# ── Collection efficiency ──────────────────────────────────────────────────
with col2:
    st.subheader("Collection Efficiency (%)")
    if "collection_efficiency" in df.columns and "branch_name" in df.columns:
        fig2 = px.bar(df.sort_values("collection_efficiency", ascending=False),
                      x="branch_name", y="collection_efficiency",
                      color="collection_efficiency",
                      color_continuous_scale=["#ef4444", "#f59e0b", "#10b981"],
                      labels={"collection_efficiency": "Efficiency (%)", "branch_name": "Branch"})
        fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
        st.plotly_chart(fig2, use_container_width=True)

# ── Regional breakdown ─────────────────────────────────────────────────────
st.subheader("Regional Breakdown")
if "region" in df.columns:
    region_df = df.groupby("region").agg(
        branches=("branch_name", "count"),
        total_disbursed=("total_disbursed", "sum"),
        active_loans=("active_loans", "sum"),
        npa=("npa_count", "sum"),
    ).reset_index()
    col3, col4 = st.columns(2)
    with col3:
        fig3 = px.pie(region_df, values="total_disbursed", names="region", hole=0.4,
                      title="Disbursement by Region",
                      color_discrete_sequence=["#7c3aed","#3b82f6","#10b981","#f59e0b","#ef4444"])
        fig3.update_layout(paper_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
        col3.plotly_chart(fig3, use_container_width=True)
    with col4:
        st.dataframe(region_df, use_container_width=True, hide_index=True)

# ── Full table ─────────────────────────────────────────────────────────────
st.subheader("Branch Details")
st.dataframe(df, use_container_width=True, hide_index=True)
