# End-to-End Verification Report

**Date:** 2026-07-26  
**Environment:** macOS, Docker Desktop, local `lakeforge` repo  
**Git HEAD:** `d195948` (Phase 10 complete)

This report records the results of a full platform verification across Phases 0–10.
Use it as a checklist when validating after changes or on a new machine.

---

## Summary

| Phase | Component | Status | Notes |
| --- | --- | --- | --- |
| 0 | Docker core (Postgres + MinIO) | ✅ PASS | Both healthy; 5 buckets present |
| 1 | PostgreSQL source data | ✅ PASS | `ecommerce` schema: 500/120/2000/5857 rows |
| 2 | Raw landing (MinIO) | ✅ PASS | 41 objects in `raw/` bucket |
| 3 | Airflow orchestration | ✅ PASS | DAG `raw_ingestion` unpaused; runs SUCCESS |
| 4 | Bronze (Spark Parquet) | ✅ PASS | 5 Parquet files for ingest_date=2026-07-26 |
| 5 | Silver (Iceberg) | ✅ PASS | 4 tables: 500/120/2000/5857 rows |
| 6 | Gold (dbt star schema) | ✅ PASS | 4 marts; **18/18 dbt tests PASS** |
| 7 | Kafka streaming | ✅ PASS | 2,500 clickstream events in Bronze Iceberg |
| 8 | FastAPI serving layer | ✅ PASS | `/health` ok; analytics + catalog endpoints work |
| 9 | Streamlit dashboard | ✅ PASS | HTTP 200; reaches API (6 categories) |
| 10 | RAG (fastembed + Qdrant) | ✅ PASS | 128 vectors indexed; search/ask grounded |

**Automated tests:** 61 passed, 1 skipped (Airflow DAG integrity — no Airflow in venv)  
**Integration tests:** 19 passed (including API + AI endpoints)  
**Lint:** ruff all checks passed

---

## Phase 0 — Core infrastructure

```
Postgres: accepting connections
MinIO buckets: bronze/, gold/, raw/, silver/, warehouse/
Containers: dp_postgres (healthy), dp_minio (healthy)
```

---

## Phase 1 — Source data

Tables live in the **`ecommerce` schema** (not `public`):

| Table | Rows |
| --- | --- |
| ecommerce.customers | 500 |
| ecommerce.products | 120 |
| ecommerce.orders | 2,000 |
| ecommerce.order_items | 5,857 |

**Note:** If tables are missing, run `python -m data_platform.sources.seed`.

---

## Phase 2 — Raw landing

MinIO `raw/` bucket contains partitioned objects:

- `postgres_ecommerce/` — JSONL per table per ingest_date
- `currency_api/` — REST API JSON
- `files/` — CSV + PDF
- `github/`, `jira/` — JSON sources

Total objects: 41

---

## Phase 3 — Airflow

| Check | Result |
| --- | --- |
| DAG ID | `raw_ingestion` |
| Paused | False |
| Recent runs | SUCCESS (manual + scheduled) |
| UI | http://localhost:8080 (`admin` / `admin`) |

---

## Phase 4 — Bronze

Spark job output in MinIO `bronze/`:

| Source | Files |
| --- | --- |
| postgres_ecommerce/customers | Parquet, ingest_date=2026-07-26 |
| postgres_ecommerce/products | Parquet |
| postgres_ecommerce/orders | Parquet |
| postgres_ecommerce/order_items | Parquet |
| files/marketing_campaigns | Parquet |

Spark UI: http://localhost:4040 (during jobs)

---

## Phase 5 — Silver (Iceberg)

Namespaces: `bronze`, `silver`, `gold`, `default`

| Table | Rows |
| --- | --- |
| lakehouse.silver.customers | 500 |
| lakehouse.silver.products | 120 |
| lakehouse.silver.orders | 2,000 |
| lakehouse.silver.order_items | 5,857 |

Warehouse files: MinIO `warehouse/silver/` (data/ + metadata/)

