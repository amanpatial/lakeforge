# api/

**Activates in Phase 8.**

FastAPI serving layer exposing the Gold data as products: analytics endpoints
(metrics, aggregations) and a search API. In Phase 10 it also hosts the RAG
endpoint.

Planned contents:

- `main.py` — FastAPI app
- `routers/` — analytics, search, health
- `services/` — query logic over Gold tables
- `tests/` — API tests

Empty in Phase 0.
