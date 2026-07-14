# WAL Level Deep Dive + RAM Optimization Guide

## Part 1: WAL Level — Deep Explanation

### What is the Write-Ahead Log (WAL)?

PostgreSQL never writes data changes directly to disk tables first.
Every change goes to the WAL **first**, then to the actual data files.
This gives you crash recovery — if Postgres dies mid-write, it replays
the WAL on restart to reconstruct the correct state.

```
┌─────────────────────────────────────────────────────┐
│  Client: UPDATE loans SET status = 'approved'       │
│                          │                          │
│                          ▼                          │
│          ┌───────────────────────────┐              │
│          │  WAL Buffer (in RAM)      │              │
│          │  LSN 0/1A001000:          │              │
│          │    rel=loans, blk=42,     │              │
│          │    offset=8, old=pending  │              │
│          │    new=approved           │              │
│          └──────────┬────────────────┘              │
│                     │ fsync                         │
│                     ▼                               │
│          ┌───────────────────────────┐              │
│          │  WAL Files on Disk        │              │
│          │  pg_wal/000000010000000A  │              │
│          └──────────┬────────────────┘              │
│                     │ background writer             │
│                     ▼                               │
│          ┌───────────────────────────┐              │
│          │  Actual Table Data Files  │              │
│          └───────────────────────────┘              │
└─────────────────────────────────────────────────────┘
```

The WAL is the source of truth. Tables are just a materialized cache of it.

---

### The 3 WAL Levels

```
minimal ──────────────── replica ──────────────── logical
  │                          │                        │
  │ Only enough to           │ Enough for             │ Full row
  │ recover from             │ physical streaming     │ before/after
  │ a crash                  │ replication            │ images
  │                          │                        │
  │ Fastest, smallest        │ Default                │ Required by
  │ WAL files                │ pg_basebackup works    │ Debezium CDC
  │                          │ Standby replicas work  │ Logical replication
  │                          │                        │ pglogical, wal2json
```

#### minimal
- Writes the absolute minimum — just enough for crash recovery
- Bulk operations (COPY, CREATE INDEX) skip WAL entirely
- **Cannot do streaming replication at all**

#### replica (default)
- Records every page change in enough detail for a physical standby
- A standby gets a byte-for-byte copy of the primary
- Cannot decode individual row changes — just raw page diffs

#### logical
- Records the **logical** change: which row changed, what the old value
  was, what the new value is
- This is what Debezium reads via the `pgoutput` plugin
- Overhead: WAL files are larger (full row images on every UPDATE)

---

### What Exactly Debezium Reads

Debezium uses PostgreSQL's **logical decoding** API:

```
postgres-app
    │
    │  pg_create_logical_replication_slot('debezium', 'pgoutput')
    │
    ▼
┌──────────────────────────────────────────────────────┐
│  Logical Decoding                                    │
│                                                      │
│  WAL: "blk=42, offset=8, xid=5821, old_tuple=..."   │
│            │                                         │
│            │  pgoutput plugin decodes                │
│            ▼                                         │
│  JSON: {                                             │
│    "op": "u",                                        │
│    "before": {"status": "pending", "id": "abc123"},  │
│    "after":  {"status": "approved","id": "abc123"},  │
│    "ts_ms": 1720970000000                            │
│  }                                                   │
└──────────────┬───────────────────────────────────────┘
               │
               ▼  via replication protocol
         Kafka Connect (Debezium)
               │
               ▼
         Kafka topic: loandb.public.loan_applications
```

At `replica` level, the WAL says "page 42 block 8 changed" — you
can't get the old/new row values from that. At `logical` level it
includes the full before/after tuple. That's why you need it.

---

### The Replication Slot Problem in Detail

```sql
-- This slot is created by Debezium
SELECT slot_name, restart_lsn, confirmed_flush_lsn
FROM pg_replication_slots;

--  slot_name | restart_lsn  | confirmed_flush_lsn
-- -----------+--------------+--------------------
--  debezium  | 0/1A000000   | 0/1A800000
```

PostgreSQL CANNOT delete WAL segments before `restart_lsn`.

Scenario: Debezium goes down for 2 hours while your app writes
heavily. Current WAL position is 0/5A000000 but the slot still
holds at 0/1A000000. PostgreSQL must keep ALL WAL between those
two points — that could be gigabytes.

If `pg_wal/` fills the disk → **PostgreSQL shuts down entirely**.

This is why on a shared instance, a stuck Debezium slot would
also crash the Nessie catalog database.

---

## Part 2: Current RAM Usage (Estimated)

| Container          | Image                        | Idle RAM  | Peak RAM  |
|--------------------|------------------------------|-----------|-----------|
| postgres-app       | postgres:16-alpine           | ~60 MB    | ~200 MB   |
| postgres-nessie    | postgres:16-alpine           | ~60 MB    | ~150 MB   |
| kafka              | confluentinc/cp-kafka:7.6.0  | ~600 MB   | ~1.2 GB   |
| schema-registry    | confluentinc/cp-schema-registry | ~300 MB | ~500 MB  |
| kafka-connect      | custom (Debezium)            | ~600 MB   | ~1 GB     |
| minio              | minio/minio:latest           | ~80 MB    | ~300 MB   |
| nessie             | ghcr.io/projectnessie/nessie | ~400 MB   | ~700 MB   |
| spark-master       | custom (apache/spark)        | ~400 MB   | ~800 MB   |
| spark-worker       | custom (apache/spark)        | ~1.2 GB   | ~4 GB     |
| kafka-to-bronze    | custom (apache/spark)        | ~800 MB   | ~2 GB     |
| etl-pipeline       | custom (apache/spark)        | ~800 MB   | ~2 GB     |
| fastapi            | python:3.11-slim             | ~80 MB    | ~150 MB   |
| frontend           | node:20-alpine               | ~60 MB    | ~100 MB   |
| **TOTAL**          |                              | **~5.4 GB** | **~13 GB** |

