"""Unit tests for raw-zone key layout and JSONL serialization (no services)."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from data_platform.ingestion.extract_raw import raw_key, rows_to_jsonl

pytestmark = pytest.mark.unit


def test_raw_key_uses_hive_partition_layout() -> None:
    key = raw_key("postgres_ecommerce", "orders", date(2025, 1, 15), "orders.jsonl")
    assert key == "postgres_ecommerce/orders/ingest_date=2025-01-15/orders.jsonl"


def test_rows_to_jsonl_is_newline_delimited() -> None:
    rows = [{"a": 1}, {"a": 2}, {"a": 3}]
    out = rows_to_jsonl(rows).decode("utf-8")
    lines = out.strip().split("\n")
    assert len(lines) == 3
    assert json.loads(lines[0]) == {"a": 1}


def test_rows_to_jsonl_preserves_decimal_as_string() -> None:
    # Money must never silently become a float.
    out = rows_to_jsonl([{"price": Decimal("19.99")}]).decode("utf-8")
    assert '"price":"19.99"' in out


def test_rows_to_jsonl_serializes_datetimes_iso() -> None:
    ts = datetime(2025, 1, 1, 12, 30, tzinfo=timezone.utc)
    out = rows_to_jsonl([{"ts": ts}]).decode("utf-8")
    assert "2025-01-01T12:30:00+00:00" in out


def test_empty_rows_produce_empty_bytes() -> None:
    assert rows_to_jsonl([]) == b""
