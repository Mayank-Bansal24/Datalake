# Datalake

A real-time data lake built on the Medallion Architecture (Bronze -> Silver -> Gold).

## Tech Stack
- **Storage/Catalog**: Apache Iceberg, Nessie, MinIO, PostgreSQL
- **Compute**: Apache Spark (PySpark)
- **Ingestion**: FastAPI
- **Visualization**: Streamlit

## How to run

1. Setup environment variables:
```bash
cp .env.example .env
```

2. Start all services:
```bash
docker-compose up -d
```

3. (Optional) Generate sample data:
```bash
pip install requests
python scripts/seed_data.py
```

## Services
- FastAPI (Data Ingestion): http://localhost:8000
- Streamlit (Dashboard): http://localhost:8501
- Spark Master UI: http://localhost:8080
- MinIO Console: http://localhost:9001
- Nessie API: http://localhost:19120
