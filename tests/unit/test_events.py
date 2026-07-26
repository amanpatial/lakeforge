"""Unit tests for the pure clickstream event generator (no Kafka required)."""

from __future__ import annotations

from datetime import datetime, timezone

from data_platform.streaming.events import (
    EVENT_TYPES,
    NUM_CUSTOMERS,
    NUM_PRODUCTS,
    generate_events,
)

_VALID_TYPES = {name for name, _ in EVENT_TYPES}
_PRODUCT_EVENTS = {"product_view", "add_to_cart", "remove_from_cart", "purchase"}


def _all(count: int, seed: int = 42) -> list[dict]:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return list(generate_events(count, seed=seed, start_ts=start))


def test_generate_events_count():
    assert len(_all(100)) == 100


def test_events_are_deterministic_for_a_seed():
    assert _all(50, seed=7) == _all(50, seed=7)


def test_different_seeds_differ():
    assert _all(50, seed=1) != _all(50, seed=2)


def test_event_fields_and_domains():
    for e in _all(500):
        assert e["event_type"] in _VALID_TYPES
        assert e["user_id"] is None or 1 <= e["user_id"] <= NUM_CUSTOMERS
        # product_id only present on product-centric events, and in range.
        if e["product_id"] is not None:
            assert e["event_type"] in _PRODUCT_EVENTS
            assert 1 <= e["product_id"] <= NUM_PRODUCTS
        assert e["event_id"] and e["session_id"]


def test_timestamps_are_monotonically_increasing():
    events = _all(200)
    timestamps = [datetime.fromisoformat(e["event_ts"]) for e in events]
    assert timestamps == sorted(timestamps)
