# Phase 0 — Architecture

At Phase 0 the platform is just its foundation: two stateful services and the
shared Python library / test harness that talks to them.

## Context diagram

```mermaid
flowchart TB
    dev["Engineer / pytest"]

    subgraph compose [Docker Compose - network: platform]
        postgres[("PostgreSQL 16\n(dp_postgres)\n:5432")]
        minio[("MinIO\n(dp_minio)\nS3 :9000 / UI :9001")]
        createbuckets["createbuckets\n(one-shot init)\ncreates raw/bronze/silver/gold"]
    end

    lib["data_platform library\nconfig.py + connections.py"]

    dev --> lib
    lib -->|"SQLAlchemy engine"| postgres
    lib -->|"boto3 S3 client"| minio
    createbuckets -->|"mc mb (idempotent)"| minio
```

## What exists now

- **PostgreSQL** — reachable, empty. Becomes the source system in Phase 1.
- **MinIO** — reachable, with four empty medallion buckets provisioned.
- **createbuckets** — init container that guarantees the bucket layout exists.
- **data_platform** — typed config + connection factories, exercised by tests.

## What does NOT exist yet

Ingestion (Airflow/Kafka), processing (Spark), lakehouse tables (Iceberg),
modeling (dbt), and serving (FastAPI/RAG). Each arrives in its own phase and
this diagram will be extended accordingly.

## Medallion bucket layout

| Bucket | Layer | Meaning |
| --- | --- | --- |
| `raw` | Landing | Exact copies of source data, immutable |
| `bronze` | Bronze | Raw, typed, ingested into the lakehouse |
| `silver` | Silver | Cleaned & standardized |
| `gold` | Gold | Business models / marts (built by dbt) |
