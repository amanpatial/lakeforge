# airflow/

Apache Airflow orchestrates the platform's batch pipelines. **Active since Phase 3.**

## Layout

- `dags/` — DAG definitions.
  - `raw_ingestion_dag.py` — Extract → Store Raw: one task per Postgres table
    (parallel) plus a files task, on a `@daily` schedule with retries.

The Airflow **image** and **services** are defined outside this folder:

- `docker/airflow.Dockerfile` + `docker/airflow-requirements.txt` — custom image.
- `docker/airflow.yml` — compose overlay (metadata DB, init, webserver, scheduler).

## Run it

```bash
./scripts/dev-setup.sh airflow      # build image + start Airflow and core services
# UI: http://localhost:8080  (admin / admin)
```

Useful CLI checks:

```bash
docker exec dp_airflow_scheduler airflow dags list
docker exec dp_airflow_scheduler airflow dags list-import-errors
docker exec dp_airflow_scheduler airflow dags test raw_ingestion 2025-06-15
```

## Design notes

- DAGs are **thin**: all logic lives in `data_platform.ingestion` (tested without
  Airflow). DAGs only wire tasks, schedule, and retries.
- Inside Docker, the DAG reaches `postgres` and `minio` by **service name**
  (configured via env vars in `docker/airflow.yml`), not `localhost`.
- Executor: **LocalExecutor** (real parallelism, single node, no Celery/Redis).

See [docs/phase-03-airflow-orchestration.md](../docs/phase-03-airflow-orchestration.md)
for the full lesson and [architecture/phase-03-diagram.md](../architecture/phase-03-diagram.md).
