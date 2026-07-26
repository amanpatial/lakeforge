"""Unit tests for the API's DuckDB-over-Arrow query helper (no Iceberg/network).

These exercise the pure query path with a synthetic Arrow table, so they run in
the dev venv (with the `api` extra) without touching MinIO or Postgres.
"""

from __future__ import annotations

import pyarrow as pa
import pytest

from data_platform.api import catalog


@pytest.fixture
def items() -> pa.Table:
    return pa.table(
        {
            "product_id": [1, 1, 2, 3],
            "category": ["Books", "Books", "Toys", "Toys"],
            "quantity": [1, 2, 1, 5],
            "line_total": [10.0, 20.0, 5.0, 50.0],
        }
    )


def test_arrow_to_rows_roundtrip(items: pa.Table):
    rows = catalog.arrow_to_rows(items)
    assert len(rows) == 4
    assert rows[0]["product_id"] == 1


def test_query_group_by(items: pa.Table):
    rows = catalog.query(
        """
        SELECT category,
               CAST(SUM(line_total) AS DOUBLE) AS revenue,
               CAST(SUM(quantity) AS BIGINT)  AS units
        FROM items GROUP BY category ORDER BY revenue DESC
        """,
        {"items": items},
    )
    assert rows == [
        {"category": "Toys", "revenue": 55.0, "units": 6},
        {"category": "Books", "revenue": 30.0, "units": 3},
    ]


def test_query_join(items: pa.Table):
    products = pa.table({"product_id": [1, 2, 3], "product_name": ["A", "B", "C"]})
    rows = catalog.query(
        """
        SELECT p.product_name AS name, CAST(SUM(i.line_total) AS DOUBLE) AS revenue
        FROM items i JOIN products p USING (product_id)
        GROUP BY p.product_name ORDER BY revenue DESC
        """,
        {"items": items, "products": products},
    )
    assert rows[0] == {"name": "C", "revenue": 50.0}
