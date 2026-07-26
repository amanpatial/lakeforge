# api/

**Active since Phase 8.**

FastAPI serving layer over the Iceberg lakehouse. It reads the **Gold** marts and
the streaming **Bronze** table directly with **PyIceberg + DuckDB** — no Spark at
query time — and exposes them as a documented REST API.

## Where the code lives

The app lives in the shared package (so it's importable + testable); this folder
is the service's home in the repo layout.

- **App** — `src/data_platform/api/main.py` (FastAPI endpoints).
- **Query layer** — `src/data_platform/api/catalog.py` (PyIceberg scan → Arrow →
  DuckDB SQL).
- **Response models** — `src/data_platform/api/schemas.py` (Pydantic).
- **Image / service** — `docker/api.Dockerfile`, `docker/api.yml`.

## Run

```bash
# Start core + the API (build Gold via Phase 6 and stream Bronze via Phase 7 first):
./scripts/dev-setup.sh api

curl http://localhost:8000/health
curl "http://localhost:8000/analytics/revenue-by-category"
open http://localhost:8000/docs        # interactive Swagger UI
```

## Endpoints

| Path | Purpose |
| --- | --- |
| `GET /health` | catalog reachability |
| `GET /products`, `/products/{id}` | product lookup (+ `?category=`) |
| `GET /customers/{id}` | customer lookup |
| `GET /orders/{id}` | order lookup |
| `GET /analytics/revenue-by-category` | revenue + units by category |
| `GET /analytics/top-products?limit=` | top products by revenue |
| `GET /analytics/funnel` | clickstream event-type funnel |
| `GET /clickstream/recent?limit=` | latest streaming events |
| `POST /ai/index` | (re)build vector index (Phase 10) |
| `GET /ai/search?q=` | semantic search over knowledge base |
| `GET /ai/ask?q=` | RAG answer (try in browser: http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy) |

## Key idea

Same catalog + same files as Spark/dbt, **different engine**: the serving path uses
PyIceberg (catalog + pushdown scan) and DuckDB (in-process SQL), so it's light and
doesn't depend on Spark/Thrift being up.

See [`docs/phase-08-fastapi-serving.md`](../docs/phase-08-fastapi-serving.md) and
[`architecture/phase-08-diagram.md`](../architecture/phase-08-diagram.md).
