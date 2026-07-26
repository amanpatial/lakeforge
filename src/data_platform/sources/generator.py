"""Deterministic sample-data generator for the e-commerce source system.

WHY deterministic (fixed seed):
  * Reproducibility. Every engineer, every CI run, and every test gets the
    EXACT same dataset. Bugs are reproducible; row-count assertions are stable.
  * In real data engineering, non-deterministic test data is a common source of
    flaky tests. Seeding removes that entire class of problems.

The generator is PURE: it produces plain Python dicts and does not touch the
database. That separation makes it trivially unit-testable without Postgres.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from faker import Faker

# Product catalog categories - a small, realistic fixed set.
CATEGORIES = ["Electronics", "Books", "Home", "Clothing", "Toys", "Sports"]

# Order lifecycle statuses with rough real-world weights (most orders complete).
ORDER_STATUSES = ["PLACED", "PAID", "SHIPPED", "DELIVERED", "CANCELLED"]
ORDER_STATUS_WEIGHTS = [10, 15, 20, 50, 5]

CURRENCIES = ["USD", "EUR", "GBP", "INR"]
CURRENCY_WEIGHTS = [55, 20, 15, 10]


@dataclass
class GeneratorConfig:
    """Knobs for dataset size and determinism."""

    seed: int = 42
    n_customers: int = 500
    n_products: int = 120
    n_orders: int = 2000
    max_items_per_order: int = 5
    # Orders are spread across the last N days ending at `as_of`.
    history_days: int = 365
    as_of: datetime = field(
        default_factory=lambda: datetime(2025, 1, 1, tzinfo=timezone.utc)
    )


@dataclass
class SampleData:
    """The generated rows, ready to bulk-insert (FK-safe order)."""

    customers: list[dict]
    products: list[dict]
    orders: list[dict]
    order_items: list[dict]


def generate(config: GeneratorConfig | None = None) -> SampleData:
    """Generate a full, internally-consistent e-commerce dataset.

    "Internally consistent" means every order references a real customer and
    every order item references a real order and product. Referential integrity
    is guaranteed by construction, not by luck.
    """
    config = config or GeneratorConfig()

    # Seed BOTH sources of randomness we use so the output is fully determined.
    faker = Faker()
    Faker.seed(config.seed)
    rng = random.Random(config.seed)

    customers = _generate_customers(config, faker, rng)
    products = _generate_products(config, faker, rng)
    orders = _generate_orders(config, customers, rng)
    order_items = _generate_order_items(config, orders, products, rng)

    return SampleData(
        customers=customers,
        products=products,
        orders=orders,
        order_items=order_items,
    )


def _generate_customers(config: GeneratorConfig, faker: Faker, rng: random.Random) -> list[dict]:
    rows: list[dict] = []
    seen_emails: set[str] = set()
    for customer_id in range(1, config.n_customers + 1):
        first = faker.first_name()
        last = faker.last_name()
        # Guarantee unique emails (the column is UNIQUE in the schema).
        email = f"{first}.{last}.{customer_id}@example.com".lower()
        seen_emails.add(email)
        signup = config.as_of - timedelta(
            days=rng.randint(config.history_days, config.history_days + 730)
        )
        rows.append(
            {
                "customer_id": customer_id,
                "first_name": first,
                "last_name": last,
                "email": email,
                "phone": faker.numerify("+1-###-###-####"),
                "city": faker.city(),
                "country": faker.country(),
                "signup_date": signup,
            }
        )
    return rows


def _generate_products(config: GeneratorConfig, faker: Faker, rng: random.Random) -> list[dict]:
    rows: list[dict] = []
    for product_id in range(1, config.n_products + 1):
        category = rng.choice(CATEGORIES)
        rows.append(
            {
                "product_id": product_id,
                "sku": f"SKU-{product_id:05d}",
                "name": f"{category} {faker.word().capitalize()} {product_id}",
                "category": category,
                "unit_price": round(rng.uniform(5.0, 500.0), 2),
            }
        )
    return rows


def _generate_orders(
    config: GeneratorConfig, customers: list[dict], rng: random.Random
) -> list[dict]:
    rows: list[dict] = []
    customer_ids = [c["customer_id"] for c in customers]
    for order_id in range(1, config.n_orders + 1):
        order_ts = config.as_of - timedelta(
            days=rng.randint(0, config.history_days),
            seconds=rng.randint(0, 86_399),
        )
        rows.append(
            {
                "order_id": order_id,
                "customer_id": rng.choice(customer_ids),
                "order_status": rng.choices(ORDER_STATUSES, weights=ORDER_STATUS_WEIGHTS)[0],
                "order_ts": order_ts,
                "currency": rng.choices(CURRENCIES, weights=CURRENCY_WEIGHTS)[0],
            }
        )
    return rows


def _generate_order_items(
    config: GeneratorConfig,
    orders: list[dict],
    products: list[dict],
    rng: random.Random,
) -> list[dict]:
    rows: list[dict] = []
    order_item_id = 1
    for order in orders:
        n_items = rng.randint(1, config.max_items_per_order)
        # Distinct products within a single order (no duplicate lines).
        chosen = rng.sample(products, k=min(n_items, len(products)))
        for product in chosen:
            rows.append(
                {
                    "order_item_id": order_item_id,
                    "order_id": order["order_id"],
                    "product_id": product["product_id"],
                    "quantity": rng.randint(1, 5),
                    # Snapshot the product price at time of sale.
                    "unit_price": product["unit_price"],
                }
            )
            order_item_id += 1
    return rows
