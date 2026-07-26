# airflow/

**Activates in Phase 3.**

Apache Airflow orchestrates batch ETL: extracting from source systems
(PostgreSQL, REST APIs, files) and landing raw data in MinIO, on a schedule with
retries and observability.

Planned contents:

- `dags/` — DAG definitions (one per pipeline)
- `plugins/` — custom operators/hooks
- `Dockerfile` / compose overlay — Airflow services (webserver, scheduler)

Empty in Phase 0.
