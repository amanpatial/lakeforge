# spark/

**Active since Phase 4.**

Apache Spark (PySpark) reads raw data from MinIO and performs distributed
processing — typing, partitioning, and optimization — writing the **Bronze**
layer of the medallion architecture as columnar Parquet. (Silver/Gold and Iceberg
tables arrive in later phases.)

## Layout

```
spark/
└── jobs/
    ├── build_bronze.py    # raw JSONL/CSV -> Bronze Parquet (partitioned, audited)
    └── build_silver.py    # Bronze Parquet -> Silver Iceberg tables (typed, ACID)
```

Pure, testable helpers (URI layout + S3A config) live in the shared library at
`src/data_platform/processing/bronze_paths.py`, so the raw→bronze contract has a
single definition and can be unit-tested without Spark/Java.

## How to run

```bash
# Build the Spark image (S3A jars baked in) and start the node:
./scripts/dev-setup.sh spark

# Build the Bronze layer for a given raw ingest_date:
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/build_bronze.py --ingest-date $(date -u +%F)

# Build the Silver layer as Iceberg tables (Phase 5):
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/build_silver.py --ingest-date $(date -u +%F)

# Inspect the output:
docker exec dp_minio sh -c \
  "mc alias set local http://localhost:9000 minioadmin minioadmin; mc ls -r local/bronze"
```

## Design notes

- **`local[*]` mode** — real multi-core parallelism, single node. Scaling to a
  cluster is a `--master` flag change; the job code is identical.
- **S3A → MinIO** — custom image (`docker/spark.Dockerfile`) bakes in matching
  `hadoop-aws:3.3.4` + `aws-java-sdk-bundle:1.12.262` jars; the job configures
  path-style access, SSL off, and static credentials, reaching MinIO by service
  name (`minio:9000`).
- **Output** — Snappy Parquet, partitioned by `_ingest_date` with dynamic
  partition overwrite (idempotent, backfill-safe), one file per partition to avoid
  the small-files problem at this data volume.
- **Lineage** — every Bronze row carries `_source`, `_ingest_date`,
  `_bronze_loaded_at`.

See the lessons [`docs/phase-04-spark-bronze.md`](../docs/phase-04-spark-bronze.md)
and [`docs/phase-05-iceberg-silver.md`](../docs/phase-05-iceberg-silver.md), plus the
diagrams in [`architecture/`](../architecture/).
