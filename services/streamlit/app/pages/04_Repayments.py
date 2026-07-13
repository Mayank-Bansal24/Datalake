import streamlit as st
import plotly.express as px
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils.data_loader import load_table

st.set_page_config(page_title="Repayments | Loan Lake", page_icon="💳", layout="wide")
st.title("💳 EMI Repayment Health")

health_df = load_table("gold.repayment_health")
emis_df   = load_table("silver.emi_repayments")

col1, col2 = st.columns(2)

# ── Repayment status by loan type ──────────────────────────────────────────
with col1:
    st.subheader("Repayment Status by Loan Type")
    if not health_df.empty:
        import pandas as pd
        stat_cols = [c for c in ["on_time_count","late_count","defaulted_count","prepaid_count"]
                     if c in health_df.columns]
        melted = pd.melt(health_df, id_vars="loan_type", value_vars=stat_cols,
                         var_name="status", value_name="count")
        fig = px.bar(melted, x="loan_type", y="count", color="status", barmode="stack",
                     color_discrete_map={
                         "on_time_count": "#10b981", "late_count": "#f59e0b",
                         "defaulted_count": "#ef4444", "prepaid_count": "#3b82f6"
                     })
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Repayment health data not available yet.")

# ── On-time rate ───────────────────────────────────────────────────────────
with col2:
    st.subheader("On-Time Rate vs Default Rate (%)")
    if not health_df.empty and "on_time_rate" in health_df.columns:
        fig2 = px.bar(health_df, x="loan_type", y=["on_time_rate","default_rate"],
                      barmode="group",
                      color_discrete_map={"on_time_rate": "#10b981", "default_rate": "#ef4444"})
        fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("No data yet.")

st.divider()

# ── Payment mode breakdown ─────────────────────────────────────────────────
st.subheader("Payment Mode Distribution")
if not emis_df.empty and "payment_mode" in emis_df.columns:
    mode_df = emis_df[emis_df["payment_mode"].notna()]["payment_mode"].value_counts().reset_index()
    mode_df.columns = ["mode", "count"]
    fig3 = px.pie(mode_df, values="count", names="mode", hole=0.5,
                  color_discrete_sequence=["#7c3aed","#3b82f6","#10b981","#f59e0b","#ef4444"])
    fig3.update_layout(paper_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
    st.plotly_chart(fig3, use_container_width=True)
else:
    st.info("No payment mode data yet.")

# ── Penalty analysis ───────────────────────────────────────────────────────
if not health_df.empty and "total_penalty" in health_df.columns:
    st.subheader("Total Penalty by Loan Type")
    fig4 = px.bar(health_df, x="loan_type", y="total_penalty",
                  color_discrete_sequence=["#f97316"],
                  labels={"total_penalty": "Penalty (₹)", "loan_type": "Loan Type"})
    fig4.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
    st.plotly_chart(fig4, use_container_width=True)

# ── Latest EMIs ────────────────────────────────────────────────────────────
st.subheader("Recent EMI Records (Silver Layer)")
if not emis_df.empty:
    show_cols = [c for c in ["customer_name","loan_type","emi_number","due_date",
                              "paid_date","emi_amount","penalty_amount","status","days_overdue",
                              "payment_mode"] if c in emis_df.columns]
    st.dataframe(emis_df[show_cols].head(50), use_container_width=True, hide_index=True)
else:
    st.info("No EMI data in Silver layer yet.")
