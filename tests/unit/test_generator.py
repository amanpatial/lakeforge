"""Unit tests for the deterministic sample-data generator.

These require NO database. They prove the generator is (a) deterministic and
(b) produces internally consistent, referentially-intact data.
"""

from __future__ import annotations

import pytest

from data_platform.sources.generator import GeneratorConfig, generate

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def small_config() -> GeneratorConfig:
    # Small, fast dataset for unit tests.
    return GeneratorConfig(seed=7, n_customers=20, n_products=10, n_orders=50)


def test_counts_match_config(small_config: GeneratorConfig) -> None:
    data = generate(small_config)
    assert len(data.customers) == small_config.n_customers
    assert len(data.products) == small_config.n_products
    assert len(data.orders) == small_config.n_orders
    # Every order has at least one line item.
    assert len(data.order_items) >= small_config.n_orders


def test_generation_is_deterministic(small_config: GeneratorConfig) -> None:
    a = generate(small_config)
    b = generate(small_config)
    assert a.customers == b.customers
    assert a.products == b.products
    assert a.orders == b.orders
    assert a.order_items == b.order_items


def test_different_seed_produces_different_data() -> None:
    a = generate(GeneratorConfig(seed=1, n_customers=20, n_products=10, n_orders=50))
    b = generate(GeneratorConfig(seed=2, n_customers=20, n_products=10, n_orders=50))
    assert a.orders != b.orders


def test_customer_emails_are_unique(small_config: GeneratorConfig) -> None:
    data = generate(small_config)
    emails = [c["email"] for c in data.customers]
    assert len(emails) == len(set(emails))


def test_referential_integrity_by_construction(small_config: GeneratorConfig) -> None:
    data = generate(small_config)
    customer_ids = {c["customer_id"] for c in data.customers}
    order_ids = {o["order_id"] for o in data.orders}
    product_ids = {p["product_id"] for p in data.products}

    assert all(o["customer_id"] in customer_ids for o in data.orders)
    assert all(i["order_id"] in order_ids for i in data.order_items)
    assert all(i["product_id"] in product_ids for i in data.order_items)


def test_no_duplicate_product_within_an_order(small_config: GeneratorConfig) -> None:
    data = generate(small_config)
    seen: dict[int, set[int]] = {}
    for item in data.order_items:
        products_in_order = seen.setdefault(item["order_id"], set())
        assert item["product_id"] not in products_in_order, "duplicate product line in order"
        products_in_order.add(item["product_id"])


def test_business_rules(small_config: GeneratorConfig) -> None:
    data = generate(small_config)
    assert all(p["unit_price"] >= 0 for p in data.products)
    assert all(i["quantity"] > 0 for i in data.order_items)
    valid_status = {"PLACED", "PAID", "SHIPPED", "DELIVERED", "CANCELLED"}
    assert all(o["order_status"] in valid_status for o in data.orders)
