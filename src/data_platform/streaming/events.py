"""Deterministic clickstream event generator (Phase 7).

Pure stdlib (random/uuid/datetime) so it is unit-testable in the lean dev venv
without Kafka. The producer (producer.py) turns these dicts into Kafka messages.

WHY clickstream: it is the canonical high-volume STREAMING source (many small
events, continuously) - a deliberate contrast to the batch e-commerce tables.
We reuse the same id ranges (customers 1..500, products 1..120) so these events
can later be JOINED to the batch dimensions in Silver/Gold.
"""

from __future__ import annotations

import random
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone

# Keep id ranges aligned with the Phase 1 source system so streaming events can
# be enriched against dim_customers / dim_products downstream.
NUM_CUSTOMERS = 500
NUM_PRODUCTS = 120

# Event types with rough real-world weights (funnel narrows toward purchase).
EVENT_TYPES: list[tuple[str, int]] = [
    ("page_view", 40),
    ("product_view", 25),
    ("search", 12),
    ("add_to_cart", 12),
    ("remove_from_cart", 4),
    ("checkout_start", 4),
    ("purchase", 3),
]

_DEVICES = ["web-chrome", "web-safari", "ios-app", "android-app"]


def _weighted_choice(rng: random.Random, choices: list[tuple[str, int]]) -> str:
    """Pick one item honoring integer weights (stdlib-only, deterministic)."""
    total = sum(weight for _, weight in choices)
    roll = rng.randint(1, total)
    upto = 0
    for value, weight in choices:
        upto += weight
        if roll <= upto:
            return value
    return choices[-1][0]  # unreachable, but keeps type checkers happy


def _hex_id(rng: random.Random, nbits: int = 64) -> str:
    """Deterministic hex id (seeded), so tests are reproducible (unlike uuid4)."""
    return f"{rng.getrandbits(nbits):0{nbits // 4}x}"


def make_event(rng: random.Random, event_ts: datetime) -> dict:
    """Build a single clickstream event dict for the given timestamp."""
    event_type = _weighted_choice(rng, EVENT_TYPES)

    # ~15% of traffic is anonymous (no logged-in user).
    user_id = None if rng.random() < 0.15 else rng.randint(1, NUM_CUSTOMERS)

    # Only product-centric events carry a product_id.
    product_id = (
        rng.randint(1, NUM_PRODUCTS)
        if event_type in {"product_view", "add_to_cart", "remove_from_cart", "purchase"}
        else None
    )

    url = {
        "page_view": "/",
        "search": "/search",
        "checkout_start": "/checkout",
        "purchase": "/checkout/complete",
    }.get(event_type, f"/product/{product_id}" if product_id else "/")

    return {
        "event_id": _hex_id(rng),
        "event_ts": event_ts.isoformat(),
        "event_type": event_type,
        "user_id": user_id,
        "session_id": _hex_id(rng, 32),
        "product_id": product_id,
        "url": url,
        "device": rng.choice(_DEVICES),
    }


def generate_events(
    count: int,
    *,
    seed: int = 42,
    start_ts: datetime | None = None,
    mean_gap_ms: int = 250,
) -> Iterator[dict]:
    """Yield `count` clickstream events with monotonically increasing timestamps.

    Deterministic for a given seed: the same seed yields the same stream, which
    makes both the producer and the unit tests reproducible.
    """
    rng = random.Random(seed)
    ts = start_ts or datetime.now(timezone.utc)
    for _ in range(count):
        # Advance the clock by a jittered gap so timestamps look like real traffic.
        ts = ts + timedelta(milliseconds=rng.randint(1, mean_gap_ms * 2))
        yield make_event(rng, ts)