---

## Part 3: Optimizations (Concrete Changes)

### 1. Biggest Win: Tune Spark Memory

Current: `SPARK_WORKER_MEMORY: 4g` — this is massive for a demo.

```yaml
# docker-compose.yml changes:

spark-worker:
  environment:
    SPARK_WORKER_MEMORY: 1g        # was 4g — saves ~3 GB
    SPARK_WORKER_CORES: 2          # was 4

kafka-to-bronze:
  command: >
    /opt/spark/bin/spark-submit
    --master local[1]              # was local[2] — 1 thread enough
    --driver-memory 512m           # ADD THIS
    --executor-memory 512m         # ADD THIS
    ...

etl-pipeline:
  command: >
    /opt/spark/bin/spark-submit
    --master spark://spark-master:7077
    --driver-memory 512m           # ADD THIS
    --executor-memory 512m         # ADD THIS
    --conf spark.executor.cores=1  # ADD THIS
    ...
```
**Saves: ~3–4 GB**

---

### 2. Drop Schema Registry (Not Actually Used)

Your Kafka Connect uses `JsonConverter` (not Avro), so Schema Registry
is never called — it's running for nothing.

```yaml
# Remove entirely:
# schema-registry:
#   image: confluentinc/cp-schema-registry:7.6.0
```

Also remove it from `kafka-connect` depends_on.
**Saves: ~300–500 MB**

---

### 3. Tune Kafka JVM

Confluent Kafka defaults to 1–2 GB heap. For a single-node demo:

```yaml
kafka:
  environment:
    KAFKA_HEAP_OPTS: "-Xmx512m -Xms256m"   # ADD THIS
    KAFKA_JVM_PERFORMANCE_OPTS: "-XX:+UseG1GC -XX:MaxGCPauseMillis=20"
```
**Saves: ~400–600 MB**

---

### 4. Tune Kafka Connect JVM

```yaml
kafka-connect:
  environment:
    KAFKA_HEAP_OPTS: "-Xmx512m -Xms256m"   # ADD THIS
```
**Saves: ~300–400 MB**

---

### 5. Tune Nessie JVM

Nessie is a Quarkus app — very tunable:

```yaml
nessie:
  environment:
    JAVA_OPTS_APPEND: "-Xmx256m -Xms128m"  # ADD THIS
```
**Saves: ~200–300 MB**

---

### 6. Tune PostgreSQL (Both Instances)

PostgreSQL defaults are conservative but still wasteful for demo:

```yaml
postgres-app:
  command: >
    postgres
    -c wal_level=logical
    -c max_replication_slots=4     # was 10 — you only need 1
    -c max_wal_senders=4           # was 10
    -c shared_buffers=64MB         # default is 128MB
    -c max_connections=20          # default is 100
    -c wal_keep_size=64MB          # limit WAL retention

postgres-nessie:
  command: >
    postgres
    -c shared_buffers=32MB
    -c max_connections=10
```
**Saves: ~100–150 MB total**

---

### 7. Remove spark-master + spark-worker for ETL (Use local Mode)

The standalone cluster (spark-master + spark-worker) uses ~1.6 GB
just sitting idle. For a demo ETL that runs every 30s, `local[*]`
mode is identical in output but needs no cluster:

```yaml
etl-pipeline:
  command: >
    /opt/spark/bin/spark-submit
    --master local[2]              # was spark://spark-master:7077
    --driver-memory 512m
    ...

# Remove spark-master and spark-worker entirely
```
**Saves: ~1.6 GB**

---

### Summary of All Savings

| Change                              | RAM Saved  |
|-------------------------------------|------------|
| Spark worker memory 4g → 1g         | ~3 GB      |
| Spark driver/executor memory caps   | ~1 GB      |
| Remove Schema Registry              | ~400 MB    |
| Kafka JVM tuning                    | ~500 MB    |
| Kafka Connect JVM tuning            | ~400 MB    |
| Nessie JVM tuning                   | ~250 MB    |
| PostgreSQL tuning (both)            | ~150 MB    |
| Remove standalone Spark cluster     | ~1.6 GB    |
| **Total savings**                   | **~7.3 GB** |

| State       | RAM Needed  |
|-------------|-------------|
| Before      | ~13 GB peak |
| After       | ~5–6 GB peak |
| **Minimum** | ~8 GB host RAM recommended |
| **Comfortable** | ~12 GB host RAM |

---

### Want me to apply all these changes to docker-compose.yml?

The Schema Registry removal + JVM tuning + Spark local mode changes
can all be applied right now. Just say "apply optimizations".

