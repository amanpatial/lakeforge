# Phase 3 — Apache Airflow Orchestration

---

## 1. Concept

In Phase 2 we ran extraction by hand (`python -m data_platform.ingestion.extract_raw`).
Phase 3 hands that job to an **orchestrator**: Apache Airflow runs the
Extract → Store Raw pipeline on a **schedule**, with **retries**, **dependencies**,
and a **UI** for observability.

We express the pipeline as a **DAG** (Directed Acyclic Graph) of tasks:

```
start -> [ extract_postgres: extract_customers | extract_products |
                             extract_orders   | extract_order_items ]  -> end
         [ land_files                                                ]
```

Each Postgres table is its own task (parallel, individually retryable); files are
a second parallel branch.

---

## 2. Why enterprises use it

Real pipelines are not run by hand. Orchestration provides:

- **Scheduling** — run daily/hourly without a human.
- **Dependencies** — task B runs only after task A succeeds; the DAG encodes this.
- **Retries & alerting** — transient failures (a flaky source, a network blip)
  are retried automatically; persistent failures alert someone.
- **Observability** — a UI showing every run, task duration, logs, and history.
- **Backfills** — re-run past dates to reprocess history.
- **Idempotency via logical dates** — each run targets a specific data interval,
  so re-running a date is safe and deterministic.

Without orchestration you have scripts and cron; with it you have an operable,
auditable data platform.

---

## 3. Why these technologies were chosen

- **Apache Airflow** — the de facto open-source orchestrator: mature, huge
  operator ecosystem, Python-native DAGs, strong UI, backfills, and a large
  hiring pool. Enterprises standardize on it.
- **LocalExecutor** — runs tasks as subprocesses of the scheduler. Real
  parallelism with zero extra infrastructure (no Celery/Redis). Perfect for a
  single-node lab, and a genuine Airflow executor (not a toy).
- **Dedicated metadata Postgres** — Airflow stores its state (runs, task
  instances) in its own database, isolated from our source `postgres`.
- **Custom Airflow image** — dependencies baked in for reproducibility.

---

## 4. Alternative technologies

| We chose | Alternatives | Why not (here) |
| --- | --- | --- |
| Airflow | Dagster, Prefect, Mage, cron, Argo Workflows | All valid; Airflow is the most widely used and most transferable skill. Dagster/Prefect are excellent modern options but Airflow is the enterprise default. |
| LocalExecutor | CeleryExecutor, KubernetesExecutor | Celery/K8s add brokers/clusters — unnecessary complexity for local learning. |
| Dedicated metadata DB | Reuse source Postgres, SQLite | SQLite can't do parallelism; reusing the source DB violates separation of concerns. |
| Custom image | `_PIP_ADDITIONAL_REQUIREMENTS` | Runtime pip installs are slow and non-reproducible; a baked image is the production pattern. |

---

## 5. Tradeoffs

- **Airflow is heavy.** Scheduler + webserver + metadata DB is a lot to run for a
  simple job. That weight buys you scheduling, retries, and observability that
  hand-run scripts lack.
- **LocalExecutor doesn't scale out.** It's single-node. Fine for a lab; real
  scale uses Celery/Kubernetes executors — but the DAGs are identical, so the
  lesson transfers.
- **SQLAlchemy version pin.** Airflow 2.x ships SQLAlchemy 1.4. Our code uses the
  2.0-style API with `future=True`, which 1.4 supports — so we reuse Airflow's
  SQLAlchemy rather than forcing an incompatible upgrade. We also avoid
  `pip install`-ing our package into the image (its pin would upgrade
  SQLAlchemy); instead we mount `src/` and set `PYTHONPATH`.

---

## 6. Folder walkthrough

```
airflow/
└── dags/
    └── raw_ingestion_dag.py     # the DAG: thin orchestration over tested code

docker/
├── airflow.Dockerfile          # custom image = airflow + our extra libs
├── airflow-requirements.txt    # boto3, faker, fpdf2, pydantic(-settings)...
└── airflow.yml                 # compose overlay: metadata db, init, web, scheduler

src/data_platform/ingestion/
└── extract_raw.py              # now exposes extract_one_table + generate_and_land_files

scripts/dev-setup.sh            # new `airflow` command builds + starts the overlay
tests/test_dag_integrity.py     # guarded DAG-parse test (skips if airflow absent)
```

---

## 7. Implementation

Bring it up:

```bash
./scripts/dev-setup.sh airflow      # builds the image, starts everything
# Airflow UI: http://localhost:8080  (admin / admin)
```

Key design points in `raw_ingestion_dag.py`:

- **The DAG is thin.** All real logic stays in `data_platform.ingestion` (unit +
  integration tested without Airflow). The DAG only wires tasks, schedule, and
  retries. Never bury heavy logic in a DAG file.
- **One task per table** via a `TaskGroup`, so tables extract in parallel and a
  single table can be retried in isolation.
- **Partition date from the data interval** — tasks derive `ingest_date` from
  `data_interval_start`, not "now", making runs idempotent and backfillable.
- **Connections by service name** — inside Docker, the DAG reaches `postgres` and
  `minio` by their compose service names (set via env vars that our
  `data_platform.config` reads), not `localhost`.

The DAG reuses `extract_one_table(...)` and `generate_and_land_files(...)` — the
same code the CLI and tests exercise.

---

## 8. Testing

Two complementary checks:

1. **DAG integrity test** (`tests/test_dag_integrity.py`) — parses the DAG folder
   and asserts no import errors, expected tasks, and retries configured. It is
   guarded by `importorskip("airflow")`, so it runs where Airflow is installed
   and is skipped in the lean local venv.
2. **Airflow CLI verification** (run during bring-up):

```bash
docker exec dp_airflow_scheduler airflow dags list-import-errors   # must be empty
docker exec dp_airflow_scheduler airflow dags test raw_ingestion 2025-06-15
```

The `dags test` run executed all tasks to SUCCESS and landed objects under
`ingest_date=2025-06-14` (the data interval start for the 2025-06-15 run).

The rest of the suite (35 tests) validates the underlying logic and still passes.

---

## 9. Common mistakes

- **Heavy logic inside DAG files.** DAGs should orchestrate, not implement.
  Untestable, slow-to-parse DAGs are a common anti-pattern.
- **Using `localhost` inside containers.** Airflow reaches other services by
  compose service name on the shared network, not `localhost`.
- **Confusing logical date with wall-clock.** `@daily` run "for" 2025-06-15
  processes the interval starting 2025-06-14. Keying partitions off the data
  interval (not `datetime.now`) is what makes backfills correct.
- **Airflow metadata in a source DB.** Keep Airflow's state in its own database.
- **Runtime pip installs.** `_PIP_ADDITIONAL_REQUIREMENTS` is convenient but
  non-reproducible; bake a versioned image instead.
- **Ignoring retries.** Real sources fail transiently; configure `retries`.

---

## 10. Next step

**Phase 4 — Apache Spark.** So far we copy source data as-is. Spark introduces
**distributed processing**: read the raw JSONL/files from MinIO, transform and
type them, apply partitioning and optimization, and write the **Bronze** layer —
the first refined tier of the medallion architecture.
