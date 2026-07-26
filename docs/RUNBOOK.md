# Runbook — Recreate the Full Platform from a Clean Clone

This document is the **single source of truth** for standing up the entire
Modern Data Engineering Platform locally, verifying each phase, and using the
UIs. Every command is copy-pasteable.

**Prerequisites:** Docker Desktop running, Python 3.9+, ~8 GB free RAM, ports
5432, 8000, 8080, 8501, 9000, 9001, 9092, 6333 available.

**Estimated time:** ~45–60 minutes on first run (image builds + embedding model
download).

---

## 0. Clone and bootstrap

```bash
cd /path/to/your/projects
git clone <your-repo-url> lakeforge   # or use your existing clone
cd lakeforge

cp .env.example .env

python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,streaming,api]"
```

Verify tooling:

```bash
docker info                          # Docker daemon must respond
pytest -m unit -q                    # fast unit tests, no services needed
```

---

## 1. Core infrastructure (Phase 0)

```bash
./scripts/dev-setup.sh up
```

**Verify:**

| Check | Command / URL | Expected |
| --- | --- | --- |
| Postgres healthy | `docker ps \| grep dp_postgres` | `healthy` |
| MinIO healthy | `docker ps \| grep dp_minio` | `healthy` |
| Buckets exist | MinIO console http://localhost:9001 | `raw`, `bronze`, `silver`, `gold`, `warehouse` |
| DBeaver / psql | host `localhost`, port `5432`, db `platform`, user `platform`, pass `platform_pass` | connects |

---

## 2. Source data (Phase 1)

```bash
source .venv/bin/activate
python -m data_platform.sources.seed
```

**Verify:**

```bash
docker exec dp_postgres psql -U platform -d platform -c "\dt ecommerce.*"
# Expect: customers, products, orders, order_items in the ecommerce schema

docker exec dp_postgres psql -U platform -d platform -c \
  "SELECT 'customers' t, count(*) FROM ecommerce.customers
   UNION ALL SELECT 'products', count(*) FROM ecommerce.products
   UNION ALL SELECT 'orders', count(*) FROM ecommerce.orders
   UNION ALL SELECT 'order_items', count(*) FROM ecommerce.order_items;"
# Expect: 500, 120, 2000, ~5857 rows
```

**UI:** DBeaver → schema `ecommerce` → `SELECT count(*) FROM ecommerce.customers;` → 500 rows.

---

## 3. Raw landing (Phase 2)

```bash
python -m data_platform.ingestion.extract_raw
```

**Verify:**

- MinIO console → bucket `raw` → folders `postgres_ecommerce/`, `currency_api/`, `files/`, `github/`, `jira/`
- JSONL/CSV/PDF files present under `ingest_date=YYYY-MM-DD/` partitions

---

## 4. Airflow orchestration (Phase 3)

```bash
./scripts/dev-setup.sh airflow
```

Wait ~60s for the webserver, then:

**UI:** http://localhost:8080 — login `admin` / `admin`

**Verify:**

- DAG `raw_ingestion` visible and unpaused
- Trigger manually → all tasks green
- MinIO `raw/` updated for the logical date

```bash
docker exec dp_airflow_scheduler airflow dags list | grep raw_ingestion
docker exec dp_airflow_scheduler airflow dags list-runs -d raw_ingestion | head -5
```

---

## 5. Bronze layer — Spark (Phase 4)

```bash
./scripts/dev-setup.sh spark

INGEST_DATE=$(date -u +%F)
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/build_bronze.py --ingest-date "$INGEST_DATE"
```

**Verify:**

- MinIO → bucket `bronze` → partitioned Parquet (`source=.../ingest_date=...`)
- **Spark UI** (while job runs): http://localhost:4040

---

## 6. Silver layer — Iceberg (Phase 5)

Ensure the Iceberg catalog database exists (first time only):

```bash
docker exec dp_postgres psql -U platform -d postgres -tc \
  "SELECT 1 FROM pg_database WHERE datname='iceberg'" | grep -q 1 || \
  docker exec dp_postgres psql -U platform -d postgres -c "CREATE DATABASE iceberg;"
```

Build Silver:

```bash
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/build_silver.py --ingest-date "$INGEST_DATE"
```

**Verify:**

```bash
docker exec -w /tmp dp_spark /opt/spark/bin/spark-sql -e \
  "SHOW TABLES IN lakehouse.silver; SELECT count(*) FROM lakehouse.silver.orders;"
```

- MinIO → `warehouse/silver/` → Iceberg `data/` + `metadata/` folders

**Note:** There is no separate Iceberg web portal. Inspect tables via Spark SQL,
dbt, the API, or MinIO file browser.

---

## 7. Gold layer — dbt (Phase 6)

```bash
./scripts/dev-setup.sh dbt

# Create namespaces Thrift Server expects (first time)
docker exec -w /tmp dp_spark /opt/spark/bin/spark-sql -e \
  "CREATE NAMESPACE IF NOT EXISTS lakehouse.default; CREATE NAMESPACE IF NOT EXISTS lakehouse.gold;"

docker exec dp_dbt dbt debug
docker exec dp_dbt dbt build
```

**Verify:**

- All 4 mart models + tests pass (`dim_customers`, `dim_products`, `fct_orders`, `fct_order_items`)
- MinIO → `warehouse/gold/` → Iceberg tables

---

## 8. Streaming — Kafka (Phase 7)

```bash
./scripts/dev-setup.sh kafka

pip install -e ".[streaming]"   # if not already
python -m data_platform.streaming.producer --count 2000

docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/stream_clickstream_bronze.py
```

