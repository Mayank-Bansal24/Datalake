import streamlit as st
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from utils.data_loader import get_fastapi_stats, load_table, fmt_cr

st.set_page_config(
    page_title="Loan Services Data Lake",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🏦 Loan Services Data Lake")
st.caption("Real-time CDC Pipeline: PostgreSQL → Debezium → Kafka → Apache Iceberg (Bronze → Silver → Gold) → Streamlit")

# ── KPI Cards ──────────────────────────────────────────────────────────────
stats = get_fastapi_stats()
c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("👥 Customers",        stats.get("total_customers", 0))
c2.metric("📋 Applications",     stats.get("total_applications", 0))
c3.metric("✅ Active Loans",     stats.get("active_loans", 0))
c4.metric("💰 Total Disbursed",  fmt_cr(stats.get("total_disbursed", 0)))
c5.metric("⚠️ Defaulted",        stats.get("defaulted_loans", 0))
c6.metric("📊 Outstanding",      fmt_cr(stats.get("total_outstanding", 0)))

st.divider()

# ── Pipeline Architecture ──────────────────────────────────────────────────
with st.expander("📐 Pipeline Architecture", expanded=False):
    st.markdown("""
    ```
    FastAPI Forms → PostgreSQL (WAL) → Debezium CDC → Kafka Topics
                                                             │
                                              PySpark Structured Streaming
                                                             │
                                               Bronze Layer (Iceberg/MinIO)
                                                             │
                                          Spark Batch ETL (every 30s)
                                         ┌───────────┴──────────┐
                                       Silver                  Gold
                                                               │
                                                          Streamlit
    ```
    **Topics:** cdc.public.branches | cdc.public.customers | cdc.public.loan_officers |
    cdc.public.loan_applications | cdc.public.loan_accounts | cdc.public.emi_repayments
    """)

# ── Recent CDC Activity ────────────────────────────────────────────────────
st.subheader("🔄 Recent CDC Activity")
df = load_table("bronze.cdc_loan_applications")
if not df.empty:
    cols = [c for c in ["application_number", "loan_type", "amount_requested",
                         "status", "_op", "_ingested_at"] if c in df.columns]
    st.dataframe(df[cols].head(10), use_container_width=True, hide_index=True)
else:
    st.info("No Bronze data yet. Start the pipeline and submit some loan applications via FastAPI (http://localhost:8000).")

st.caption(f"Auto-refreshes every 30s · Data from Bronze Iceberg layer via PyIceberg")
