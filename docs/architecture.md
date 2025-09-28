# Architecture Documentation

> Detailed technical architecture of the Real-Time Data Lake platform.

---

## Table of Contents

- [System Overview](#system-overview)
- [Component Deep Dive](#component-deep-dive)
- [Data Architecture](#data-architecture)
- [Iceberg & Nessie Integration](#iceberg--nessie-integration)
- [Data Flow](#data-flow)
- [Docker Infrastructure](#docker-infrastructure)
- [Security Considerations](#security-considerations)
- [Scaling Considerations](#scaling-considerations)

---

## System Overview

The Real-Time Data Lake is a fully containerized analytics platform that implements the **Medallion Architecture** pattern using modern open-source data engineering tools. It provides an end-to-end pipeline from web-based data ingestion through to interactive analytics dashboards.

The platform is composed of **9 Docker services** organized into four functional layers:

| Layer | Services | Responsibility |
|---|---|---|
| **Storage** | MinIO, PostgreSQL | Object storage for data files, relational storage for catalog metadata |
| **Catalog** | Nessie | Iceberg REST catalog with Git-like versioning |
| **Compute** | Spark Master, Spark Worker, ETL Pipeline | Distributed ETL processing across Medallion layers |
| **Application** | FastAPI, Streamlit | Data ingestion interface and analytics dashboard |

A **MinIO Init** sidecar container handles one-time bucket provisioning on startup.

### Design Principles

- **Separation of compute and storage** — Spark processes data stored in MinIO via Iceberg; either can be scaled independently
- **Schema-on-read with guardrails** — Iceberg provides ACID transactions and schema enforcement on top of object storage
- **Event-driven ingestion** — Each form submission creates an immutable event record in the Bronze layer
- **Incremental processing** — ETL jobs process only new data on each cycle, minimizing redundant computation
- **Infrastructure as code** — The entire platform is defined declaratively in `docker-compose.yml`

---

## Component Deep Dive

### MinIO (Object Storage)

**Purpose:** S3-compatible object storage that holds all Iceberg data files, metadata, and manifests.

**Configuration:**
```yaml
image: minio/minio:latest
command: server /data --console-address ":9001"
ports:
  - "9000:9000"   # S3 API
  - "9001:9001"   # Web Console
```

**Key design decisions:**
- Uses MinIO instead of cloud S3 for fully local, zero-cost development
- A single bucket (`warehouse`) holds all Iceberg data across all three Medallion layers
- Path-style access is enabled (`s3.path-style-access=true`) since MinIO doesn't support virtual-hosted-style URLs
- The `minio-init` sidecar creates the bucket with public anonymous access for simplified local development

**Storage layout within the `warehouse` bucket:**
```
s3://warehouse/
├── bronze/
│   ├── customers/       # Raw customer events
│   ├── orders/          # Raw order events
│   └── payments/        # Raw payment events
├── silver/
│   ├── customers/       # Cleaned customer records
│   ├── orders/          # Validated and enriched orders
│   └── payments/        # Reconciled payments
└── gold/
    ├── revenue_summary/ # Daily revenue aggregations
    ├── customer_metrics/ # Customer lifetime value
    └── order_analytics/ # Order trends and statistics
```

**Connections:** All services interact with MinIO through the S3 API — PyIceberg (FastAPI, Streamlit) and Spark both use S3-compatible clients configured with `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` environment variables that map to MinIO credentials.

---

### PostgreSQL (Catalog Backend)

**Purpose:** Persistent relational database that stores Nessie's internal catalog state — commit history, branch pointers, and table references.

**Configuration:**
```yaml
image: postgres:16-alpine
environment:
  POSTGRES_USER: ${POSTGRES_USER}
  POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
  POSTGRES_DB: ${POSTGRES_DB}
```

**Key design decisions:**
- Alpine variant for minimal image size (~80 MB)
- Dedicated `nessie` database isolates catalog metadata
- Named volume (`pgdata`) persists data across container restarts
- Health check uses `pg_isready` for reliable dependency ordering

**Connections:** Only Nessie connects to PostgreSQL. No application service interacts with PostgreSQL directly.

---

### Nessie (Iceberg Catalog)

**Purpose:** Git-like catalog server that manages Iceberg table metadata with branching, tagging, and merge semantics. Exposes both the Nessie API (v2) and the Iceberg REST catalog protocol.

**Configuration:**
```yaml
image: ghcr.io/projectnessie/nessie:0.99.0
environment:
  NESSIE_VERSION_STORE_TYPE: JDBC2
  NESSIE_CATALOG_DEFAULT_WAREHOUSE: ${MINIO_BUCKET}
  NESSIE_CATALOG_WAREHOUSES_WAREHOUSE_LOCATION: s3://${MINIO_BUCKET}/
  NESSIE_CATALOG_SERVICE_S3_DEFAULT_OPTIONS_ENDPOINT: http://minio:9000
```

**Key design decisions:**
- JDBC2 persistence backend (PostgreSQL) ensures catalog state survives restarts — the default in-memory store would lose all table metadata
- Nessie serves as a **unified Iceberg REST catalog**, so both Spark and PyIceberg use the same catalog endpoint
- The warehouse location points to the MinIO bucket root; individual tables use namespace-based paths
- Nessie's `main` branch is used as the default; feature branches can be created for isolated development

**API endpoints:**
| Endpoint | Protocol | Used By |
|---|---|---|
| `http://nessie:19120/iceberg/main` | Iceberg REST | Spark catalog configuration |
| `http://nessie:19120/iceberg` | Iceberg REST | PyIceberg (FastAPI, Streamlit) |
| `http://nessie:19120/api/v2` | Nessie API | Branch management, catalog inspection |

**Connections:** Nessie connects to PostgreSQL for metadata persistence and MinIO for data file management. All compute and application services connect to Nessie as their Iceberg catalog.

---

### Spark Master & Worker (Compute)

**Purpose:** Distributed compute cluster that executes the ETL pipeline. The master coordinates job scheduling; workers execute tasks.

**Configuration:**
```yaml
# Master
command: /opt/spark/bin/spark-class org.apache.spark.deploy.master.Master
ports:
  - "8080:8080"   # Web UI
  - "7077:7077"   # Cluster protocol

# Worker
command: /opt/spark/bin/spark-class org.apache.spark.deploy.worker.Worker spark://spark-master:7077
environment:
  SPARK_WORKER_MEMORY: 2g
  SPARK_WORKER_CORES: 2
```

**Key design decisions:**
- Standalone cluster mode (not YARN or Kubernetes) for simplicity in a Docker environment
- Single worker with 2 GB memory and 2 cores — sufficient for demonstration workloads
- Custom Docker image includes Iceberg runtime JARs, AWS SDK, and the ETL Python scripts
- The Spark Web UI at port 8080 provides visibility into running/completed jobs

**Connections:** The Spark Master listens on port 7077 for worker registrations and job submissions. Workers pull tasks from the master. The ETL pipeline container submits jobs to the master.

---

### ETL Pipeline (Medallion Processing)

**Purpose:** Continuously running Spark application that orchestrates the Bronze → Silver → Gold transformation pipeline.

**Configuration:**
```yaml
command: >
  /opt/spark/bin/spark-submit
    --master spark://spark-master:7077
    --conf spark.sql.catalog.nessie=org.apache.iceberg.spark.SparkCatalog
    --conf spark.sql.catalog.nessie.type=rest
    --conf spark.sql.catalog.nessie.uri=http://nessie:19120/iceberg/main
    /opt/spark/jobs/run_pipeline.py
environment:
  ETL_INTERVAL_SECONDS: ${ETL_INTERVAL_SECONDS}
```

**Key design decisions:**
- Runs in an infinite loop with a configurable sleep interval (`ETL_INTERVAL_SECONDS`, default 30s)
- Uses `restart: on-failure` to automatically recover from transient errors
- Spark Iceberg catalog is configured entirely via `spark-submit` conf flags
- The pipeline script is baked into the Docker image at build time

**Processing stages per cycle:**
1. Read new/unprocessed records from Bronze tables
2. Apply Silver transformations (cleaning, deduplication, enrichment)
3. Write results to Silver tables
4. Read from Silver tables and compute Gold aggregations
5. Write aggregated results to Gold tables

**Connections:** Submits jobs to Spark Master, reads/writes Iceberg tables via the Nessie catalog, and stores data in MinIO.

---

### FastAPI (Data Ingestion)

**Purpose:** Web application providing HTML forms for data entry and a REST API for programmatic data ingestion. Writes all incoming data as raw events to Bronze-layer Iceberg tables.

**Configuration:**
```yaml
ports:
  - "8000:8000"
environment:
  NESSIE_URI: ${NESSIE_URI}
  MINIO_ENDPOINT: ${MINIO_ENDPOINT}
  MINIO_BUCKET: ${MINIO_BUCKET}
```

**Key design decisions:**
- PyIceberg is used for direct Iceberg writes from Python — no Spark dependency for ingestion
- Each form submission creates an immutable event record with a UUID and timestamp
- HTML templates use a polished dark theme with responsive design
- Health check endpoint (`/health`) enables Docker dependency ordering

**API routes:**
| Route | Method | Description |
|---|---|---|
| `/` | GET | Landing page with navigation |
| `/customers` | GET/POST | Customer creation form and handler |
| `/orders` | GET/POST | Order creation form and handler |
| `/payments` | GET/POST | Payment creation form and handler |
| `/health` | GET | Health check endpoint |
| `/docs` | GET | Auto-generated Swagger UI |

**Connections:** Connects to Nessie (Iceberg catalog) and MinIO (data storage) via PyIceberg. Does not directly interact with Spark or PostgreSQL.

---

### Streamlit (Analytics Dashboard)

**Purpose:** Interactive analytics dashboard that reads Gold-layer Iceberg tables and renders charts, KPIs, and data tables.

**Configuration:**
```yaml
ports:
  - "8501:8501"
environment:
  FASTAPI_URL: http://fastapi:8000
  NESSIE_URI: ${NESSIE_URI}
```

**Key design decisions:**
- Reads directly from Gold Iceberg tables via PyIceberg — no intermediate database or API
- Auto-refreshes on each page load to reflect the latest ETL results
- Depends on FastAPI health check to ensure the catalog is available before starting

**Connections:** Connects to Nessie (Iceberg catalog) and MinIO (data storage) via PyIceberg. Links to FastAPI URL for navigation.

---

## Data Architecture

### Medallion Architecture Overview

```mermaid
graph LR
    subgraph Bronze ["🥉 Bronze Layer"]
        BC["customers_raw"]
        BO["orders_raw"]
        BP["payments_raw"]
    end

    subgraph Silver ["🥈 Silver Layer"]
        SC["customers"]
        SO["orders"]
        SP["payments"]
    end

    subgraph Gold ["🥇 Gold Layer"]
        GR["revenue_summary"]
        GC["customer_metrics"]
        GO["order_analytics"]
    end

    BC -->|"Clean & Deduplicate"| SC
    BO -->|"Validate & Enrich"| SO
    BP -->|"Reconcile"| SP

    SC -->|"Aggregate"| GC
    SO -->|"Aggregate"| GR
    SO -->|"Aggregate"| GO
    SP -->|"Aggregate"| GR
```

---

### Bronze Layer Schema

All Bronze tables share a common metadata envelope around the raw event payload.

#### `bronze.customers`

```mermaid
erDiagram
    BRONZE_CUSTOMERS {
        string event_id PK "UUID — unique event identifier"
        timestamp ingested_at "When the event was received"
        string source "Origin system (e.g., 'fastapi_form')"
        string name "Customer full name"
        string email "Customer email address"
        string segment "Customer segment (Enterprise, SMB, Consumer)"
        timestamp created_at "Customer creation timestamp"
    }
```

#### `bronze.orders`

```mermaid
erDiagram
    BRONZE_ORDERS {
        string event_id PK "UUID — unique event identifier"
        timestamp ingested_at "When the event was received"
        string source "Origin system"
        string order_id "Business order identifier"
        string customer_id "Reference to customer"
        string product "Product name"
        int quantity "Number of units"
        float unit_price "Price per unit"
        float total_amount "Computed total"
        string status "Order status (pending, confirmed, shipped)"
        timestamp created_at "Order creation timestamp"
    }
```

#### `bronze.payments`

```mermaid
erDiagram
    BRONZE_PAYMENTS {
        string event_id PK "UUID — unique event identifier"
        timestamp ingested_at "When the event was received"
        string source "Origin system"
        string payment_id "Business payment identifier"
        string order_id "Reference to order"
        float amount "Payment amount"
        string method "Payment method (credit_card, bank_transfer, etc.)"
        string status "Payment status (completed, pending, failed)"
        timestamp created_at "Payment creation timestamp"
    }
```

**Ingestion pattern:**
- Each form submission generates a single event row
- Events are append-only — no updates or deletes at the Bronze level
- The `event_id` (UUID v4) ensures global uniqueness across all events
- `ingested_at` is set server-side at write time for consistent ordering

**Partitioning:** Bronze tables are partitioned by day on the `ingested_at` column, enabling efficient time-range pruning during ETL reads.

---

### Silver Layer Schema

Silver tables represent the cleaned, current state of each entity with strong typing and referential integrity.

```mermaid
erDiagram
    SILVER_CUSTOMERS ||--o{ SILVER_ORDERS : "places"
    SILVER_ORDERS ||--o{ SILVER_PAYMENTS : "paid_by"

    SILVER_CUSTOMERS {
        string customer_id PK "Deduplicated customer key"
        string name "Cleaned customer name"
        string email "Validated email"
        string segment "Standardized segment"
        timestamp created_at "First seen timestamp"
        timestamp updated_at "Last update timestamp"
    }

    SILVER_ORDERS {
        string order_id PK "Deduplicated order key"
        string customer_id FK "Reference to customers"
        string customer_name "Denormalized from customers"
        string product "Product name"
        int quantity "Validated quantity (> 0)"
        float unit_price "Validated price (> 0)"
        float total_amount "Recomputed: quantity × unit_price"
        string status "Validated status enum"
        timestamp created_at "Order timestamp"
        timestamp updated_at "Last update timestamp"
    }

    SILVER_PAYMENTS {
        string payment_id PK "Deduplicated payment key"
        string order_id FK "Reference to orders"
        float amount "Validated amount (> 0)"
        string method "Standardized payment method"
        string status "Validated status enum"
        timestamp created_at "Payment timestamp"
        timestamp updated_at "Last update timestamp"
    }
```

**Transformation rules applied during Bronze → Silver:**

| Rule | Description |
|---|---|
| **Deduplication** | Records are deduplicated by business key (`customer_id`, `order_id`, `payment_id`), keeping the latest event |
| **Type casting** | Strings are trimmed, amounts are cast to decimal, timestamps are normalized to UTC |
| **Null handling** | Required fields are validated; records with null keys are dropped and logged |
| **Enrichment** | Orders are enriched with `customer_name` from the customers table |
| **Recomputation** | `total_amount` on orders is recomputed as `quantity × unit_price` to ensure consistency |
| **Status validation** | Status fields are validated against allowed enum values |

---

### Gold Layer Schema

Gold tables are pre-aggregated for fast analytical queries. They are fully recomputed on each ETL cycle from Silver tables.

```mermaid
erDiagram
    GOLD_REVENUE_SUMMARY {
        date order_date "Aggregation date"
        float daily_revenue "Total revenue for the day"
        int daily_orders "Number of orders for the day"
        float avg_order_value "Average order value"
        float cumulative_revenue "Running total revenue"
    }

    GOLD_CUSTOMER_METRICS {
        string customer_id "Customer identifier"
        string customer_name "Customer name"
        string segment "Customer segment"
        int total_orders "Lifetime order count"
        float total_revenue "Lifetime revenue"
        float avg_order_value "Average order value"
        timestamp first_order "First order date"
        timestamp last_order "Most recent order date"
    }

    GOLD_ORDER_ANALYTICS {
        string status "Order status"
        int order_count "Count of orders in this status"
        float total_value "Total value of orders"
        float avg_value "Average value per order"
    }
```

**Aggregation logic:**
- **Revenue Summary:** Groups orders by date, computes daily totals, and uses a window function for cumulative revenue
- **Customer Metrics:** Joins customers with their orders to compute lifetime value, order count, and activity dates
- **Order Analytics:** Groups by order status for operational visibility into the pipeline

---

## Iceberg & Nessie Integration

### How Iceberg Tables Work

Apache Iceberg is an open table format that brings database-like capabilities to data lake storage:

```mermaid
graph TB
    subgraph "Iceberg Table Structure"
        C["Catalog (Nessie)"]
        TM["Table Metadata<br/>(metadata.json)"]
        ML["Manifest List<br/>(snap-*.avro)"]
        MF["Manifest Files<br/>(*.avro)"]
        DF["Data Files<br/>(*.parquet)"]
    end

    C -->|"Points to current"| TM
    TM -->|"Lists snapshots"| ML
    ML -->|"References"| MF
    MF -->|"Tracks"| DF
```

| Component | Format | Description |
|---|---|---|
| **Catalog** | Nessie REST | Maps table names to their current metadata location |
| **Table Metadata** | JSON | Defines schema, partitioning, snapshots, and sort orders |
| **Manifest List** | Avro | Lists all manifest files for a given snapshot |
| **Manifest Files** | Avro | Tracks individual data files with column-level statistics |
| **Data Files** | Parquet | Actual columnar data, stored in MinIO |

### Nessie as REST Catalog

Nessie serves as the central Iceberg REST catalog for all services. It provides:

- **Unified table namespace** — All services (FastAPI, Spark, Streamlit) see the same tables
- **Atomic commits** — Table updates are atomic, preventing partial reads
- **Conflict resolution** — Concurrent writes are detected and resolved

**Catalog URI configuration:**

```python
# PyIceberg (FastAPI, Streamlit)
catalog = load_catalog("nessie", **{
    "type": "rest",
    "uri": "http://nessie:19120/iceberg",
    "s3.endpoint": "http://minio:9000",
    "s3.access-key-id": "admin",
    "s3.secret-access-key": "changeme",
})
```

```python
# Spark (via spark-submit conf)
--conf spark.sql.catalog.nessie.type=rest
--conf spark.sql.catalog.nessie.uri=http://nessie:19120/iceberg/main
```

### Branch & Merge Capabilities

Nessie's Git-like model enables powerful development workflows:

```mermaid
gitGraph
    commit id: "Initial tables"
    commit id: "Add customers"
    branch dev
    commit id: "Test new schema"
    commit id: "Validate transforms"
    checkout main
    commit id: "Production writes"
    merge dev id: "Merge validated schema"
    commit id: "Continue production"
```

- **Branching:** Create isolated namespaces for testing schema changes without affecting production
- **Tagging:** Mark specific catalog states for reproducibility
- **Merging:** Promote validated changes from development to production branches
- **Audit trail:** Every catalog change is recorded with a commit hash

### Time Travel Queries

Iceberg's snapshot mechanism enables querying data as it existed at any point in time:

```sql
-- Query the orders table as of a specific snapshot
SELECT * FROM nessie.silver.orders
VERSION AS OF <snapshot-id>;

-- Query as of a specific timestamp
SELECT * FROM nessie.silver.orders
TIMESTAMP AS OF '2025-08-15 10:00:00';
```

This is particularly useful for:
- **Debugging** — Investigate what data looked like before a problematic ETL run
- **Auditing** — Prove what data existed at a regulatory checkpoint
- **Rollback** — Revert to a known-good snapshot after a bad write

---

## Data Flow

### Detailed Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant FastAPI
    participant PyIceberg as PyIceberg Client
    participant Nessie
    participant MinIO
    participant SparkETL as Spark ETL
    participant Streamlit

    Note over User, Streamlit: Data Ingestion Flow

    User->>FastAPI: Submit form (customer/order/payment)
    FastAPI->>FastAPI: Validate input & generate event_id
    FastAPI->>PyIceberg: Append row to Bronze table
    PyIceberg->>Nessie: Load table metadata
    Nessie-->>PyIceberg: Return current snapshot
    PyIceberg->>MinIO: Write Parquet data file
    PyIceberg->>Nessie: Commit new snapshot
    Nessie->>MinIO: Store updated metadata
    FastAPI-->>User: Success response with confirmation

    Note over User, Streamlit: ETL Processing (every 30s)

    SparkETL->>Nessie: Load Bronze table metadata
    Nessie-->>SparkETL: Return table locations
    SparkETL->>MinIO: Read Bronze Parquet files
    SparkETL->>SparkETL: Clean, deduplicate, enrich
    SparkETL->>MinIO: Write Silver Parquet files
    SparkETL->>Nessie: Commit Silver snapshots

    SparkETL->>Nessie: Load Silver table metadata
    Nessie-->>SparkETL: Return table locations
    SparkETL->>MinIO: Read Silver Parquet files
    SparkETL->>SparkETL: Aggregate into Gold tables
    SparkETL->>MinIO: Write Gold Parquet files
    SparkETL->>Nessie: Commit Gold snapshots

    Note over User, Streamlit: Dashboard Query Flow

    User->>Streamlit: Open dashboard
    Streamlit->>PyIceberg: Read Gold tables
    PyIceberg->>Nessie: Load table metadata
    Nessie-->>PyIceberg: Return current snapshot
    PyIceberg->>MinIO: Read Parquet data files
    PyIceberg-->>Streamlit: Return DataFrames
    Streamlit-->>User: Render charts and KPIs
```

### Write Path (Ingestion)

1. User submits an HTML form in the FastAPI web interface
2. FastAPI validates the input and generates a unique `event_id` (UUID v4) and `ingested_at` timestamp
3. PyIceberg appends the event as a new row to the appropriate Bronze Iceberg table
4. Under the hood, PyIceberg:
   - Loads the current table metadata from Nessie
   - Writes a new Parquet data file to MinIO
   - Commits a new snapshot to Nessie atomically
5. The user receives a success confirmation with the event ID

### Transform Path (ETL)

1. The ETL pipeline wakes up on its configured interval (default: 30 seconds)
2. **Bronze → Silver:**
   - Reads all records from Bronze tables via Spark's Iceberg integration
   - Applies cleaning rules: type casting, null validation, deduplication by business key
   - Enriches orders with customer names from the Silver customers table
   - Writes/overwrites Silver tables with the cleaned dataset
3. **Silver → Gold:**
   - Reads from Silver tables
   - Computes aggregations using Spark SQL: revenue by date, customer metrics, order statistics
   - Writes/overwrites Gold tables with aggregated results
4. Each write is an atomic Iceberg commit through the Nessie catalog

### Read Path (Dashboard)

1. User opens the Streamlit dashboard at `http://localhost:8501`
2. Streamlit initializes a PyIceberg catalog connection to Nessie
3. For each widget/chart, Streamlit reads the relevant Gold table
4. PyIceberg resolves the latest snapshot via Nessie and reads Parquet files from MinIO
5. Data is loaded into Pandas DataFrames and rendered as interactive Plotly/Altair charts

---

## Docker Infrastructure

### Service Dependency Graph

```mermaid
graph TB
    PG["PostgreSQL"] --> N["Nessie"]
    MI["MinIO"] --> N
    MI --> INIT["MinIO Init"]
    N --> ETL["ETL Pipeline"]
    INIT --> ETL
    SM["Spark Master"] --> ETL
    SM --> SW["Spark Worker"]
    N --> FA["FastAPI"]
    INIT --> FA
    FA --> ST["Streamlit"]

    style PG fill:#336791,color:#fff
    style MI fill:#C72E49,color:#fff
    style N fill:#4B8BBE,color:#fff
    style SM fill:#E25A1C,color:#fff
    style SW fill:#E25A1C,color:#fff
    style ETL fill:#E25A1C,color:#fff
    style FA fill:#009688,color:#fff
    style ST fill:#FF4B4B,color:#fff
    style INIT fill:#C72E49,color:#fff
```

**Startup order (enforced via health checks and `depends_on`):**

1. **PostgreSQL** and **MinIO** start in parallel (no dependencies)
2. **MinIO Init** runs after MinIO is healthy — creates the `warehouse` bucket
3. **Nessie** starts after both PostgreSQL and MinIO are healthy
4. **Spark Master** starts independently
5. **Spark Worker** starts after Spark Master is healthy
6. **ETL Pipeline** starts after Spark Master is healthy, Nessie is healthy, and MinIO Init has completed
7. **FastAPI** starts after Nessie is healthy and MinIO Init has completed
8. **Streamlit** starts after FastAPI is healthy

### Network Configuration

All services communicate over a single Docker bridge network named `lakehouse`:

```yaml
networks:
  lakehouse:
    driver: bridge
```

Services reference each other by their Docker Compose service names (e.g., `minio`, `nessie`, `spark-master`). No ports are exposed to the host network except those explicitly mapped in the `ports` configuration.

**Internal service discovery:**

| Service | Internal Hostname | Internal Port(s) |
|---|---|---|
| PostgreSQL | `postgres` | 5432 |
| MinIO | `minio` | 9000 |
| Nessie | `nessie` | 19120 |
| Spark Master | `spark-master` | 7077, 8080 |
| FastAPI | `fastapi` | 8000 |
| Streamlit | `streamlit` | 8501 |

### Volume Management

Two named volumes persist data across container restarts:

| Volume | Mount Point | Service | Contents |
|---|---|---|---|
| `pgdata` | `/var/lib/postgresql/data` | PostgreSQL | Nessie catalog metadata, commit history |
| `minio_data` | `/data` | MinIO | All Iceberg data files, metadata, manifests |

**Important:** Running `docker-compose down -v` will delete both volumes, erasing all data. Use `docker-compose down` (without `-v`) to stop services while preserving data.

### Health Check Strategy

Every stateful service implements a health check to ensure correct dependency ordering:

| Service | Health Check | Interval | Retries |
|---|---|---|---|
| PostgreSQL | `pg_isready -U ${POSTGRES_USER}` | 5s | 10 |
| MinIO | `mc ready local` | 5s | 10 |
| Nessie | `curl -f http://localhost:19120/api/v2/config` | 5s | 15 |
| Spark Master | `curl -f http://localhost:8080` | 10s | 10 |
| FastAPI | `curl -f http://localhost:8000/health` | 10s | 10 |

The `depends_on` conditions use `service_healthy` to wait for health checks to pass before starting dependent services. The `minio-init` sidecar uses `service_completed_successfully` since it's a run-once container.

---

## Security Considerations

### Credential Management

All sensitive credentials are managed through environment variables defined in the `.env` file:

```
# .env (gitignored)
MINIO_ROOT_USER=admin
MINIO_ROOT_PASSWORD=changeme
POSTGRES_USER=nessie
POSTGRES_PASSWORD=changeme
```

**Best practices implemented:**
- `.env` is listed in `.gitignore` — credentials are never committed to version control
- `.env.example` provides a template with placeholder values
- AWS-style credentials (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`) mirror MinIO credentials, avoiding duplicate secrets

**Recommendations for shared/production environments:**
- Rotate all default passwords before deployment
- Use Docker secrets or a vault system (e.g., HashiCorp Vault) for production credential injection
- Restrict `.env` file permissions to the deploying user

### Network Isolation

- All inter-service communication occurs within the `lakehouse` Docker bridge network
- Only explicitly mapped ports are accessible from the host
- Services that don't need external access (e.g., PostgreSQL in a production setup) can have their port mappings removed

**Ports exposed to host:**

| Port | Service | Recommended for Production |
|---|---|---|
| 8000 | FastAPI | Yes (behind reverse proxy) |
| 8501 | Streamlit | Yes (behind reverse proxy) |
| 8080 | Spark UI | No (admin only) |
| 9001 | MinIO Console | No (admin only) |
| 19120 | Nessie API | No (internal only) |
| 5432 | PostgreSQL | No (internal only) |

### MinIO Access Policies

- The `warehouse` bucket is created with public anonymous read access for simplified local development
- In production, this should be changed to private access with IAM-style policies
- MinIO supports S3-compatible bucket policies, IAM users, and STS for fine-grained access control

---

## Scaling Considerations

### Adding More Spark Workers

To scale compute capacity, add additional Spark worker instances in `docker-compose.yml`:

```yaml
spark-worker-2:
  build:
    context: ./services/spark
    dockerfile: Dockerfile
  command: /opt/spark/bin/spark-class org.apache.spark.deploy.worker.Worker spark://spark-master:7077
  depends_on:
    spark-master:
      condition: service_healthy
  environment:
    SPARK_MODE: worker
    SPARK_WORKER_MEMORY: 2g
    SPARK_WORKER_CORES: 2
    AWS_ACCESS_KEY_ID: ${AWS_ACCESS_KEY_ID}
    AWS_SECRET_ACCESS_KEY: ${AWS_SECRET_ACCESS_KEY}
    AWS_REGION: ${AWS_REGION}
  networks:
    - lakehouse
```

Alternatively, use `docker-compose up --scale spark-worker=3` to run multiple instances of the existing worker definition.

**Considerations:**
- Each worker requires its own memory allocation — ensure the Docker host has sufficient RAM
- Spark automatically distributes tasks across available workers
- Monitor the Spark UI at `http://localhost:8080` to verify workers are registered

### MinIO Distributed Mode

For higher throughput and redundancy, MinIO can be run in distributed (multi-node) mode:

```yaml
minio:
  image: minio/minio:latest
  command: server http://minio{1...4}/data{1...2} --console-address ":9001"
```

**Considerations:**
- Distributed mode requires at least 4 MinIO instances
- Provides erasure coding for data durability
- Significantly increases storage throughput for parallel reads/writes
- Requires a load balancer in front of the MinIO instances

### ETL Frequency Tuning

The `ETL_INTERVAL_SECONDS` environment variable controls how often the pipeline processes new data:

| Setting | Use Case | Trade-off |
|---|---|---|
| `10` | Near-real-time dashboards | Higher CPU usage, more frequent Iceberg snapshots |
| `30` (default) | Balanced latency and resource usage | Good for development and demos |
| `60` | Resource-constrained environments | Lower overhead, but dashboard data is up to 1 minute stale |
| `300` | Batch-oriented workloads | Minimal resource usage, 5-minute data latency |

**Note:** More frequent ETL cycles create more Iceberg snapshots. Periodically run snapshot expiration to clean up old metadata:

```sql
-- In Spark SQL
CALL nessie.system.expire_snapshots('silver.customers', TIMESTAMP '2025-01-01 00:00:00');
```

### Additional Scaling Paths

| Component | Scaling Strategy |
|---|---|
| **FastAPI** | Run multiple instances behind a load balancer; PyIceberg handles concurrent writes via Iceberg's optimistic concurrency |
| **Streamlit** | Deploy multiple instances; each reads independently from Gold tables |
| **Nessie** | Nessie can be clustered for high availability; PostgreSQL can be replicated |
| **PostgreSQL** | Use managed PostgreSQL (e.g., AWS RDS, Cloud SQL) for production workloads |
