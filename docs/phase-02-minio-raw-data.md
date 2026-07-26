# Phase 2 — MinIO & Raw Data

---

## 1. Concept

Phase 2 builds the platform's first real pipeline step: **Extract → Store Raw**.
We extract data from our sources — the PostgreSQL `ecommerce` tables (Phase 1)
plus a set of files (CSV/JSON/PDF) and mock API/system exports — and land it,
**unmodified**, in the MinIO `raw` bucket.

The `raw` bucket is the **landing / raw zone** of the medallion architecture: an
immutable, faithful copy of source data, organized by source and ingestion date.

---

## 2. Why enterprises use it

The raw zone is the platform's **source of truth and safety net**:

- **Replayability** — if a bug corrupts Silver or Gold, you rebuild from raw. If
  you only kept transformed data, a bad transformation is unrecoverable.
- **Decoupling** — storage is cheap and separate from compute. You keep
  everything cheaply in object storage and spin up compute (Spark) only when
  processing.
- **Auditability & compliance** — regulators often require the original,
  untransformed record. Raw gives you exactly that, with retention policies.
- **Schema-on-read** — you land data first and impose structure later, so a
  source adding a column never breaks ingestion.

"Land first, transform later" is the defining move of the modern data lake.

---

## 3. Why these technologies were chosen

- **MinIO** — S3-compatible object storage that runs locally. Object stores are
  the standard substrate for data lakes: cheap, durable, infinitely scalable,
  and decoupled from compute. Our boto3 code works unchanged against AWS S3.
- **JSONL for DB extracts** — one JSON object per line. It is append-friendly,
  schema-flexible, human-readable, splittable, and readable by every engine
  (including Spark in Phase 4).
- **Original bytes for files** — CSV/JSON/PDF are landed byte-for-byte. Raw must
  not alter source data.
- **boto3** — the standard AWS SDK; the same client talks to MinIO and S3.

---

## 4. Alternative technologies

| We chose | Alternatives | Why not (here) |
| --- | --- | --- |
| MinIO | AWS S3, GCS, Azure Blob, HDFS | Cloud stores are banned by the project rules; HDFS is heavy and legacy for this use case. |
| JSONL landing | Parquet, Avro, CSV, raw DB dump | Parquet/Avro are columnar/binary (great for Bronze+, added in Phase 4-5); at the raw stage JSONL keeps things simple and lossless. |
| `ingest_date=` partitions | flat keys, per-run UUID folders | Date partitions enable partition pruning and are the industry-standard Hive layout. |
| boto3 | minio-py, s3fs | boto3 is the most transferable skill and matches real S3 usage. |

---

## 5. Tradeoffs

- **JSONL is larger and slower than Parquet.** That's fine for raw: we optimize
  for fidelity and simplicity here, and convert to columnar formats downstream.
- **Decimal serialized as string** avoids float precision loss for money, at the
  cost of needing an explicit cast later. Correctness beats convenience.
- **Overwrite-by-key idempotency** means re-running the same day replaces that
  day's partition. Simple and predictable; a CDC/append strategy comes later
  (Phase 7 streaming).
- **One file per table per day** is simple but not ideal for very large tables
  (you'd shard/split). Fine at our scale.

---

## 6. Folder walkthrough

```
src/data_platform/
├── storage/
│   ├── __init__.py
│   └── object_store.py     # ObjectStore: put/get/list/exists over S3/MinIO
├── sources/
│   └── files.py            # deterministic CSV/JSON/PDF + mock API/system files
└── ingestion/
    ├── __init__.py
    └── extract_raw.py      # Extract -> Store Raw: DB->JSONL + files -> raw bucket

sample-data/generated/      # generated file sources (git-ignored)
├── csv/marketing_campaigns.csv
├── json/{currency_rates,weather,github_commits,jira_issues}.json
└── pdf/company_handbook.pdf
```

---

## 7. Implementation

Raw object-key layout (Hive-style partitioning):

```
{source_system}/{dataset}/ingest_date=YYYY-MM-DD/{filename}
```

Examples that landed in the `raw` bucket:

```
postgres_ecommerce/orders/ingest_date=2026-07-26/orders.jsonl
files/marketing_campaigns/ingest_date=2026-07-26/marketing_campaigns.csv
currency_api/currency_rates/ingest_date=2026-07-26/currency_rates.json
github/commits/ingest_date=2026-07-26/github_commits.json
files/company_handbook/ingest_date=2026-07-26/company_handbook.pdf
```

Run it:

```bash
# generate the source files, then land DB tables + files into raw
python -m data_platform.ingestion.extract_raw
```

Key implementation details:

- `ObjectStore` wraps boto3 with a clean `put/get/list/exists` interface and
  turns S3's "404-as-exception" into a simple boolean.
- `rows_to_jsonl` serializes `Decimal` as string (money safety) and datetimes as
  ISO-8601.
- `extract_postgres_tables` streams each table via SQLAlchemy and lands one JSONL
  object per table under its dated partition.

---

## 8. Testing

```bash
pytest -m unit          # file-gen determinism, key layout, JSONL serialization
pytest -m integration   # ObjectStore round-trip, full landing, count checks
pytest                   # all 35 tests
```

We assert:

1. **Round-trip** — bytes written to MinIO come back identical; missing keys
   return `False` from `exists()`.
2. **Completeness** — all DB tables and all file sources land.
3. **Fidelity** — JSONL line counts equal source row counts; the PDF lands with
   `%PDF` magic bytes.
4. **Determinism** — file generation is byte-identical for a fixed seed.

Integration tests use an isolated `ingest_date=2000-01-01` partition so they
never collide with real runs.

---

## 9. Common mistakes

- **Transforming in the raw zone.** Raw must be an exact copy. Cleaning belongs
  in Silver. Renaming/casting here destroys replayability.
- **Flat, unpartitioned keys.** Without `ingest_date=` partitions, query engines
  must scan every object; partition pruning disappears.
- **Floats for money.** JSON floats lose precision. We serialize `Decimal` as
  string to preserve exact values.
- **Treating object storage like a filesystem.** No real directories, no append,
  no rename. It's a key/value blob store; model it that way.
- **Non-idempotent landing.** Random per-run folders make re-runs pile up
  duplicates. Overwrite-by-key (per partition) keeps runs clean.

---

## 10. Next step

**Phase 3 — Apache Airflow.** So far we run extraction by hand. Airflow will
**orchestrate** it: schedule the extract on a cadence, add retries and alerting,
and make the ingestion observable — the way a real team runs pipelines.
