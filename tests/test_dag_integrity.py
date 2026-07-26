"""DAG integrity test for the Airflow orchestration layer.

This is guarded with `importorskip`: Airflow is a heavy dependency that we do
NOT install in the local dev venv (it runs inside its own Docker image). So:
  * Locally, this test is SKIPPED (airflow not importable).
  * In an environment where airflow IS installed (e.g. CI running inside the
    Airflow image), it parses the DAG folder and asserts no import errors and a
    well-formed `raw_ingestion` DAG.

Real, always-on verification of DAG parsing also happens via the Airflow CLI:
    docker exec dp_airflow_scheduler airflow dags list-import-errors
which must report no errors (checked during Phase 3 bring-up).
"""

from __future__ import annotations

import os

import pytest

# Guard on `airflow.models` (not just `airflow`): the repo's local ./airflow
# folder is itself importable as a namespace package, so `import airflow` can
# succeed even when Airflow isn't installed. Importing a real submodule only
# succeeds when the actual Airflow distribution is present.
pytest.importorskip("airflow.models")  # skip entire module if airflow absent

from airflow.models import DagBag  # noqa: E402  (import after skip guard)

DAGS_FOLDER = os.path.join(os.path.dirname(__file__), "..", "airflow", "dags")


@pytest.fixture(scope="module")
def dagbag() -> DagBag:
    return DagBag(dag_folder=DAGS_FOLDER, include_examples=False)


def test_no_import_errors(dagbag) -> None:
    assert dagbag.import_errors == {}, f"DAG import errors: {dagbag.import_errors}"


def test_raw_ingestion_dag_registered(dagbag) -> None:
    dag = dagbag.get_dag("raw_ingestion")
    assert dag is not None
    # start, end, land_files + one task per source table.
    task_ids = set(dag.task_ids)
    assert {"start", "end", "land_files"}.issubset(task_ids)
    assert any(t.startswith("extract_postgres.extract_") for t in task_ids)


def test_dag_has_retries_configured(dagbag) -> None:
    dag = dagbag.get_dag("raw_ingestion")
    assert dag.default_args.get("retries", 0) >= 1
