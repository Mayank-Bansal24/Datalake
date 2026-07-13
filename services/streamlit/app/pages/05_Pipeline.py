import streamlit as st
import requests, os
sys.path = None  # reset
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

KAFKA_CONNECT_URL = "http://kafka-connect:8083"
NESSIE_API_URL    = os.getenv("NESSIE_URI", "http://nessie:19120").replace("/iceberg","") + "/api/v2"


def call(url: str, label: str):
    try:
        r = requests.get(url, timeout=5)
        return r.json()
    except Exception as e:
        return {"error": str(e)}


st.set_page_config(page_title="Pipeline Status | Loan Lake", page_icon="⚡", layout="wide")
st.title("⚡ Pipeline Status")

# ── Kafka Connect ──────────────────────────────────────────────────────────
st.subheader("🔌 Kafka Connect — Debezium Connectors")
connectors = call(f"{KAFKA_CONNECT_URL}/connectors?expand=status", "connectors")
if isinstance(connectors, dict) and "error" in connectors:
    st.warning(f"Cannot reach Kafka Connect: {connectors['error']}")
elif isinstance(connectors, dict):
    for name, info in connectors.items():
        status = info.get("status", {}).get("connector", {}).get("state", "UNKNOWN")
        col = st.columns([3, 1])
        col[0].markdown(f"**{name}**")
        color = "🟢" if status == "RUNNING" else "🔴"
        col[1].markdown(f"{color} {status}")
elif isinstance(connectors, list):
    st.write(connectors)

# ── Kafka Topics ───────────────────────────────────────────────────────────
st.divider()
st.subheader("📨 Kafka Topics (CDC)")
topics = ["cdc.public.branches","cdc.public.customers","cdc.public.loan_officers",
          "cdc.public.loan_applications","cdc.public.loan_accounts","cdc.public.emi_repayments"]
for t in topics:
    st.markdown(f"- `{t}`")

# ── Nessie catalog ─────────────────────────────────────────────────────────
st.divider()
st.subheader("🗂️ Nessie Catalog — Namespaces")
nessie_ns = call(f"{NESSIE_API_URL}/trees", "nessie")
if isinstance(nessie_ns, dict) and "error" not in nessie_ns:
    st.json(nessie_ns)
else:
    nessie_ns2 = call(f"{NESSIE_API_URL.replace('api/v2','api/v1')}/trees/tree", "nessie_v1")
    if isinstance(nessie_ns2, dict) and "error" not in nessie_ns2:
        st.json(nessie_ns2)
    else:
        st.info("Nessie API not reachable from browser — check http://localhost:19120/api/v2/trees directly.")

# ── Service URLs ───────────────────────────────────────────────────────────
st.divider()
st.subheader("🔗 Service Endpoints")
st.markdown("""
| Service | URL | Purpose |
|---|---|---|
| FastAPI | [http://localhost:8000](http://localhost:8000) | Loan data ingestion forms |
| Streamlit | [http://localhost:8501](http://localhost:8501) | This dashboard |
| Spark UI | [http://localhost:8080](http://localhost:8080) | Spark cluster |
| MinIO Console | [http://localhost:9001](http://localhost:9001) | Object storage |
| Kafka Connect | [http://localhost:8083/connectors](http://localhost:8083/connectors) | Debezium connectors |
| Nessie API | [http://localhost:19120/api/v2/trees](http://localhost:19120/api/v2/trees) | Iceberg catalog |
| Schema Registry | [http://localhost:8081/subjects](http://localhost:8081/subjects) | Kafka schemas |
""")
