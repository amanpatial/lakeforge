# Phase 4 — Apache Spark: Building the Bronze Layer

---

## 1. Concept

Phases 1–3 **moved** data: we generated a source system, landed exact copies into
the `raw` bucket, and orchestrated that with Airflow. The raw zone is faithful but
awkward for analytics — it's row-oriented JSONL/CSV, untyped, and one file per
partition-per-source.

Phase 4 **processes** data for the first time. Apache Spark reads the raw landings
from MinIO and writes the **Bronze** layer: the same records, but rewritten as
**columnar Parquet**, **partitioned**, and stamped with **audit columns**. Bronze
is the first refined tier of the **medallion architecture**:

```
raw (exact copies)  ──Spark──▶  Bronze (columnar, partitioned, audited)
                                   └─ later ─▶ Silver (cleaned) ─▶ Gold (business)
```

Bronze intentionally stays close to the source shape. We do **not** do heavy
business cleaning here — that's Silver's job. Bronze's contract is: *"the raw data,
now in an efficient lakehouse format, with lineage."*

---

## 2. Why enterprises use it

- **Columnar storage wins.** Analytics reads a few columns over many rows. Parquet
  stores column-by-column with compression, so a query scans far less data. In our
  run, `customers` shrank from **152 KiB JSONL → 35 KiB Parquet**, `orders` from
  **416 KiB → 38 KiB** — and column pruning makes reads even cheaper.
- **Distributed by design.** Spark splits work across cores/nodes and processes
  files in parallel. The *same* job runs on a laptop (`local[*]`) or a 100-node
  cluster (`--master ...`) — only a config flag changes.
- **A refinement boundary.** Bronze decouples "how data arrived" (raw) from "how
  analysts consume it" (typed, partitioned tables). Downstream stages never touch
  the fragile raw formats again.
- **Lineage.** Audit columns (`_source`, `_ingest_date`, `_bronze_loaded_at`) let
  you trace every Bronze row back to when and where it came from.

---

## 3. Why these technologies were chosen

- **Apache Spark** — the industry-standard engine for large-scale data processing:
  mature, Python-friendly (PySpark), reads/writes every common format and storage
  system, and the skill transfers directly to Databricks/EMR/Glue.
- **Parquet + Snappy** — the default lakehouse file format: columnar, compressed,
  self-describing (embedded schema), and readable by Spark, dbt, DuckDB, Trino, etc.
- **S3A connector (hadoop-aws)** — lets Spark talk to MinIO exactly as it would to
  real S3. We bake the matching `hadoop-aws` + `aws-java-sdk-bundle` jars into a
  custom image so there are no runtime downloads.
- **`local[*]` mode** — genuine multi-core parallelism with zero cluster ops; ideal
  for a single-node lab.

---

## 4. Alternative technologies

| We chose | Alternatives | Why not (here) |
| --- | --- | --- |
| Apache Spark | dbt-only, DuckDB, Polars, Flink, Pandas | Spark is the enterprise default for distributed batch processing and scales unchanged. DuckDB/Polars are great single-node but don't teach the cluster model; Flink is streaming-first (that's Phase 8's Kafka story). |
| Parquet | ORC, Avro, raw CSV/JSON | Parquet is the lakehouse lingua franca. ORC is comparable (Hive-centric); Avro is row-oriented (good for streaming, not analytics scans). |
| `local[*]` | Standalone cluster, Kubernetes, YARN | A cluster adds master/worker/broker ops for no learning gain locally. The job is master-agnostic, so scaling out is a flag change. |
| Baked S3A jars | `--packages` at submit | Runtime Ivy downloads need network and aren't reproducible; a versioned image is the production pattern. |

---

## 5. Tradeoffs

- **Spark is heavy for small data.** A JVM + Spark session to process 8k rows is
  overkill — but the point is the *pattern* and that it scales to billions of rows
  unchanged.
- **`coalesce(1)` for tiny partitions.** We write one file per partition to avoid
  the **small-files problem** (thousands of tiny objects cripple query planners).
  At real scale you'd instead target a file size (e.g. repartition to ~128 MB
  files) rather than always collapsing to one.
- **Schema inference.** Spark infers types from JSON/CSV. That's convenient for
  Bronze but not authoritative — numbers stored as strings in raw (money, to avoid
  float drift) stay strings here. **Silver** applies rigorous, explicit typing.
