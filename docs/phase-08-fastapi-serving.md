# Phase 8 — FastAPI: the Serving Layer

---

## 1. Concept

We've built a lakehouse: raw → Bronze → Silver → Gold, plus a streaming Bronze
table. But applications don't query a data lake directly — they need a stable,
fast, documented **API**.

Phase 8 adds a **FastAPI** service that exposes the curated data as REST endpoints:
product/customer/order lookups, analytics aggregations, and recent streaming
events. Crucially, it reads the Iceberg tables **directly with PyIceberg + DuckDB**
— **no Spark at query time** — so the serving path is light and decoupled.

```
Iceberg (gold.*, bronze.*)  ──PyIceberg scan (pushdown)──▶  Arrow  ──DuckDB SQL──▶  FastAPI (JSON)
   in MinIO + JDBC catalog                                                             /docs (Swagger)
```

---

## 2. Why enterprises use it

- **Contract + decoupling.** The API is a stable contract. Consumers depend on it,
  not on table layouts, so the lake can evolve underneath.
- **Access control + shaping.** One place to enforce auth, rate limits, pagination,
  and to shape/curate what leaves the platform.
- **Right engine for the job.** Spark/Iceberg are batch/analytics engines, not
  low-latency serving engines. A thin API reading files directly serves point
  lookups and small aggregations quickly.
- **Self-documenting.** FastAPI generates OpenAPI + Swagger UI from type hints, so
  the API is explorable and client SDKs can be generated.
- **The gateway for AI.** Phase 10's RAG endpoint lives here too — the API is how
  apps (and LLMs) reach curated data.

---

## 3. Why these technologies were chosen

- **FastAPI** — modern async Python framework; Pydantic-typed request/response
  models give validation, JSON serialization, and OpenAPI docs for free.
- **PyIceberg** — reads the SAME JDBC catalog Spark writes and the SAME data files
  in MinIO, from pure Python. No Spark/JVM in the API image, and predicate/column
  **pushdown** means scans read only the files/columns needed.
- **DuckDB (in-process)** — an embedded analytical engine. We scan Iceberg to Arrow
  with PyIceberg, then run SQL joins/aggregations over Arrow in DuckDB — fast and
  zero-copy at lab scale.
- **Uvicorn** — the ASGI server that runs FastAPI.

---

## 4. Alternative technologies

| We chose | Alternatives | Why not (here) |
| --- | --- | --- |
| PyIceberg + DuckDB (no Spark) | Query via Spark Thrift, Trino | Spark/Trino are heavier and add a network hop + engine to keep up. For serving small results, reading files directly is simpler and faster. Trino is the right call at larger scale/concurrency. |
| FastAPI | Flask, Django REST, gRPC | FastAPI's typing + async + auto-docs fit a modern data API best. gRPC is great internally but less browsable. |
| Serve from Iceberg directly | Copy Gold into Postgres/Redis for serving | A serving store is a valid pattern (and faster for high QPS), but adds a sync step. We keep one source of truth and read it directly. |

---

## 5. Tradeoffs

- **In-process aggregation loads data into memory.** We pull a table (or projected
  columns) to Arrow, then aggregate. Fine at lab scale; for big tables you'd push
  down more (Trino/Spark) or pre-aggregate in Gold.
- **No caching yet.** Every request re-scans. Real deployments add caching (Redis)
  or a materialized serving store for hot endpoints.
- **PyIceberg vs Spark parity.** PyIceberg is excellent for reads/pushdown; some
  advanced features still lag Spark. For serving reads that's a non-issue.
- **Freshness = last commit.** The API sees whatever snapshot the catalog points
  at. Streaming Bronze updates appear as new snapshots commit.

---

## 6. Folder walkthrough

```
src/data_platform/api/
├── catalog.py     # PyIceberg catalog + scan-to-Arrow + DuckDB query helpers
├── schemas.py     # Pydantic response models (validation + OpenAPI)
└── main.py        # FastAPI app: meta, catalog, analytics, streaming endpoints

docker/
├── api.Dockerfile # slim python image: pip install -e ".[api]"
└── api.yml        # overlay: the `api` service (needs only postgres + minio)
```

Endpoints:

| Method | Path | Reads | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | gold.dim_products | catalog reachability |
| GET | `/products`, `/products/{id}` | gold.dim_products | catalog lookup (+ category filter) |
| GET | `/customers/{id}` | gold.dim_customers | customer lookup |
| GET | `/orders/{id}` | gold.fct_orders | order lookup |
| GET | `/analytics/revenue-by-category` | fct_order_items ⋈ dim_products | revenue + units by category |
| GET | `/analytics/top-products` | fct_order_items ⋈ dim_products | top products by revenue |
| GET | `/analytics/funnel` | bronze.clickstream_events | event-type funnel |
| GET | `/clickstream/recent` | bronze.clickstream_events | latest events |

---

## 7. Implementation

```bash
# Start core + the API (build the Gold/Bronze tables first via Phases 6 & 7):
./scripts/dev-setup.sh api

curl http://localhost:8000/health
curl "http://localhost:8000/analytics/revenue-by-category"
open http://localhost:8000/docs        # interactive Swagger UI
```

Design points:

- **`catalog.get_catalog()`** builds a PyIceberg `SqlCatalog` from `Settings`
  (same `iceberg` DB, same MinIO), cached for the process. It interoperates with
  Spark-created tables (PyIceberg maps the `s3a://` scheme to S3 automatically).
- **`load_arrow(identifier, columns=, row_filter=, limit=)`** scans a table with
  column + predicate pushdown into an Arrow table.
- **`query(sql, {name: arrow})`** registers Arrow tables in DuckDB and runs SQL
  (joins/group-bys) — the analytics endpoints use this.
- **Typed responses** (`schemas.py`) drive validation and the OpenAPI docs.

---

## 8. Testing

**Unit** (`test_api_query.py`, no network): the DuckDB-over-Arrow helper — group-by
and join correctness over a synthetic Arrow table.

**Integration** (`test_api.py`, HTTP): hits the running API and asserts `/health`,
analytics rows, `top-products` limit, and product lookup + 404. It **skips** (not
fails) if the API isn't running, so the default suite stays green.

**Observed end-to-end** (via curl):

- `/health` → `tables_reachable: true` (PyIceberg read Spark's Iceberg tables).
- `/analytics/revenue-by-category` → matches Spark exactly (Sports 1,077,170.75…).
- `/analytics/funnel` → matches the streamed Bronze counts (page_view 970 …).
- `/products/999999` → **404**.

Full suite: **57 passed, 1 skipped**; `ruff` clean.

---

## 9. Common mistakes

- **Serving from a batch engine.** Pointing a high-QPS API at Spark/Thrift adds
  latency and a fragile dependency. Read files directly or use a serving store.
- **Scheme mismatch (`s3a` vs `s3`).** Spark writes `s3a://` paths; readers must
  handle it. PyIceberg maps `s3a`→`s3`, but naive Parquet readers won't.
- **No pagination / unbounded scans.** Always cap results (`limit`) and project
  only needed columns, or a big table will blow up memory.
- **Leaking internals.** Return typed, curated schemas — not raw table rows with
  audit columns — so the API contract is stable.
- **Reading uncommitted data.** The API sees the current snapshot; don't assume
  in-flight writes are visible until the catalog commit lands.

---

## 10. Next step

**Phase 9 — Analytics dashboards.** Put a visualization layer on top of these Gold
marts (via the API or direct Iceberg reads) so business users get charts, not JSON.
