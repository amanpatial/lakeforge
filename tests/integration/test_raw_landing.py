"""Integration tests for Phase 2 raw landing (requires the Docker stack).

Verifies that:
  * The ObjectStore round-trips bytes against MinIO.
  * The full extract lands DB tables (as JSONL) and files into the raw bucket.
  * Landed JSONL row counts match the source tables.

Uses a dedicated test ingest_date partition so it never collides with real runs.
"""

from __future__ import annotations

from datetime import date

import pytest

from data_platform.config import get_settings
from data_platform.connections import get_postgres_engine
from data_platform.ingestion.extract_raw import POSTGRES_SOURCE, raw_key, run
from data_platform.sources.generator import GeneratorConfig
from data_platform.sources.seed import seed
from data_platform.storage.object_store import ObjectStore

pytestmark = pytest.mark.integration

TEST_INGEST_DATE = date(2000, 1, 1)  # obvious, isolated test partition


@pytest.fixture(scope="module")
def landed(tmp_path_factory) -> dict:
    settings = get_settings()
    engine = get_postgres_engine()
    # Seed a small, fast dataset for this test module.
    seed(GeneratorConfig(n_customers=10, n_products=5, n_orders=20), engine=engine)
    out_dir = tmp_path_factory.mktemp("generated")
    result = run(
        ingest_date=TEST_INGEST_DATE,
        output_dir=out_dir,
        engine=engine,
        store=ObjectStore(),
    )
    return {"result": result, "settings": settings}


def test_object_store_roundtrip() -> None:
    settings = get_settings()
    store = ObjectStore()
    key = "._selftest/roundtrip.txt"
    store.put_bytes(settings.bucket_raw, key, b"hello raw zone")
    assert store.exists(settings.bucket_raw, key) is True
    assert store.get_bytes(settings.bucket_raw, key) == b"hello raw zone"


def test_missing_object_returns_false() -> None:
    settings = get_settings()
    store = ObjectStore()
    assert store.exists(settings.bucket_raw, "._selftest/does-not-exist.txt") is False


def test_all_sources_landed(landed) -> None:
    result = landed["result"]
    assert set(result["postgres"]) == {"customers", "products", "orders", "order_items"}
    assert set(result["files"]) == {
        "marketing_campaigns",
        "currency_rates",
        "weather",
        "commits",
        "issues",
        "company_handbook",
    }


def test_landed_objects_exist_in_bucket(landed) -> None:
    settings = landed["settings"]
    store = ObjectStore()
    keys = store.list_keys(
        settings.bucket_raw, prefix=f"{POSTGRES_SOURCE}/customers/ingest_date={TEST_INGEST_DATE}"
    )
    assert any(k.endswith("customers.jsonl") for k in keys)


def test_jsonl_line_counts_match_source(landed) -> None:
    settings = landed["settings"]
    store = ObjectStore()
    expected = {"customers": 10, "products": 5, "orders": 20}
    for table, count in expected.items():
        key = raw_key(POSTGRES_SOURCE, table, TEST_INGEST_DATE, f"{table}.jsonl")
        data = store.get_bytes(settings.bucket_raw, key)
        assert data.count(b"\n") == count, f"{table} line count mismatch"


def test_pdf_landed_with_pdf_bytes(landed) -> None:
    settings = landed["settings"]
    store = ObjectStore()
    key = raw_key("files", "company_handbook", TEST_INGEST_DATE, "company_handbook.pdf")
    assert store.get_bytes(settings.bucket_raw, key).startswith(b"%PDF")
