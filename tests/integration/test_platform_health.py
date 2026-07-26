"""Integration health checks for the Phase 0 platform foundation.

These tests require the Docker Compose stack to be running:
    ./scripts/dev-setup.sh up

They prove that our Python code (the same code pipelines will use) can:
  1. Connect to PostgreSQL and run a query.
  2. Connect to MinIO and see the medallion buckets.

Run only these with:  pytest -m integration
Skip them with:        pytest -m "not integration"
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from data_platform.connections import get_postgres_engine, get_s3_client

pytestmark = pytest.mark.integration


def test_postgres_accepts_connections(settings) -> None:
    """A trivial SELECT proves the DB is reachable and authenticated."""
    engine = get_postgres_engine(settings)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar_one()
    assert result == 1


def test_postgres_reports_expected_database(settings) -> None:
    """Confirms we are connected to the database we configured, not a default."""
    engine = get_postgres_engine(settings)
    with engine.connect() as conn:
        current_db = conn.execute(text("SELECT current_database()")).scalar_one()
    assert current_db == settings.postgres_db


def test_minio_is_reachable(settings) -> None:
    """list_buckets is the S3 equivalent of a ping - it needs valid creds."""
    client = get_s3_client(settings)
    response = client.list_buckets()
    assert "Buckets" in response


def test_all_medallion_buckets_exist(settings) -> None:
    """The createbuckets init container must have provisioned every layer."""
    client = get_s3_client(settings)
    existing = {b["Name"] for b in client.list_buckets()["Buckets"]}
    for bucket in settings.all_buckets:
        assert bucket in existing, f"Missing bucket: {bucket}. Did createbuckets run?"
