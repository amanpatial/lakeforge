# Phase 9 — Analytics Dashboard

---

## 1. Concept

Gold marts + an API are great for machines; humans want **charts**. Phase 9 adds a
**Streamlit** dashboard that turns the Data API's JSON into KPIs and interactive
visualizations — the "last mile" that makes the platform useful to business users.

```
Iceberg (Gold + Bronze) ──▶ FastAPI (Phase 8) ──▶ Streamlit dashboard (charts) ──▶ browser :8501
```

The dashboard holds **no query logic** — it only calls the API. That separation is
the point: the serving layer owns data access; the UI owns presentation.

---

## 2. Why enterprises use it

- **Self-service analytics.** Non-technical users explore metrics without SQL.
- **Decision support.** KPIs (revenue, units, conversion) surface trends fast.
- **A stable contract.** Because the dashboard consumes the API, the lake can
  change underneath without breaking the UI.
- **Fast iteration.** Streamlit lets a data engineer ship a useful UI in a single
  Python file — no front-end stack required.

---

## 3. Why these technologies were chosen

- **Streamlit** — pure-Python data apps: charts, tables, KPIs with almost no
  boilerplate. Ideal when the author is a data engineer, not a front-end dev.
- **Plotly** — interactive charts (hover, zoom, funnel), rendered client-side.
- **Consuming the API (not the lake)** — demonstrates the intended layering and
  keeps the dashboard image tiny (no PyIceberg/Spark).

---

## 4. Alternative technologies

| We chose | Alternatives | Why not (here) |
| --- | --- | --- |
| Streamlit | Apache Superset, Metabase, Grafana | Superset/Metabase are full BI servers (great for many dashboards + governance) but heavy and need a SQL connection to Iceberg (Trino/Thrift). Grafana shines for time-series/metrics. Streamlit is the lightest way to get a cohesive, code-owned UI that consumes our API. |
| Consume the API | Query Iceberg directly in the UI | Would duplicate query logic and bloat the image; the API already encapsulates it. |
| Plotly | Altair, matplotlib, st native charts | Plotly gives interactive funnels/bars with minimal code. |

---

## 5. Tradeoffs

- **Streamlit reruns top-to-bottom per interaction.** Simple mental model, but not
  a general-purpose SPA. We cache API calls (`st.cache_data(ttl=30)`) to keep it
  responsive.
- **Not a governed BI platform.** No row-level security, alerting, or a semantic
  layer. For enterprise governance you'd add Superset/Metabase or a metrics layer.
- **Coupled to API availability.** If the API is down, the dashboard shows an error
  (by design) rather than stale data.

---

## 6. Folder walkthrough

```
src/data_platform/dashboard/
└── app.py            # Streamlit app: KPIs + charts, all fed by the API

docker/
├── dashboard.Dockerfile   # slim python + streamlit + plotly
└── dashboard.yml          # overlay: the `dashboard` service (depends on api)
```

Panels:

- **KPI row** — total revenue, units sold, clickstream events, purchases.
- **Revenue by category** — bar chart (`/analytics/revenue-by-category`).
- **Top products** — horizontal bar (`/analytics/top-products`).
- **Clickstream funnel** — funnel chart (`/analytics/funnel`).
- **Recent events** — table (`/clickstream/recent`).

---

## 7. Implementation

```bash
# Start core + API + dashboard (build Gold/Bronze first via Phases 6–7):
./scripts/dev-setup.sh dashboard

open http://localhost:8501      # the dashboard
open http://localhost:8000/docs # the API it consumes
```

Design points:

- **`API_BASE_URL`** env var points the app at the API (`http://api:8000` in the
  compose network; `http://localhost:8000` if run on the host).
- **`api_get()`** wraps `requests.get` with a short cache so repeated widget
  interactions don't hammer the API.
- **Graceful degradation** — a connectivity guard shows a clear message if the API
  or Gold tables aren't ready yet.

---

## 8. Testing / verification

The dashboard is visual, so verification is:

- Container up; `GET /_stcore/health` → **HTTP 200**.
- From the container, `GET $API_BASE_URL/health` → `tables_reachable: true`.
- No exceptions in `docker logs dp_dashboard`.
- The API endpoints it consumes are covered by the Phase 8 tests
  (**57 passed, 1 skipped**).

Open `http://localhost:8501` to see KPIs, the revenue/top-product bars, the funnel,
and the live recent-events table.

---

## 9. Common mistakes

- **Putting query logic in the UI.** Keep it in the API; the dashboard should only
  fetch + render.
- **No caching.** Uncached calls make Streamlit feel sluggish and overload the API.
- **Hardcoding the API URL.** Use an env var so the same image works in compose and
  on the host.
- **Blocking render on a slow/missing dependency.** Guard connectivity and fail
  friendly instead of throwing a stack trace at the user.

---

## 10. Next step

**Phase 10 — AI: embeddings, Qdrant, RAG.** Turn curated data into a knowledge base:
embed documents, index them in a vector database, and answer natural-language
questions with retrieval-augmented generation — served through the same API.
