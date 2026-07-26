# Phase 4 — Architecture

Phase 4 adds **Apache Spark** to process the raw zone into the **Bronze** layer of
the medallion architecture. Spark reads raw JSONL/CSV from MinIO and writes
partitioned, columnar Parquet back to MinIO.

## Services (Docker Compose)

```mermaid
flowchart TB
    subgraph project [Docker Compose project: data-platform / network: platform]
        subgraph core [Core - root compose]
            pg[("postgres\n(source: ecommerce)")]
            minio[("minio\n raw + bronze buckets")]
        end
        subgraph sp [Spark - docker/spark.yml overlay]
            spark["spark node\n(local[*], S3A jars)\nUI :4040"]
        end
    end

    spark -->|"read s3a://raw/..."| minio
    spark -->|"write s3a://bronze/... (Parquet)"| minio
```

## Job: build_bronze

```mermaid
flowchart LR
    subgraph raw [raw bucket]
        rj["postgres_ecommerce/&lt;table&gt;/\ningest_date=.../*.jsonl"]
        rc["files/marketing_campaigns/\ningest_date=.../*.csv"]
    end
    job["build_bronze.py\n(Spark local[*])"]
    subgraph bronze [bronze bucket]
        bt["postgres_ecommerce/&lt;table&gt;/\n_ingest_date=.../*.snappy.parquet"]
        bc["files/marketing_campaigns/\n_ingest_date=.../*.snappy.parquet"]
    end

    rj --> job
    rc --> job
    job -->|"+ audit cols, coalesce(1),\npartitionBy _ingest_date"| bt
    job --> bc
```

- **Engine:** Spark 3.5.3, `local[*]` (multi-core, single node).
- **Format:** Parquet + Snappy (columnar, compressed, self-describing).
- **Partitioning:** by `_ingest_date`, `partitionOverwriteMode=dynamic` (re-run one
  date rewrites only that partition — idempotent/backfill-safe).
- **Audit columns:** `_source`, `_ingest_date`, `_bronze_loaded_at`.

## How Spark reaches MinIO (S3A)

Inside the shared `platform` network, Spark talks to MinIO like S3 via the S3A
connector, pointed at the service name:

| Setting | Value | Why |
| --- | --- | --- |
| `fs.s3a.endpoint` | `http://minio:9000` | service name, not `localhost` |
| `fs.s3a.path.style.access` | `true` | MinIO uses path-style buckets |
| `fs.s3a.connection.ssl.enabled` | `false` | local MinIO is plain HTTP |
| `fs.s3a.aws.credentials.provider` | `SimpleAWSCredentialsProvider` | static key/secret |

Matching jars baked into the image: `hadoop-aws:3.3.4` + `aws-java-sdk-bundle:1.12.262`.

## Verified

- `spark-submit build_bronze.py --ingest-date 2026-07-26` → all sources SUCCESS.
- Bronze objects written: customers (500), products (120), orders (2000),
  order_items (5857), marketing_campaigns (50) — as partitioned Snappy Parquet.
- Read-back confirmed schema + `_ingest_date` partition column.
- Columnar win, e.g. `customers` 152 KiB JSONL → 35 KiB Parquet.
