"""Unit tests for the typed configuration layer.

These are FAST and require no running services - they prove the config object
computes connection strings and bucket lists correctly.
"""

from __future__ import annotations

import pytest

from data_platform.config import Settings

pytestmark = pytest.mark.unit


def test_postgres_dsn_is_well_formed() -> None:
    s = Settings(
        postgres_user="u",
        postgres_password="p",
        postgres_host="db",
        postgres_port=5432,
        postgres_db="mydb",
    )
    assert s.postgres_dsn == "postgresql+psycopg2://u:p@db:5432/mydb"


def test_minio_url_has_http_scheme() -> None:
    s = Settings(minio_endpoint="localhost:9000")
    assert s.minio_url == "http://localhost:9000"


def test_all_buckets_covers_every_medallion_layer() -> None:
    s = Settings()
    assert s.all_buckets == ["raw", "bronze", "silver", "gold", "warehouse"]
