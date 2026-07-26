"""Seed the e-commerce source database.

Run it:
    python -m data_platform.sources.seed            # default 500/120/2000
    python -m data_platform.sources.seed --customers 100 --orders 300

WHY idempotent (safe to re-run):
  * A setup step you can only run once is a footgun. Onboarding, CI, and demos
    all benefit from "run it as many times as you like, same result".
  * We achieve idempotency by (1) creating the schema/tables with checkfirst,
    and (2) TRUNCATE + reload inside a single transaction. Because the generator
    is deterministic, re-running produces the identical dataset.

This is a SOURCE system loader. In later phases the platform will EXTRACT from
these tables into the lake - it will never write back here.
"""

from __future__ import annotations

import argparse

from sqlalchemy import insert, text
from sqlalchemy.engine import Engine

from data_platform.connections import get_postgres_engine
from data_platform.sources.ecommerce import ALL_TABLES, SOURCE_SCHEMA, metadata
from data_platform.sources.generator import GeneratorConfig, SampleData, generate


def ensure_schema(engine: Engine) -> None:
    """Create the source schema and all tables if they do not already exist."""
    with engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SOURCE_SCHEMA}"'))
    # create_all is idempotent: it only creates tables that are missing.
    metadata.create_all(engine, checkfirst=True)


def load(engine: Engine, data: SampleData) -> dict[str, int]:
    """Replace all source data with a fresh, deterministic dataset.

    Everything happens in ONE transaction: if any insert fails, the whole load
    rolls back and the database is left in its previous consistent state.
    """
    table_names = ", ".join(f'"{SOURCE_SCHEMA}".{t.name}' for t in ALL_TABLES)
    with engine.begin() as conn:
        # RESTART IDENTITY resets sequences; CASCADE handles FK ordering for us.
        conn.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))
        # Insert parents before children (FK-safe order = ALL_TABLES order).
        payloads = {
            "customers": data.customers,
            "products": data.products,
            "orders": data.orders,
            "order_items": data.order_items,
        }
        for table in ALL_TABLES:
            rows = payloads[table.name]
            if rows:
                conn.execute(insert(table), rows)
    return {name: len(rows) for name, rows in payloads.items()}


def seed(config: GeneratorConfig | None = None, engine: Engine | None = None) -> dict[str, int]:
    """High-level entrypoint: ensure schema, generate data, load it."""
    engine = engine or get_postgres_engine()
    config = config or GeneratorConfig()
    ensure_schema(engine)
    data = generate(config)
    counts = load(engine, data)
    return counts


def _parse_args() -> GeneratorConfig:
    parser = argparse.ArgumentParser(description="Seed the e-commerce source database.")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed (determinism).")
    parser.add_argument("--customers", type=int, default=500)
    parser.add_argument("--products", type=int, default=120)
    parser.add_argument("--orders", type=int, default=2000)
    parser.add_argument("--max-items-per-order", type=int, default=5)
    args = parser.parse_args()
    return GeneratorConfig(
        seed=args.seed,
        n_customers=args.customers,
        n_products=args.products,
        n_orders=args.orders,
        max_items_per_order=args.max_items_per_order,
    )


def main() -> None:
    config = _parse_args()
    print(f"Seeding e-commerce source (seed={config.seed}) ...")
    counts = seed(config)
    print("Loaded rows:")
    for name, count in counts.items():
        print(f"  {SOURCE_SCHEMA}.{name:<12} {count:>8,}")
    print("Done. This source data is now ready for extraction in later phases.")


if __name__ == "__main__":
    main()
