"""Integration tests for the Phase 1 e-commerce source system.

Requires the Docker Compose stack (`./scripts/dev-setup.sh up`).

These tests SEED the database with the default dataset and then assert that
what landed in PostgreSQL matches what the generator produced, and that the
database's own referential integrity holds. After the test run the DB is left
populated with the standard dataset - which is exactly what later phases expect.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from data_platform.connections import get_postgres_engine
from data_platform.sources.ecommerce import SOURCE_SCHEMA
from data_platform.sources.generator import GeneratorConfig
from data_platform.sources.seed import seed

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def seeded_counts() -> dict[str, int]:
    # Seed once for the whole module using the default (standard) dataset.
    engine = get_postgres_engine()
    return seed(GeneratorConfig(), engine=engine)


def _count(engine, table: str) -> int:
    with engine.connect() as conn:
        return conn.execute(text(f"SELECT count(*) FROM {SOURCE_SCHEMA}.{table}")).scalar_one()


def test_tables_exist(seeded_counts) -> None:
    engine = get_postgres_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = :s ORDER BY table_name"
            ),
            {"s": SOURCE_SCHEMA},
        ).scalars().all()
    assert set(rows) == {"customers", "products", "orders", "order_items"}


def test_db_counts_match_generator(seeded_counts) -> None:
    engine = get_postgres_engine()
    for table, expected in seeded_counts.items():
        assert _count(engine, table) == expected, f"{table} count mismatch"


def test_no_orphan_orders(seeded_counts) -> None:
    engine = get_postgres_engine()
    with engine.connect() as conn:
        orphans = conn.execute(
            text(
                f"SELECT count(*) FROM {SOURCE_SCHEMA}.orders o "
                f"LEFT JOIN {SOURCE_SCHEMA}.customers c USING (customer_id) "
                "WHERE c.customer_id IS NULL"
            )
        ).scalar_one()
    assert orphans == 0


def test_no_orphan_order_items(seeded_counts) -> None:
    engine = get_postgres_engine()
    with engine.connect() as conn:
        orphan_orders = conn.execute(
            text(
                f"SELECT count(*) FROM {SOURCE_SCHEMA}.order_items oi "
                f"LEFT JOIN {SOURCE_SCHEMA}.orders o USING (order_id) "
                "WHERE o.order_id IS NULL"
            )
        ).scalar_one()
        orphan_products = conn.execute(
            text(
                f"SELECT count(*) FROM {SOURCE_SCHEMA}.order_items oi "
                f"LEFT JOIN {SOURCE_SCHEMA}.products p USING (product_id) "
                "WHERE p.product_id IS NULL"
            )
        ).scalar_one()
    assert orphan_orders == 0
    assert orphan_products == 0


def test_seed_is_idempotent(seeded_counts) -> None:
    # Re-seeding must produce the identical counts (deterministic + truncate).
    engine = get_postgres_engine()
    second = seed(GeneratorConfig(), engine=engine)
    assert second == seeded_counts
