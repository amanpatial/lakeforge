"""raw_ingestion DAG (Phase 3): orchestrate Extract -> Store Raw.

WHY this DAG is thin:
  * All the real logic lives in `data_platform.ingestion` and is unit/integration
    tested WITHOUT Airflow. The DAG only wires tasks, dependencies, schedule, and
    retries. This keeps business logic testable and the orchestration layer swap-
    pable. (Never bury heavy logic inside a DAG file.)

DAG shape:
      start ->  [ extract_postgres (one task per table, in parallel) ]  -> end
                [ land_files                                          ]

Each Postgres table is its own task so the orchestrator can run them in parallel,
retry a single failed table, and show per-table status in the UI.
"""

from __future__ import annotations

from datetime import date, timedelta

import pendulum
from airflow.models.dag import DAG
from airflow.operators.empty import EmptyOperator
from airflow.operators.python import PythonOperator
from airflow.utils.task_group import TaskGroup

from data_platform.ingestion.extract_raw import (
    TABLE_NAMES,
    extract_one_table,
    generate_and_land_files,
)


def _ingest_date(context: dict) -> date:
    """Derive the partition date from the run's logical data interval.

    Using the data interval (not "now") makes runs idempotent and backfillable:
    re-running 2025-01-05 always writes to ingest_date=2025-01-05.
    """
    return context["data_interval_start"].date()


def _extract_table(table_name: str, **context) -> str:
    key = extract_one_table(table_name, _ingest_date(context))
    print(f"[raw_ingestion] landed table '{table_name}' -> {key}")
    return key


def _land_files(**context) -> dict:
    # Write generated files to a scratch dir inside the container (src is read-only).
    keys = generate_and_land_files(_ingest_date(context), output_dir="/tmp/dp_generated")
    print(f"[raw_ingestion] landed files -> {keys}")
    return keys


default_args = {
    "owner": "data-platform",
    # Retries + delay make ingestion resilient to transient source/network blips.
    "retries": 2,
    "retry_delay": timedelta(minutes=1),
}

with DAG(
    dag_id="raw_ingestion",
    description="Extract sources and land them immutably in the MinIO raw zone.",
    schedule="@daily",
    start_date=pendulum.datetime(2025, 1, 1, tz="UTC"),
    catchup=False,
    default_args=default_args,
    tags=["phase-3", "ingestion", "medallion:raw"],
) as dag:
    start = EmptyOperator(task_id="start")
    end = EmptyOperator(task_id="end")

    with TaskGroup(group_id="extract_postgres") as extract_postgres:
        for _name in TABLE_NAMES:
            PythonOperator(
                task_id=f"extract_{_name}",
                python_callable=_extract_table,
                op_kwargs={"table_name": _name},
            )

    land_files_task = PythonOperator(task_id="land_files", python_callable=_land_files)

    start >> [extract_postgres, land_files_task] >> end
