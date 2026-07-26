# Phase 8 — Architecture

Phase 8 adds a **FastAPI** serving layer that reads the Iceberg lakehouse directly
with **PyIceberg + DuckDB** — no Spark at query time.

## Services + flow

```mermaid
flowchart LR
    client["client / browser\n(curl, Swagger UI, apps)"]

    subgraph project [Docker Compose project: data-platform / network: platform]
        subgraph apistack [api overlay - docker/api.yml]
            api["api (FastAPI + uvicorn)\nPyIceberg + DuckDB\n:8000"]
        end
        subgraph core [Core]
            pg[("postgres\niceberg catalog")]
            minio[("minio\ngold.* + bronze.* files")]
        end
    end

    client -->|HTTP / JSON| api
    api -->|"load_table (catalog lookup)"| pg
    api -->|"scan Parquet (pushdown) -> Arrow"| minio
```

## Request lifecycle (analytics endpoint)

```mermaid
flowchart TB
    req["GET /analytics/revenue-by-category"] --> scan1["PyIceberg scan\ngold.fct_order_items\n(cols: product_id, quantity, line_total)"]
    req --> scan2["PyIceberg scan\ngold.dim_products\n(cols: product_id, category)"]
    scan1 --> arrow[(Arrow tables)]
    scan2 --> arrow
    arrow --> duck["DuckDB SQL\nJOIN + GROUP BY category"]
    duck --> pyd["Pydantic CategoryRevenue[]"]
    pyd --> resp["JSON response"]
```

## Why no Spark at query time

```mermaid
flowchart LR
    subgraph write [Write path - Phases 4-7]
        spark["Spark / dbt"] -->|commit| cat[(JDBC catalog)]
        spark -->|Parquet + metadata| lake[(MinIO)]
    end
    subgraph read [Read path - Phase 8]
        api2["FastAPI + PyIceberg"] -->|read pointer| cat
        api2 -->|read files| lake
    end
    note["Same catalog + files, different engine.\nServing reads don't need the JVM."]
```

## Verified

- `/health` → `tables_reachable: true` (PyIceberg reads Spark-written Iceberg).
- Catalog lookups (`/products`, `/customers/{id}`, `/orders/{id}`) + `404` path.
- Analytics match Spark exactly (`revenue-by-category`, `top-products`).
- `/analytics/funnel` + `/clickstream/recent` read the streaming Bronze table.
- 10 endpoints auto-documented at `/docs`; suite **57 passed, 1 skipped**.
