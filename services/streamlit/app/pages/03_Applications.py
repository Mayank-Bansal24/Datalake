import streamlit as st
import plotly.express as px
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils.data_loader import load_table

st.set_page_config(page_title="Applications | Loan Lake", page_icon="📋", layout="wide")
st.title("📋 Application Funnel & Credit Profiles")

funnel_df  = load_table("gold.application_funnel")
credit_df  = load_table("gold.customer_credit_profile")
apps_df    = load_table("silver.loan_applications")

col1, col2 = st.columns(2)

# ── Application funnel ─────────────────────────────────────────────────────
with col1:
    st.subheader("Application Funnel by Loan Type")
    if not funnel_df.empty:
        stage_cols = [c for c in ["applied_count","under_review_count","approved_count",
                                   "disbursed_count","active_count","closed_count","rejected_count",
                                   "defaulted_count"] if c in funnel_df.columns]
        import pandas as pd
        melted = pd.melt(funnel_df, id_vars="loan_type", value_vars=stage_cols,
                         var_name="stage", value_name="count")
        fig = px.bar(melted, x="loan_type", y="count", color="stage", barmode="stack",
                     color_discrete_sequence=["#3b82f6","#f59e0b","#10b981","#7c3aed",
                                              "#6ee7b7","#6b7280","#ef4444","#991b1b"],
                     labels={"count": "Applications", "loan_type": "Loan Type"})
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Funnel data not available yet.")

# ── Approval rates ─────────────────────────────────────────────────────────
with col2:
    st.subheader("Approval & Disbursement Rates (%)")
    if not funnel_df.empty and "approval_rate" in funnel_df.columns:
        fig2 = px.bar(funnel_df, x="loan_type", y=["approval_rate","disbursement_rate"],
                      barmode="group",
                      color_discrete_map={"approval_rate": "#10b981", "disbursement_rate": "#3b82f6"},
                      labels={"value": "Rate (%)", "loan_type": "Loan Type", "variable": "Metric"})
        fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("Funnel data not available yet.")

st.divider()

# ── Credit profile ─────────────────────────────────────────────────────────
st.subheader("Customer Credit Score Profiles")
if not credit_df.empty:
    col3, col4 = st.columns(2)
    with col3:
        fig3 = px.bar(credit_df, x="credit_band", y="customer_count",
                      color="credit_band",
                      color_discrete_map={
                          "Poor":"#991b1b","Fair":"#f97316","Good":"#f59e0b",
                          "Very Good":"#3b82f6","Excellent":"#10b981"
                      },
                      title="Customers by Credit Band",
                      labels={"customer_count": "Customers", "credit_band": "Band"})
        fig3.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                           font_color="#e2e8f0", showlegend=False)
        col3.plotly_chart(fig3, use_container_width=True)
    with col4:
        fig4 = px.bar(credit_df, x="credit_band", y="default_rate",
                      color="default_rate",
                      color_continuous_scale=["#10b981","#f59e0b","#ef4444"],
                      title="Default Rate by Credit Band (%)",
                      labels={"default_rate": "Default Rate (%)", "credit_band": "Band"})
        fig4.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e2e8f0")
        col4.plotly_chart(fig4, use_container_width=True)
else:
    st.info("Credit profile data not available yet.")

# ── Recent applications ────────────────────────────────────────────────────
st.subheader("Recent Applications (Silver Layer)")
if not apps_df.empty:
    show_cols = [c for c in ["application_number","customer_name","loan_type",
                              "amount_requested","tenure_months","status","applied_at"] if c in apps_df.columns]
    st.dataframe(apps_df[show_cols].head(50), use_container_width=True, hide_index=True)
else:
    st.info("No application data in Silver yet.")
