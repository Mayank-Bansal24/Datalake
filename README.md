# Loan Services Data Lake

A change data capture lakehouse for a loan business. A web app writes to PostgreSQL, and every change flows through Kafka and Spark into Apache Iceberg tables, ready for dashboards and ad-hoc SQL. The app never writes to the lake itself.

The whole platform runs from one Docker Compose file.

## How it works

```mermaid
flowchart LR
  UI[Next.js forms] --> API[FastAPI]
  API --> PG[(PostgreSQL)]
  PG -- write-ahead log --> DBZ[Debezium]
  DBZ --> K[Kafka]
  K -- Spark Structured Streaming --> B[(Bronze)]
  B -- Spark ETL --> S[(Silver)]
  S -- Spark ETL --> G[(Gold)]
  G --> API2[FastAPI] --> D[Next.js dashboard]
  S --> SR[StarRocks]
  SR --> SS[Superset]
```

Bronze, Silver and Gold are Iceberg tables stored in MinIO, with Nessie as the catalog.

## Design decisions

- **ETL runs only when there is new data.** The pipeline watches Iceberg snapshot IDs on the Bronze tables and stores the last one it processed, so each run reads only the files added since then.
- **Deletes carry through.** A row deleted in PostgreSQL is also removed from Silver.
- **Upserts use `MERGE INTO`.** Events for the same key are deduplicated first, so the latest change wins.
- **Gold is skipped when Silver hasn't changed.**
- **Tables maintain themselves.** A daily job compacts small files and expires old snapshots.
- **StarRocks reads Iceberg directly** through an external catalog, so nothing is copied for ad-hoc queries.

## Run it

You need Docker with Compose.

```bash
git clone https://github.com/Mayank-Bansal24/Datalake.git
cd Datalake
cp .env.example .env
```

StarRocks signs in to MinIO with the login written in `services/starrocks/init.sql`, so the two must match. In `.env`, set `MINIO_ROOT_USER` and `AWS_ACCESS_KEY_ID` to its `access_key`, and `MINIO_ROOT_PASSWORD` and `AWS_SECRET_ACCESS_KEY` to its `secret_key`. Then start everything:

```bash
docker compose up -d
```

Sample loan data is loaded automatically by the `seed-data` container. By default the ETL checks for new data every 15 minutes. To see results sooner, lower `ETL_POLL_INTERVAL_SECONDS` in `.env` before starting.

| Service | Address |
|---|---|
| App and dashboard | http://localhost:3000 |
| API | http://localhost:8000 |
| Superset | http://localhost:8088 |
| MinIO console | http://localhost:9001 |
| Kafka Connect | http://localhost:8083/connectors |
| StarRocks (MySQL protocol) | localhost:9030 |

The default logins in `.env.example` are for local use only. Change them before running this anywhere else.

## Data model

Branches, customers, loan officers, loan applications, loan accounts and EMI repayments. Applications carry a status such as applied, under review, approved, rejected or disbursed.

## Project layout

| Folder | What's in it |
|---|---|
| `services/connect` | Debezium connector setup |
| `services/spark/jobs` | Streaming ingest, ETL, watermarks and compaction |
| `services/fastapi` | API and Iceberg reader |
| `services/frontend` | Next.js forms and dashboard |
| `services/starrocks` | External catalog and example queries |
| `k8s` | Kubernetes manifests |

## Limits

- Built to run on one machine, for learning and demonstration.
- There are no automated tests yet.
