# Phase 5 — Apache Iceberg: the Silver Lakehouse Layer

---

## 1. Concept

Phase 4 wrote **Bronze** as plain Parquet files. Files are fine to scan, but they
aren't a *table*: there's no atomic commit, no history, no safe way to update a row
or evolve a schema. Phase 5 introduces **Apache Iceberg**, a **table format** that
sits on top of Parquet and turns file piles into real, versioned tables.

We use Iceberg to build the **Silver** layer: read Bronze, **clean and type** the
data (real timestamps, decimal money, a derived `line_total`), and write it as
Iceberg tables addressed through a **catalog** as `lakehouse.silver.<table>`.

```
Bronze (Parquet files)  ──Spark──▶  Silver (Iceberg tables: typed, ACID, versioned)
```

---

## 2. Why enterprises use it

A table format gives you database-like guarantees on top of cheap object storage:

- **ACID commits** — a write either fully happens or not at all. No half-written
  tables, no readers seeing partial data. The catalog swaps one metadata pointer
  atomically.
- **Snapshots + time travel** — every commit creates a snapshot. You can query a
  table *as of* an older snapshot/timestamp — priceless for audits, debugging, and
  reproducible ML training sets.
- **Safe schema evolution** — add/rename/drop columns by metadata only, without
  rewriting data or breaking old readers (Iceberg tracks columns by ID, not name).
- **Hidden partitioning** — you declare `PARTITIONED BY (months(order_ts))` once;
  queries filtering on `order_ts` get pruned automatically. Analysts never write
  `WHERE month = ...`, and you can change the partition scheme without rewriting.
- **Engine-agnostic** — Spark, Trino, Flink, dbt, DuckDB all read the same Iceberg
  tables. No lock-in.

This is the core of the modern **lakehouse**: warehouse semantics, data-lake economics.

---

## 3. Why these technologies were chosen

- **Apache Iceberg** — the leading open table format, with the widest engine
  support and momentum (Snowflake, BigQuery, Databricks, AWS all speak Iceberg).
- **JDBC catalog on PostgreSQL** — a catalog is *just a metadata store* that maps
  table name → current metadata file. Backing it with the Postgres we already run
  teaches that concept with zero new services. It lives in a **dedicated `iceberg`
  database**, isolated from the source `ecommerce` schema.
- **HadoopFileIO over S3A** — reuses the `hadoop-aws` jars from Phase 4, so Iceberg
  reads/writes the MinIO **warehouse** bucket with the same `fs.s3a.*` config. No
  extra AWS bundle needed.
- **Parquet data files** — Iceberg manages Parquet under the hood; we keep the
  columnar benefits from Phase 4 and gain the table layer on top.

---

## 4. Alternative technologies

| We chose | Alternatives | Why not (here) |
| --- | --- | --- |
| Apache Iceberg | Delta Lake, Apache Hudi, plain Parquet | Delta is excellent but Databricks-centric; Hudi targets upsert-heavy streaming. Iceberg is the most open/engine-neutral and the best transferable skill. Plain Parquet has no ACID/time-travel. |
| JDBC catalog (Postgres) | Hive Metastore, REST catalog (Polaris/Nessie/Unity), Hadoop catalog | Hive Metastore is a heavy extra service; REST catalogs are the modern production standard (worth knowing) but add a container + config; Hadoop catalog on S3 lacks atomic commits. JDBC is simple, persistent, and teaches the catalog concept with infra we already have. |
| HadoopFileIO (S3A) | Iceberg S3FileIO (`iceberg-aws-bundle`) | S3FileIO is great in real AWS; reusing S3A avoids shipping another big jar and works fine with MinIO. |

---

## 5. Tradeoffs

- **Catalog in the source Postgres.** Convenient for a lab, but in production the
  lakehouse catalog should be its own service (a REST catalog like Polaris/Nessie,
  or a managed metastore) — never co-located with a source system. We isolate it in
  a dedicated `iceberg` database and call out the real-world pattern.
- **Small files & metadata growth.** Every commit writes new metadata + manifests
  and can create small data files. Production tables need periodic maintenance:
  `rewrite_data_files` (compaction) and `expire_snapshots`. We don't schedule these
  yet; the volume is tiny.
- **`CREATE OR REPLACE ... AS SELECT` full rebuild.** Our Silver build fully
  replaces each table each run — simple and idempotent, but it rewrites everything.
  Real pipelines use `MERGE INTO` for incremental upserts (a natural next step, and
  exactly what Iceberg makes safe).
- **Another moving part.** Iceberg adds a catalog + metadata layer to reason about.
  The payoff (ACID, time travel, evolution) is worth it once data is shared.

---

## 6. Folder walkthrough

