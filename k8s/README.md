# Kubernetes Deployment Guide

This directory contains the production-grade Kubernetes manifests for deploying the Loan Services CDC Data Lake.

## Prerequisites

As requested, the deployment manifests assume that:
1. **Pre-existing Object Storage (S3 / MinIO):** A bucket named `warehouse` is already created and public/accessible.
2. **Pre-existing Catalog DB:** The PostgreSQL database backend for Nessie catalog (`nessie`) is already running elsewhere.
3. **Internal Database Needed:** Only the transactional/operational database `postgres-app` (with logical replication enabled) is deployed inside the cluster.

---

## Configuration Tuning

Before applying the manifests, update the configurations to match your environments:

1. **`k8s/configmap.yaml`:**
   * Modify `NESSIE_POSTGRES_HOST`, `NESSIE_POSTGRES_PORT`, and `NESSIE_POSTGRES_DB` to point to your pre-existing Nessie catalog database instance.
   * Modify `MINIO_ENDPOINT` and `MINIO_BUCKET` to point to your pre-existing S3 / MinIO object storage.

2. **`k8s/secrets.yaml`:**
   * Modify the base64-encoded credentials (passwords, AWS/MinIO access keys, and tokens) to reflect your target environment security configs.

---

## Deployment Steps

Apply the manifests in the following logical order using `kubectl`:

```bash
# 1. Apply general configurations and credentials
kubectl apply -f configmap.yaml
kubectl apply -f secrets.yaml

# 2. Deploy the databases and brokers
kubectl apply -f postgres-app.yaml
kubectl apply -f kafka.yaml

# 3. Deploy Nessie Catalog (connecting to external DB & MinIO)
kubectl apply -f nessie.yaml

# 4. Deploy Kafka Connect (starts WAL capturing)
kubectl apply -f kafka-connect.yaml

# 5. Deploy Spark Ingestion & ETL Batch Pipelines
kubectl apply -f spark-jobs.yaml

# 6. Deploy FastAPI Core, Next.js Frontend, and run the Seeder Job
kubectl apply -f app.yaml
```

---

## Validation

Verify that all workloads are up, healthy, and configured correctly:

```bash
# Check running pods
kubectl get pods

# Check one-shot jobs (connect-init and seed-data should show Completed status)
kubectl get jobs

# Access the Next.js frontend via NodePort on port 30030
# Example: http://<KUBERNETES_NODE_IP>:30030
```
