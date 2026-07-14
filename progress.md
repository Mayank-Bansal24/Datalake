# Progress

## Phase 3 — Loan Services Redesign (COMPLETE ✅)

Complete rewrite from e-commerce demo to a production-ready CDC-based Loan Services Data Lake.

### What Changed
- **Domain**: Switched from product/order/payment to Branches, Customers, Loan Officers, Loan Applications, Loan Accounts, EMI Repayments
- **Architecture**: Removed direct PyIceberg writes; replaced with full CDC pipeline (Debezium → Kafka → Spark Streaming)
- **FastAPI**: Now writes to PostgreSQL (SQLAlchemy async), not Iceberg directly — Debezium handles replication
- **Spark**: Added `kafka_to_bronze.py` (always-on Structured Streaming); batch ETL for Bronze→Silver→Gold
- **Streamlit**: 5-page dashboard (Home, Portfolio, Branches, Applications, Repayments, Pipeline Status)

### Services (15 total)
| Service | Role |
|---|---|
| postgres-app | Loan application RDBMS (wal_level=logical) |
| postgres-nessie | Nessie catalog metadata |
| kafka | Message broker (KRaft, no Zookeeper) |
| schema-registry | Kafka schema registry |
| kafka-connect | Debezium PostgreSQL source connector |
| connect-init | One-shot connector registration |
| minio | S3-compatible object storage |
| minio-init | Creates warehouse bucket |
| nessie | Iceberg REST catalog |
| spark-master | Spark cluster master |
| spark-worker | Spark worker |
| kafka-to-bronze | PySpark Structured Streaming (always-on) |
| etl-pipeline | Batch ETL orchestrator (Bronze→Silver→Gold every 30s) |
| fastapi | Loan data ingestion forms |
| streamlit | Analytics dashboard |

### Files Created/Updated
- `.env` / `.env.example` — 15-service environment vars
- `docker-compose.yml` — Full stack definition
- `services/postgres/init.sql` — Loan schema + logical replication publication
- `services/connect/Dockerfile` + `register_connectors.py` — Debezium connector registration
- `services/spark/Dockerfile` — Added Kafka Structured Streaming JARs
- `services/spark/jobs/init_tables.py` — All Bronze/Silver/Gold DDL
- `services/spark/jobs/kafka_to_bronze.py` — PySpark Structured Streaming
- `services/spark/jobs/bronze_to_silver.py` — CDC deduplication + type casting + enrichment
- `services/spark/jobs/silver_to_gold.py` — Business aggregations (6 Gold tables)
- `services/spark/jobs/run_pipeline.py` — ETL orchestrator loop
- `services/fastapi/` — Complete FastAPI rewrite (6 entity routes, 8 templates, dark CSS)
- `services/streamlit/` — 5-page Streamlit dashboard
- `scripts/seed_data.py` — Realistic loan data seeder
- `docs/architecture.md` — Full architecture documentation
- `README.md` — Concise quick-start guide

## Phase 2 — E-commerce Demo (Superseded)
- FastAPI wrote directly to Iceberg via PyIceberg
- Spark ETL transformed bronze/silver/gold
- Streamlit dashboard
- Customers, Orders, Payments domain

## Phase 1 — Initial Setup
- MinIO + Nessie + Spark cluster
- Basic docker-compose
- Initial schema exploration
