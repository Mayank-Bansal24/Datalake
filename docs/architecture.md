# Architecture: Loan Services Real-Time Data Lake

## Overview

A CDC-based (Change Data Capture) real-time data lake for a Loan Services company, built on the Medallion Architecture (Bronze → Silver → Gold). Changes made in the operational PostgreSQL database are automatically replicated to the data lake via Debezium and Kafka, without any direct writes to Iceberg from the application layer.

## Data Flow

```
[User] → [FastAPI Forms] → [PostgreSQL]
                                 │
                          Debezium CDC
                          (WAL reading)
                                 │
                            [Kafka]
                         topic: cdc.*
                                 │
                    PySpark Structured Streaming
                     (kafka_to_bronze.py)
                                 │
                    ┌────────────▼────────────┐
                    │     BRONZE LAYER        │
                    │   Raw CDC Events        │
                    │  (Iceberg on MinIO)     │
                    └────────────┬────────────┘
                                 │
                    Spark Batch ETL (every 30s)
                    (bronze_to_silver.py)
                                 │
                    ┌────────────▼────────────┐
                    │     SILVER LAYER        │
                    │  Cleaned & Enriched     │
                    │  (Iceberg on MinIO)     │
                    └────────────┬────────────┘
                                 │
                    Spark Batch ETL (every 30s)
                    (silver_to_gold.py)
                                 │
                    ┌────────────▼────────────┐
                    │      GOLD LAYER         │
                    │  Analytics Aggregations │
                    │  (Iceberg on MinIO)     │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │   Streamlit Dashboard   │
                    │   Real-time Analytics   │
                    └─────────────────────────┘
```

## Services (15 total)

| Service | Image | Port | Role |
|---|---|---|---|
| postgres-app | postgres:16-alpine | 5433 | Loan application RDBMS (logical replication enabled) |
| postgres-nessie | postgres:16-alpine | 5434 | Nessie catalog metadata backend |
| kafka | confluentinc/cp-kafka:7.6.0 | 9092 | Message broker (KRaft, no Zookeeper) |
| schema-registry | confluentinc/cp-schema-registry:7.6.0 | 8081 | Schema registry |
| kafka-connect | confluentinc/cp-kafka-connect:7.6.0 | 8083 | Hosts Debezium PostgreSQL source connector |
| connect-init | custom | — | Registers Debezium connector via REST API (one-shot) |
| minio | minio/minio:latest | 9000/9001 | S3-compatible object storage for Iceberg data files |
| minio-init | minio/mc:latest | — | Creates warehouse bucket |
| nessie | ghcr.io/projectnessie/nessie:0.99.0 | 19120 | Iceberg REST catalog with Git-like versioning |
| spark-master | apache/spark:3.5.3 | 8080/7077 | Spark cluster master |
| spark-worker | apache/spark:3.5.3 | — | Spark worker (2 cores, 2GB) |
| kafka-to-bronze | apache/spark:3.5.3 | — | PySpark Structured Streaming (always-on) |
| etl-pipeline | apache/spark:3.5.3 | — | Spark batch ETL orchestrator (every 30s) |
| fastapi | python:3.11-slim | 8000 | Loan data ingestion forms + REST API |
| streamlit | python:3.11-slim | 8501 | Real-time analytics dashboard |

## Domain Model

### Entities

**Branches** — Bank branches across regions
- Fields: branch_id, branch_name, city, region, ifsc_code, address, phone

**Customers** — Loan applicants with credit profiles
- Fields: customer_id, customer_code, full_name, dob, PAN, credit_score (300-900), kyc_status, annual_income

**Loan Officers** — Bank employees who process applications
- Fields: officer_id, employee_id, designation (Junior/Senior/Manager), branch

**Loan Applications** — Loan requests with lifecycle tracking
- Lifecycle: `applied → under_review → approved/rejected → disbursed → active → closed/defaulted`
- Types: Home Loan, Personal Loan, Car Loan, Education Loan

**Loan Accounts** — Active disbursed loans
- Fields: principal_amount, interest_rate, tenure_months, emi_amount, outstanding_balance

**EMI Repayments** — Monthly installment payment records
- Statuses: on_time, late, defaulted, prepaid
- Modes: NEFT, RTGS, UPI, Cheque, Auto-debit

## Medallion Architecture

### Bronze Layer (Raw CDC Events)
- Tables: cdc_branches, cdc_customers, cdc_loan_officers, cdc_loan_applications, cdc_loan_accounts, cdc_emi_repayments
- All columns stored as STRING (raw Debezium payload)
- Metadata columns: _op (c/u/d/r), _ts_ms, _kafka_topic, _ingested_at
- Append-only, immutable audit log
- Written by: PySpark Structured Streaming (kafka_to_bronze.py)

### Silver Layer (Cleaned & Enriched)
- Tables: branches, customers, loan_officers, loan_applications, loan_accounts, emi_repayments
- Latest state per entity (deduplicated via Window on _ts_ms)
- Proper data types (STRING→DOUBLE, STRING→DATE, STRING→BOOLEAN)
- Cross-entity enrichment (customer_name on applications, branch_name on customers, etc.)
- Written by: Spark batch ETL (bronze_to_silver.py)

### Gold Layer (Analytics-Ready)
- Tables: portfolio_summary, branch_performance, application_funnel, repayment_health, customer_credit_profile, monthly_disbursements
- Pre-aggregated metrics optimized for dashboard queries
- Written by: Spark batch ETL (silver_to_gold.py)

## CDC Pipeline Detail

### Debezium Configuration
- Connector: PostgreSQL source connector (pgoutput plugin)
- Publication: `debezium_pub` (covers all loan tables)
- Replication slot: `debezium_slot`
- Topic prefix: `cdc`
- Topic naming: `cdc.public.{table_name}`
- Format: JSON (value.converter.schemas.enable=true for Spark parsing)

### Kafka Topics
- cdc.public.branches
- cdc.public.customers
- cdc.public.loan_officers
- cdc.public.loan_applications
- cdc.public.loan_accounts
- cdc.public.emi_repayments

### PySpark Structured Streaming (kafka_to_bronze.py)
- Always-on streaming job
- Reads from all 6 Kafka topics in parallel
- Parses Debezium envelope: extracts payload.after fields
- Handles op types: c (insert), u (update), r (snapshot) — excludes d (delete)
- Writes to Bronze Iceberg tables with append mode
- Checkpoint location: /tmp/checkpoints/bronze/{table}

## Analytics (Gold Layer)

| Table | Description |
|---|---|
| portfolio_summary | Total loan book: counts, principal, outstanding, NPA |
| branch_performance | Per-branch: applications, disbursed, collection efficiency, NPA |
| application_funnel | Per loan type: conversion rates from applied to active |
| repayment_health | Per loan type: on-time rate, default rate, penalty |
| customer_credit_profile | Credit score band analysis with default rates |
| monthly_disbursements | Monthly disbursement trends by loan type |

## Quick Start

```bash
# 1. Clone and configure
git clone https://github.com/Mayank-Bansal24/Datalake.git
cd Datalake
cp .env.example .env

# 2. Start all 15 services
docker-compose up -d

# 3. Wait for services to be healthy (~2-3 minutes)
docker-compose ps

# 4. Seed realistic loan data
pip install requests
python scripts/seed_data.py

# 5. Access services
# FastAPI:       http://localhost:8000
# Streamlit:     http://localhost:8501
# Spark UI:      http://localhost:8080
# MinIO Console: http://localhost:9001
# Nessie API:    http://localhost:19120/api/v2/trees
# Kafka Connect: http://localhost:8083/connectors
```
