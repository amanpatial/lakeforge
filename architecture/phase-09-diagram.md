# Phase 9 — Architecture

Phase 9 adds a **Streamlit** dashboard that consumes the Phase 8 API and renders
KPIs + charts in the browser.

## Services + flow

```mermaid
flowchart LR
    browser["browser\n:8501"]

    subgraph project [Docker Compose project: data-platform / network: platform]
        subgraph dashstack [dashboard overlay - docker/dashboard.yml]
            dash["dashboard\n(Streamlit + Plotly)\n:8501"]
        end
        subgraph apistack [api overlay]
            api["api (FastAPI)\n:8000"]
        end
        subgraph core [Core]
            pg[("postgres\niceberg catalog")]
            minio[("minio\ngold + bronze")]
        end
    end

    browser --> dash
    dash -->|"HTTP GET /analytics/*, /clickstream/*"| api
    api -->|"PyIceberg + DuckDB"| pg
    api --> minio
```

## Layering (each tier has one job)

```mermaid
flowchart TB
    lake[(Iceberg lakehouse\nGold + Bronze)] --> api["API\n(query + shape)"]
    api --> dash["Dashboard\n(presentation only)"]
    dash --> user["Business user\n(charts, KPIs)"]
    note["The dashboard has NO query logic;\nit depends only on the API contract."]
```

## Dashboard panels → API endpoints

```mermaid
flowchart LR
    k["KPI row"] --> a1["/analytics/revenue-by-category\n/analytics/funnel"]
    r["Revenue by category (bar)"] --> a1b["/analytics/revenue-by-category"]
    t["Top products (bar)"] --> a2["/analytics/top-products"]
    f["Funnel (funnel chart)"] --> a3["/analytics/funnel"]
    e["Recent events (table)"] --> a4["/clickstream/recent"]
```

## Verified

- `dp_dashboard` up; `/_stcore/health` → HTTP 200.
- Reaches the API (`/health` → `tables_reachable: true`) from inside the network.
- No errors in logs; underlying endpoints covered by Phase 8 tests.
- Browsable at `http://localhost:8501`.
