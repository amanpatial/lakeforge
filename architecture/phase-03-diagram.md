# Phase 3 — Architecture

Phase 3 adds **Apache Airflow** to orchestrate the Extract → Store Raw pipeline.
The extraction logic is unchanged; Airflow schedules and runs it.

## Services (Docker Compose)

```mermaid
flowchart TB
    subgraph project [Docker Compose project: data-platform / network: platform]
        subgraph core [Core - root compose]
            pg[("postgres\n(source: ecommerce)")]
            minio[("minio\n(raw bucket)")]
        end
        subgraph af [Airflow - docker/airflow.yml overlay]
            afdb[("airflow-postgres\n(metadata DB)")]
            init["airflow-init\n(db migrate + create user)"]
            web["airflow-webserver\n:8080"]
            sched["airflow-scheduler\n(LocalExecutor)"]
        end
    end

    init --> afdb
    web --> afdb
    sched --> afdb
    sched -->|"runs tasks"| dag
    dag["raw_ingestion DAG"] -->|"read"| pg
    dag -->|"write raw"| minio
```

## DAG: raw_ingestion

```mermaid
flowchart LR
    start((start)) --> eg
    subgraph eg [extract_postgres TaskGroup]
        c[extract_customers]
        p[extract_products]
        o[extract_orders]
        oi[extract_order_items]
    end
    start --> lf[land_files]
    eg --> done((end))
    lf --> done
```

- **Schedule:** `@daily`, `catchup=False`.
- **Retries:** 2, 1-minute delay (resilience to transient failures).
- **Partition date:** derived from `data_interval_start` (idempotent/backfillable).
- **Executor:** LocalExecutor (parallel tasks, single node).

## How the DAG reaches services

Inside the shared `platform` network, the DAG's `data_platform.config` is pointed
at service names via environment variables:

| Setting | Local (host) | Inside Airflow container |
| --- | --- | --- |
| `POSTGRES_HOST` | `localhost` | `postgres` |
| `MINIO_ENDPOINT` | `localhost:9000` | `minio:9000` |

## Verified

- `airflow dags list-import-errors` → none.
- `airflow dags test raw_ingestion 2025-06-15` → all tasks SUCCESS; objects landed
  under `ingest_date=2025-06-14`.