---

## Phase 6 — Gold (dbt)

| Mart | Rows |
| --- | --- |
| gold.dim_customers | 500 |
| gold.dim_products | 120 |
| gold.fct_orders | 2,000 |
| gold.fct_order_items | 5,857 |

**dbt test:** 18/18 PASS (unique, not_null, relationships, accepted_values)

---

## Phase 7 — Kafka streaming

| Check | Result |
| --- | --- |
| Topic | clickstream_events |
| Bronze table | lakehouse.bronze.clickstream_events |
| Row count | 2,500 |
| Top event | page_view (970) |

---

## Phase 8 — FastAPI

| Endpoint | Result |
| --- | --- |
| GET /health | `status: ok`, `tables_reachable: true` |
| GET /analytics/revenue-by-category | 6 categories; top = Sports ($1,077,170) |
| GET /analytics/funnel | 7 event types; 2,500 total events |
| GET /products?limit=1 | 200 OK |
| Swagger UI | http://localhost:8000/docs |

---

## Phase 9 — Dashboard

| Check | Result |
| --- | --- |
| Streamlit health | HTTP 200 (`/_stcore/health`) |
| API reachability | 200, 6 categories from dashboard container |
| UI | http://localhost:8501 |

Panels: KPI row, revenue bar, top products, funnel, recent events table.

---

## Phase 10 — RAG

| Check | Result |
| --- | --- |
| Embedding model | BAAI/bge-small-en-v1.5 (384-dim, fastembed/ONNX) |
| Qdrant collection | `knowledge_base`, 128 points, status green |
| GET /ai/search?q=shipping | Top hit: "Shipping & Delivery" (score 0.74) |
| GET /ai/ask?q=return policy | 30-day refund text; generator=extractive |
| Browser RAG ask | http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy |
| Qdrant UI | http://localhost:6333/dashboard |

Corpus: 8 curated KB docs + 120 Gold product docs.

---

## All UIs

| Service | URL | Credentials |
| --- | --- | --- |
| MinIO console | http://localhost:9001 | minioadmin / minioadmin |
| Airflow | http://localhost:8080 | admin / admin |
| Spark UI | http://localhost:4040 | — |
| Data API (Swagger) | http://localhost:8000/docs | — |
| Dashboard | http://localhost:8501 | — |
| RAG ask (browser) | http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy | — |
| Qdrant | http://localhost:6333/dashboard | — |
| PostgreSQL | localhost:5432 | platform / platform_pass (schema: ecommerce) |

---

## Issues found and fixed during this verification

1. **RUNBOOK Phase 1 verify** used `\dt` on `public` schema — tables are in `ecommerce`.
   Fixed verify commands in RUNBOOK.
2. **RUNBOOK Phase 2** referenced wrong raw folder names (`postgres/` vs `postgres_ecommerce/`).
   Fixed.
3. **RUNBOOK Phase 3** referenced wrong DAG name (`extract_raw_daily` vs `raw_ingestion`).
   Fixed.
4. **RUNBOOK Phase 1 doc link** pointed to wrong filename. Fixed to `phase-01-postgresql-sample-data.md`.
5. **Postgres source was empty** at start of verification — re-seeded with `python -m data_platform.sources.seed`.
   Downstream lakehouse data was unaffected (built from earlier snapshots).
6. **Added integration tests** for `/ai/search`, `/ai/ask`, `/clickstream/recent` endpoints.

---

## How to re-run this verification

```bash
# Quick automated check
pytest -q                    # 61+ passed, 1 skipped
docker exec dp_dbt dbt test  # 18/18 PASS

# Manual spot checks (see RUNBOOK.md for full steps)
curl -s http://localhost:8000/health
open "http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy"
curl -s "http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy"
curl -s -o /dev/null -w "%{http_code}" http://localhost:8501/_stcore/health
```

Full recreation guide: [RUNBOOK.md](RUNBOOK.md)