**Verify:**

```bash
docker exec -w /tmp dp_spark /opt/spark/bin/spark-sql -e \
  "SELECT count(*) FROM lakehouse.bronze.clickstream_events;"
# Expect ~2000 rows
```

---

## 9. Data API (Phase 8)

```bash
./scripts/dev-setup.sh api
```

**UI:** http://localhost:8000/docs (Swagger)

**Verify:**

```bash
curl -s http://localhost:8000/health | python3 -m json.tool
curl -s http://localhost:8000/analytics/revenue-by-category | python3 -m json.tool
curl -s http://localhost:8000/analytics/funnel | python3 -m json.tool
curl -s "http://localhost:8000/clickstream/recent?limit=5" | python3 -m json.tool
```

---

## 10. Analytics dashboard (Phase 9)

```bash
./scripts/dev-setup.sh dashboard
```

**UI:** http://localhost:8501

**Verify visually:**

- KPI row shows revenue, units, events, purchases
- Revenue-by-category bar chart
- Top products chart
- Clickstream funnel
- Recent events table

---

## 11. AI / RAG (Phase 10)

```bash
./scripts/dev-setup.sh ai
# Builds Qdrant, rebuilds API with fastembed, indexes 128 documents
# First run downloads BAAI/bge-small-en-v1.5 (~30s)
```

**UI:**

- RAG ask (browser): http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy
- Swagger AI endpoints: http://localhost:8000/docs → `/ai/search`, `/ai/ask`
- Qdrant dashboard: http://localhost:6333/dashboard → collection `knowledge_base`

**Verify:**

```bash
open "http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy"
curl -s "http://localhost:8000/ai/search?q=return%20policy&top_k=3" | python3 -m json.tool
curl -s "http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy" | python3 -m json.tool
```

Expected: top search hit is "Return & Refund Policy"; ask returns the 30-day
refund text with `"generator": "extractive"`.

**Re-index after Gold rebuild:**

```bash
docker exec dp_api python -m data_platform.ai.indexer
# or: curl -X POST http://localhost:8000/ai/index
```

---

## 12. Full test suite

```bash
source .venv/bin/activate
pip install -e ".[dev,streaming,api]"   # api extra for DuckDB unit tests

pytest -m unit -q                        # always green, no services
pytest -m integration -q                 # needs stack up; skips if unreachable
pytest -q                                # everything
ruff check .
```

---

## 13. All UIs at a glance

| Service | URL | Credentials |
| --- | --- | --- |
| MinIO console | http://localhost:9001 | `minioadmin` / `minioadmin` |
| Airflow | http://localhost:8080 | `admin` / `admin` |
| Spark UI (during jobs) | http://localhost:4040 | — |
| Data API (Swagger) | http://localhost:8000/docs | — |
| Analytics dashboard | http://localhost:8501 | — |
| RAG ask (browser) | http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy | — |
| Qdrant dashboard | http://localhost:6333/dashboard | — |
| PostgreSQL (DBeaver) | `localhost:5432` | `platform` / `platform_pass` |

---

## 14. Tear down

```bash
./scripts/dev-setup.sh down     # stop containers, keep data volumes
./scripts/dev-setup.sh reset    # stop + delete ALL volumes (fresh start)
```

---

## 15. Troubleshooting

| Symptom | Fix |
| --- | --- |
| `Cannot connect to Docker daemon` | Start Docker Desktop |
| DBeaver password error | Enter `platform_pass` on the **Main** tab, not SSH |
| API `tables_reachable: false` | Run Phases 5–7 first (Silver, Gold, stream) |
| Dashboard blank / error | Ensure API is up and Gold exists |
| `/ai/*` returns 503 | Run `docker exec dp_api python -m data_platform.ai.indexer` |
| dbt `SHOW TABLE EXTENDED` error | Use Thrift method (already configured); ensure Thrift Server is up |
| Kafka producer can't connect | Use `localhost:9092` from host; `kafka:29092` from containers |
| Embedding model re-downloads | Ensure `fastembed_cache` volume is mounted (ai overlay) |

---

## 16. Phase lesson docs

Each phase has a detailed lesson in `docs/`:

| Phase | Doc |
| --- | --- |
| 0 | [phase-00-project-setup.md](phase-00-project-setup.md) |
| 1 | [phase-01-postgresql-sample-data.md](phase-01-postgresql-sample-data.md) |
| 2 | [phase-02-minio-raw-data.md](phase-02-minio-raw-data.md) |
| 3 | [phase-03-airflow-orchestration.md](phase-03-airflow-orchestration.md) |
| 4 | [phase-04-spark-bronze.md](phase-04-spark-bronze.md) |
| 5 | [phase-05-iceberg-silver.md](phase-05-iceberg-silver.md) |
| 6 | [phase-06-dbt-gold.md](phase-06-dbt-gold.md) |
| 7 | [phase-07-kafka-streaming.md](phase-07-kafka-streaming.md) |
| 8 | [phase-08-fastapi-serving.md](phase-08-fastapi-serving.md) |
| 9 | [phase-09-dashboard.md](phase-09-dashboard.md) |
| 10 | [phase-10-rag-ai.md](phase-10-rag-ai.md) |

Architecture diagrams: [`architecture/`](../architecture/)

Advanced topics (planning only): [ADVANCED-ROADMAP.md](ADVANCED-ROADMAP.md)

Latest full verification results: [VERIFICATION-REPORT.md](VERIFICATION-REPORT.md)
