# Real-Time Data Lake with Medallion Architecture

![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Apache Spark](https://img.shields.io/badge/Apache%20Spark-3.5-E25A1C?logo=apachespark&logoColor=white)
![Apache Iceberg](https://img.shields.io/badge/Apache%20Iceberg-1.7-4B8BBE?logo=apache&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![MinIO](https://img.shields.io/badge/MinIO-S3--Compatible-C72E49?logo=minio&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

---

## Overview

A production-style **real-time data lake** built on the **Medallion Architecture** (Bronze → Silver → Gold) using modern open-source technologies. The platform demonstrates a complete end-to-end data pipeline: from web-based data ingestion through Apache Iceberg, to Spark ETL processing, and finally interactive analytics dashboards.

**Key capabilities:**

- **Web-based data ingestion** — Submit customers, orders, and payments through a polished FastAPI interface
- **Apache Iceberg tables** — ACID-compliant table format with schema evolution, time travel, and partition pruning
- **Nessie catalog** — Git-like versioning for your data lake with branch/merge semantics
- **Spark ETL pipeline** — Automated Bronze → Silver → Gold transformations running on a 30-second cycle
- **Real-time analytics** — Streamlit dashboard with live charts powered by Gold-layer aggregations
- **Fully containerized** — Single `docker-compose up` to launch the entire platform

---

## Architecture

```mermaid
graph TB
    subgraph User Layer
        U[("👤 User")]
    end

    subgraph Ingestion
        F["FastAPI<br/>:8000"]
    end

    subgraph Catalog & Storage
        N["Nessie Catalog<br/>:19120"]
        M["MinIO (S3)<br/>:9000/:9001"]
        P["PostgreSQL<br/>:5432"]
    end

    subgraph Compute
        SM["Spark Master<br/>:8080"]
        SW["Spark Worker"]
        ETL["ETL Pipeline<br/>(Bronze→Silver→Gold)"]
    end

    subgraph Visualization
        S["Streamlit<br/>:8501"]
    end

    subgraph Data Layers
        B[("🥉 Bronze<br/>Raw Events")]
        SV[("🥈 Silver<br/>Cleaned Data")]
        G[("🥇 Gold<br/>Aggregations")]
    end

    U -->|"Submit Forms"| F
    F -->|"Write via PyIceberg"| N
    N -->|"Metadata"| P
    N -->|"Data Files"| M

    F -->|"Raw Events"| B
    B --> M

    SM --> SW
    ETL -->|"spark-submit"| SM
    ETL -->|"Read Bronze"| B
    ETL -->|"Write Silver"| SV
    ETL -->|"Read Silver"| SV
    ETL -->|"Write Gold"| G

    SV --> M
    G --> M

    S -->|"Read Gold Tables"| N
    S -->|"Display Charts"| U
```

---

## Tech Stack

| Technology | Version | Purpose |
|---|---|---|
| **Docker & Docker Compose** | 24+ / v2+ | Container orchestration and service management |
| **Apache Spark** | 3.5.x | Distributed compute engine for ETL processing |
| **Apache Iceberg** | 1.7.x | Open table format with ACID transactions and time travel |
| **Project Nessie** | 0.99.0 | Git-like catalog for Iceberg with REST API |
| **MinIO** | Latest | S3-compatible object storage for data files |
| **PostgreSQL** | 16 (Alpine) | Persistent backend for Nessie catalog metadata |
| **FastAPI** | 0.115.x | High-performance Python web framework for data ingestion |
| **Streamlit** | 1.x | Interactive analytics dashboard framework |
| **PyIceberg** | 0.8.x | Python SDK for reading/writing Iceberg tables |
| **Python** | 3.11+ | Primary programming language for all services |

---

## Medallion Architecture

The data lake follows the **Medallion Architecture** pattern, organizing data into three progressive layers of quality and structure:

### 🥉 Bronze Layer — Raw Ingestion

The landing zone for all incoming data. Events are written exactly as received from the FastAPI ingestion forms with minimal transformation.

- **Contents:** Raw customer registrations, order submissions, and payment records
- **Format:** Apache Iceberg tables partitioned by event date
- **Schema:** Includes raw fields plus ingestion metadata (`ingested_at`, `source`, `event_id`)
- **Retention:** Full history preserved for audit and reprocessing

### 🥈 Silver Layer — Cleaned & Enriched

Curated datasets produced by Spark ETL jobs. Data is validated, deduplicated, and enriched with cross-references.

- **Contents:** Cleaned customers, validated orders with product details, reconciled payments
- **Transformations:** Type casting, null handling, deduplication, referential integrity checks
- **Schema:** Strongly typed with enforced constraints and standardized naming
- **Updates:** Refreshed every ETL cycle (default: 30 seconds)

### 🥇 Gold Layer — Analytics-Ready

Pre-aggregated tables optimized for dashboard queries. These power the Streamlit analytics interface.

- **Contents:** Revenue summaries, customer lifetime value, order trends, payment analytics
- **Transformations:** Joins across Silver tables, window functions, running aggregates
- **Optimization:** Partitioned and sorted for fast analytical reads
- **Consumers:** Streamlit dashboards, ad-hoc queries via Spark SQL

---

## Prerequisites

Before getting started, make sure you have the following installed:

| Requirement | Minimum Version | Notes |
|---|---|---|
| **Docker** | 24.0+ | [Install Docker](https://docs.docker.com/get-docker/) |
| **Docker Compose** | v2.0+ | Included with Docker Desktop |
| **RAM** | 4–6 GB free | Required for Spark + MinIO + all services |
| **Disk Space** | ~5 GB | For Docker images and data volumes |

> **Note:** On Docker Desktop (Windows/macOS), ensure your Docker VM is allocated at least **6 GB of memory** via Settings → Resources.

---

## Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd Datalake
```

### 2. Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env` if you want to customize credentials (defaults work out of the box for local development).

### 3. Launch the Platform

```bash
docker-compose up -d
```

This will build and start all 9 services. First launch takes a few minutes to pull images and build containers.

### 4. Verify Services

```bash
docker-compose ps
```

All services should show as `running` or `healthy`. Wait ~30 seconds for the ETL pipeline to complete its first cycle.

### 5. Open the Dashboard

Navigate to [http://localhost:8501](http://localhost:8501) for the Streamlit analytics dashboard.

### Stopping the Platform

```bash
# Stop all services
docker-compose down

# Stop and remove all data volumes (fresh start)
docker-compose down -v
```

---

## Services & Ports

| Service | URL | Port(s) | Description |
|---|---|---|---|
| **FastAPI** | [http://localhost:8000](http://localhost:8000) | 8000 | Data ingestion forms, REST API, and API docs |
| **Streamlit** | [http://localhost:8501](http://localhost:8501) | 8501 | Interactive analytics dashboard |
| **Spark Master UI** | [http://localhost:8080](http://localhost:8080) | 8080, 7077 | Spark cluster management and monitoring |
| **MinIO Console** | [http://localhost:9001](http://localhost:9001) | 9000, 9001 | S3-compatible object storage browser |
| **Nessie** | [http://localhost:19120](http://localhost:19120) | 19120 | Iceberg REST catalog API |
| **PostgreSQL** | `localhost:5432` | 5432 | Nessie catalog metadata backend |

> **Tip:** FastAPI automatically generates interactive API docs at [http://localhost:8000/docs](http://localhost:8000/docs) (Swagger UI).

---

## Usage Guide

### Adding Customers

1. Open [http://localhost:8000](http://localhost:8000) in your browser
2. Navigate to the **Customer** form
3. Fill in customer details (name, email, segment)
4. Submit — the record is written to the Bronze layer as a raw event
5. Within 30 seconds, the ETL pipeline processes it into Silver and Gold layers

### Creating Orders

1. Open the **Order** form in FastAPI
2. Select an existing customer from the dropdown
3. Choose products and quantities
4. Submit — the order event lands in the Bronze layer
5. Spark enriches it with customer data and computes totals in the Silver layer

### Recording Payments

1. Open the **Payment** form in FastAPI
2. Select an order to pay against
3. Enter payment amount and method
4. Submit — payment is recorded and reconciled against the order in Silver

### Viewing Analytics

1. Open [http://localhost:8501](http://localhost:8501) for the Streamlit dashboard
2. View real-time charts and KPIs including:
   - **Revenue over time** — Daily and cumulative revenue trends
   - **Customer segments** — Distribution and value by segment
   - **Order analytics** — Status breakdown, average order value
   - **Payment tracking** — Payment methods, completion rates
3. Data refreshes automatically with each ETL cycle

---

## Data Flow

The following describes how data moves through the entire system:

```
User → FastAPI → Bronze (Raw) → Spark ETL → Silver (Clean) → Spark ETL → Gold (Analytics) → Streamlit
```

### Step-by-Step

1. **User submits a form** in the FastAPI web interface (customer, order, or payment)
2. **FastAPI writes a raw event** to the Bronze layer via PyIceberg, adding ingestion metadata (timestamp, event ID, source)
3. **Spark ETL pipeline triggers** on its configured interval (default: every 30 seconds)
4. **Bronze → Silver transformation:**
   - Reads new/unprocessed events from Bronze tables
   - Validates data types and enforces constraints
   - Deduplicates records by business key
   - Enriches with cross-references (e.g., customer info on orders)
   - Writes cleaned records to Silver Iceberg tables
5. **Silver → Gold aggregation:**
   - Reads from Silver tables
   - Computes aggregations: revenue summaries, customer metrics, order statistics
   - Applies window functions for trends and running totals
   - Writes results to Gold Iceberg tables optimized for queries
6. **Streamlit reads Gold tables** via PyIceberg and renders interactive charts and KPIs

---

## Environment Variables

All configuration is managed through the `.env` file. Copy `.env.example` to `.env` to get started.

| Variable | Default | Description |
|---|---|---|
| `MINIO_ROOT_USER` | `admin` | MinIO admin username (also used as S3 access key) |
| `MINIO_ROOT_PASSWORD` | `changeme` | MinIO admin password (also used as S3 secret key) |
| `MINIO_ENDPOINT` | `http://minio:9000` | Internal MinIO endpoint for services |
| `MINIO_BUCKET` | `warehouse` | S3 bucket name for all Iceberg data |
| `POSTGRES_USER` | `nessie` | PostgreSQL username for Nessie backend |
| `POSTGRES_PASSWORD` | `changeme` | PostgreSQL password |
| `POSTGRES_DB` | `nessie` | PostgreSQL database name |
| `POSTGRES_HOST` | `postgres` | PostgreSQL hostname (Docker service name) |
| `POSTGRES_PORT` | `5432` | PostgreSQL port |
| `NESSIE_URI` | `http://nessie:19120/iceberg` | Nessie Iceberg REST catalog endpoint |
| `NESSIE_API_URI` | `http://nessie:19120/api/v2` | Nessie management API endpoint |
| `SPARK_MASTER_URL` | `spark://spark-master:7077` | Spark master connection URL |
| `AWS_ACCESS_KEY_ID` | `admin` | S3 access key (mirrors `MINIO_ROOT_USER`) |
| `AWS_SECRET_ACCESS_KEY` | `changeme` | S3 secret key (mirrors `MINIO_ROOT_PASSWORD`) |
| `AWS_REGION` | `us-east-1` | AWS region for S3 client configuration |
| `STREAMLIT_SERVER_PORT` | `8501` | Streamlit server port |
| `ETL_INTERVAL_SECONDS` | `30` | Seconds between ETL pipeline runs |

> **Security Note:** Always change default passwords before deploying in any shared environment.

---

## Project Structure

```
Datalake/
├── docker-compose.yml          # Orchestrates all 9 services
├── .env.example                # Environment variable template
├── .env                        # Local environment config (gitignored)
├── .gitignore                  # Git ignore rules
├── README.md                   # This file
├── docs/
│   └── architecture.md         # Detailed architecture documentation
└── services/
    ├── fastapi/                # Data ingestion service
    │   ├── Dockerfile
    │   ├── requirements.txt
    │   └── app/
    │       ├── main.py         # FastAPI application entry point
    │       ├── config.py       # Environment-based configuration
    │       ├── iceberg_utils.py # PyIceberg catalog and table helpers
    │       ├── routes/         # API route handlers
    │       │   ├── customers.py
    │       │   ├── orders.py
    │       │   └── payments.py
    │       ├── templates/      # Jinja2 HTML templates
    │       └── static/         # CSS, JavaScript assets
    │
    ├── spark/                  # Compute and ETL service
    │   ├── Dockerfile
    │   └── jobs/
    │       ├── run_pipeline.py # Main ETL orchestrator
    │       ├── bronze_to_silver.py
    │       └── silver_to_gold.py
    │
    └── streamlit/              # Analytics dashboard
        ├── Dockerfile
        ├── requirements.txt
        └── app/
            └── dashboard.py    # Main Streamlit application
```

---

## Troubleshooting

### Services not starting or crashing

**Symptom:** Containers exit immediately or show `unhealthy` status.

```bash
# Check service logs
docker-compose logs <service-name>

# Check resource usage
docker stats
```

**Common causes:**
- **Insufficient memory** — Spark requires at least 2 GB. Allocate 6 GB+ to Docker Desktop.
- **Port conflicts** — Another process is using 8000, 8080, 8501, 9000, or 9001. Stop conflicting services or adjust port mappings.

### Dashboard shows empty charts

**Symptom:** Streamlit loads but displays no data.

**Fixes:**
- Wait at least 30–60 seconds for the first ETL cycle to complete
- Submit some data through the FastAPI forms first — the pipeline needs input data
- Check ETL logs: `docker-compose logs etl-pipeline`

### MinIO connection errors

**Symptom:** Services can't connect to MinIO or show S3 errors.

**Fixes:**
- Verify MinIO is healthy: `docker-compose ps minio`
- Check credentials match across `.env` — `MINIO_ROOT_USER` must equal `AWS_ACCESS_KEY_ID`
- Ensure the `minio-init` service ran successfully: `docker-compose logs minio-init`

### Nessie catalog errors

**Symptom:** "Catalog not found" or table creation failures.

**Fixes:**
- Nessie depends on PostgreSQL — ensure Postgres is healthy first
- Check Nessie logs: `docker-compose logs nessie`
- Verify the REST endpoint: `curl http://localhost:19120/api/v2/config`

### Full reset

To wipe all data and start fresh:

```bash
docker-compose down -v
docker-compose up -d --build
```

---

## Contributing

Contributions are welcome! Here's how to get started:

1. **Fork** the repository
2. **Create a feature branch:** `git checkout -b feature/my-feature`
3. **Make your changes** with clear, descriptive commits
4. **Test locally** using `docker-compose up -d --build`
5. **Submit a pull request** with a description of your changes

### Guidelines

- Follow existing code style and project conventions
- Add docstrings and type hints to all Python functions
- Update documentation if adding new services or changing configuration
- Ensure all services start and pass health checks before submitting

---

## License

This project is licensed under the **MIT License**.

```
MIT License

Copyright (c) 2025

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