- **`local[*]` is single-node.** No fault tolerance across machines; fine for a lab.

---

## 6. Folder walkthrough

```
spark/
└── jobs/
    └── build_bronze.py            # the Spark job: read raw → write Bronze Parquet

src/data_platform/processing/
├── __init__.py
└── bronze_paths.py                # PURE, testable path + S3A-config helpers

docker/
├── spark.Dockerfile              # apache/spark:3.5.3 + hadoop-aws + aws-sdk jars
└── spark.yml                     # compose overlay: single idle spark node (:4040)

scripts/dev-setup.sh              # new `spark` command builds + starts the overlay
tests/unit/test_bronze_paths.py   # unit tests for the pure helpers (no Spark needed)
```

Why the split? The **pure logic** (URI layout, S3A settings) lives in
`data_platform.processing.bronze_paths` so it can be unit-tested in the lean dev
venv without installing Spark/Java. The Spark job imports those helpers, keeping a
single definition of the raw→bronze layout.

---

## 7. Implementation

Bring it up and run the job:

```bash
./scripts/dev-setup.sh spark        # builds the Spark image, starts the node
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/build_bronze.py --ingest-date 2026-07-26
```

Key design points in `build_bronze.py`:

- **Read raw, add lineage, write Parquet.** For each Postgres table: read the
  JSONL, add `_source`/`_ingest_date`/`_bronze_loaded_at`, and write partitioned
  Parquet to `s3a://bronze/postgres_ecommerce/<table>`.
- **Partition by `_ingest_date`** with `partitionOverwriteMode=dynamic`, so
  re-running one date rewrites *only* that partition — idempotent, backfill-safe.
- **`coalesce(1)` + Snappy** — one compressed file per partition (small-files
  mitigation for our data volume).
- **MinIO via S3A** — `s3a.endpoint`, path-style access, SSL off, static creds.
  Reaches MinIO by service name (`minio:9000`), not `localhost`.
- **Multi-format** — also reads the `marketing_campaigns` **CSV** to show Spark
  handling more than one source format.

---

## 8. Testing

Two complementary checks:

1. **Unit tests** (`tests/unit/test_bronze_paths.py`) — pin the raw→bronze URI
   layout and the S3A config dict. Pure Python, no Spark/Java, always run.
2. **End-to-end verification** (run during bring-up):

```bash
# Run the job, then confirm Bronze objects exist:
docker exec dp_minio sh -c "mc alias set local http://localhost:9000 minioadmin minioadmin; mc ls -r local/bronze"
```

The build wrote **500 customers, 120 products, 2000 orders, 5857 order_items, and
50 marketing campaigns** to Bronze as partitioned Snappy Parquet, and a read-back
confirmed the schema and `_ingest_date` partition column.

The full suite is **41 passed, 1 skipped** (the guarded Airflow DAG test).

---

## 9. Common mistakes

- **Mismatched S3A jars.** `hadoop-aws` **must** match Spark's bundled Hadoop
  version (3.3.4 for Spark 3.5.x), and `aws-java-sdk-bundle` must match that
  `hadoop-aws`. Mismatches cause cryptic `ClassNotFoundException`s — the #1 S3A
  gotcha.
- **Forgetting path-style access for MinIO.** MinIO doesn't do virtual-host bucket
  addressing by default; without `fs.s3a.path.style.access=true` you get DNS/host
  errors.
- **The small-files problem.** Writing thousands of tiny files (default many
  partitions × many tasks) destroys read performance. Control output file count
  deliberately.
- **Over-cleaning in Bronze.** Bronze should mirror the source shape. Heavy
  transforms belong in Silver; doing them too early couples ingestion to business
  logic.
- **`mode("overwrite")` without dynamic partition overwrite.** A plain overwrite
  can wipe *all* partitions instead of just the one you're rewriting.
- **Using `localhost` inside the container.** Spark reaches MinIO by compose
  service name on the shared network.

---

## 10. Next step

**Phase 5 — Apache Iceberg.** Bronze today is plain Parquet files. Iceberg adds a
**table format** on top: ACID transactions, schema evolution, time travel, and
hidden partitioning — turning our file piles into real, versioned lakehouse tables.
