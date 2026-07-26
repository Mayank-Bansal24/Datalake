# Loan Services Data Lake

Real-time CDC pipeline that syncs an RDBMS to a Lakehouse using Debezium, Kafka, Apache Iceberg, and PySpark.

## Architecture

```
FastAPI (Loan Forms) → PostgreSQL (WAL) → Debezium → Kafka → PySpark Streaming → Iceberg Bronze
                                                                                        ↓
                                                                             Spark Batch ETL (30s)
                                                                                    ↓       ↓
                                                                                 Silver    Gold → Streamlit
```

## Stack

| Layer | Technology |
|---|---|
| Ingestion | FastAPI + SQLAlchemy → PostgreSQL |
| CDC | Debezium PostgreSQL Connector |
| Messaging | Kafka (KRaft, no Zookeeper) |
| Storage | MinIO (S3-compatible) |
| Catalog | Apache Nessie (Iceberg REST) |
| Processing | PySpark Structured Streaming + Batch ETL |
| Table Format | Apache Iceberg (Bronze / Silver / Gold) |
| Dashboard | Streamlit + Plotly |

## Quick Start

```bash
# 1. Clone and configure environment
git clone https://github.com/Mayank-Bansal24/Datalake.git
cd Datalake
cp .env.example .env          # edit credentials if needed

# 2. Start all 15 services
docker-compose up -d

# 3. Wait ~2-3 minutes for startup, then check
docker-compose ps

# 4. Seed realistic loan data (triggers CDC pipeline)
pip install requests
python scripts/seed_data.py

# 5. Access services
#   FastAPI:       http://localhost:8000
#   Next.js UI:    http://localhost:3000
#   Superset BI:   http://localhost:8088  (admin / admin)
#   StarRocks:     localhost:9030         (user: root, no pass)
#   Spark UI:      http://localhost:8080
#   MinIO Console: http://localhost:9001  (admin / minio_secret_2025)
#   Kafka Connect: http://localhost:8083/connectors
#   Nessie API:    http://localhost:19120/api/v2/trees
```

## Domain Model

**Branches → Customers / Officers → Loan Applications → Loan Accounts → EMI Repayments**

Loan lifecycle: `applied → under_review → approved/rejected → active → closed/defaulted`

EMI statuses: `on_time | late | defaulted | prepaid`