```
spark/jobs/
└── build_silver.py                 # Bronze Parquet -> typed Silver Iceberg tables

src/data_platform/processing/
└── iceberg_catalog.py              # PURE catalog config + naming helpers (testable)

docker/
├── spark.Dockerfile               # + iceberg-spark-runtime + postgres JDBC jars
└── spark.yml                      # + Iceberg catalog env (postgres creds, warehouse)

scripts/dev-setup.sh               # `spark` now also creates the `iceberg` catalog DB
docker-compose.yml                 # createbuckets now provisions the `warehouse` bucket
tests/unit/test_iceberg_catalog.py # unit tests for the catalog helpers
```

Iceberg config that could drift lives once in `iceberg_catalog.py`
(`iceberg_spark_conf`, `silver_table`, `jdbc_uri`) and is imported by the job.

---

## 7. Implementation

Bring it up and build Silver:

```bash
./scripts/dev-setup.sh spark        # builds the image, makes the warehouse bucket + iceberg DB
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/build_silver.py --ingest-date 2026-07-26
```

Key design points in `build_silver.py`:

- **Typing is the Silver value-add.** Bronze stored money/timestamps as strings
  (JSONL has neither). Silver casts `unit_price` → `decimal(10,2)`, timestamps via
  `to_timestamp`, and derives `line_total = quantity * unit_price` once so every
  consumer agrees.
- **Hidden partitioning.** `orders` is `PARTITIONED BY (months(order_ts))` — the
  physical layout is Iceberg's concern; queries on `order_ts` prune automatically.
- **Atomic CTAS.** `CREATE OR REPLACE TABLE ... USING iceberg AS SELECT ...` flips
  the table to new data in a single commit.
- **Catalog by service name.** The JDBC catalog URI points at `postgres:5432/iceberg`
  inside the network; the warehouse is `s3a://warehouse` on MinIO.

### How Iceberg lays it out (verified in MinIO)

```
warehouse/silver/orders/
├── data/                       # Parquet data files (one per month partition)
└── metadata/
    ├── 00000-*.metadata.json   # table metadata, one per commit (catalog -> latest)
    ├── snap-<id>-*.avro        # manifest list, one per snapshot
    └── *-m0.avro / *-m1.avro   # manifests tracking data files
```

---

## 8. Testing

1. **Unit tests** (`tests/unit/test_iceberg_catalog.py`) — pin the catalog config
   dict and table naming. Pure Python, no Spark/Java.
2. **End-to-end verification** — after building Silver we exercised every Iceberg
   superpower and confirmed each:

| Feature | What we ran | Result |
| --- | --- | --- |
| Typed schema | `printSchema()` on `order_items` | `unit_price decimal(10,2)`, `line_total decimal(12,2)`, timestamps |
| Hidden partitioning | `SELECT ... FROM orders.partitions` | monthly buckets with per-partition record counts |
| ACID update | `UPDATE ... SET currency='XXX' WHERE order_id=1` | value changed EUR → XXX |
| Time travel | `SELECT ... VERSION AS OF <first_snapshot>` | old value (EUR) still queryable |
| Schema evolution | `ALTER TABLE orders ADD COLUMN is_priority boolean` | column added, no rewrite |
| Snapshot lineage | `SELECT ... FROM orders.snapshots` | `append` then `overwrite` snapshots |

Full suite: **45 passed, 1 skipped** (the guarded Airflow DAG test), lint clean.

---

## 9. Common mistakes

- **Version-mismatched runtime jar.** `iceberg-spark-runtime` must match Spark's
  `major.minor` **and** Scala version (`3.5_2.12` for Spark 3.5). Otherwise the
  catalog fails to register.
- **Forgetting the SQL extensions.** Without
  `IcebergSparkSessionExtensions`, `MERGE`, time travel, and `ALTER TABLE ... ADD
  COLUMN` won't parse.
- **String literals with double quotes in Spark SQL.** `"XXX"` is an *identifier*;
  string literals use single quotes (`'XXX'`).
- **Catalog in a source system (in prod).** Fine for a lab; use a dedicated catalog
  service in production.
- **Never compacting.** Long-lived Iceberg tables need `rewrite_data_files` and
  `expire_snapshots`, or metadata/small files pile up.
- **Confusing the warehouse with medallion buckets.** Iceberg table files live under
  the `warehouse` bucket; the plain `silver` bucket is not used for Iceberg tables.

---

## 10. Next step

**Phase 6 — dbt Core.** With trustworthy Silver tables in place, dbt models the
**Gold** layer: denormalized, business-facing star schemas (facts + dimensions)
built with tested, version-controlled SQL — the analytics-ready top of the medallion.
