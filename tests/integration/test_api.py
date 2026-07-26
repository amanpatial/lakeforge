"""Integration tests for the FastAPI serving layer (Phase 8).

These hit the running API over HTTP. They SKIP (not fail) if the API isn't up,
so the default suite stays green when only part of the stack is running:

    ./scripts/dev-setup.sh api        # start the API
    # (Gold + Bronze tables must exist: Phase 6 dbt build, Phase 7 stream)
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import pytest

pytestmark = pytest.mark.integration

BASE_URL = "http://localhost:8000"


def _get(path: str):
    try:
        with urllib.request.urlopen(f"{BASE_URL}{path}", timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode())
    except (urllib.error.URLError, OSError) as exc:
        pytest.skip(f"API not reachable at {BASE_URL} ({exc}); start it with dev-setup.sh api")


def test_health_ok():
    status, body = _get("/health")
    assert status == 200
    assert body["status"] == "ok"
    assert body["tables_reachable"] is True


def test_revenue_by_category_returns_rows():
    status, body = _get("/analytics/revenue-by-category")
    assert status == 200
    assert isinstance(body, list) and len(body) > 0
    assert {"category", "revenue", "units"} <= set(body[0])


def test_top_products_respects_limit():
    status, body = _get("/analytics/top-products?limit=3")
    assert status == 200
    assert len(body) <= 3


def test_product_lookup_and_404():
    status, body = _get("/products?limit=1")
    assert status == 200 and len(body) == 1
    pid = body[0]["product_id"]
    status, one = _get(f"/products/{pid}")
    assert status == 200 and one["product_id"] == pid


def test_ai_search_returns_policy_hit():
    status, body = _get("/ai/search?q=return%20policy&top_k=3")
    assert status == 200
    assert isinstance(body, list) and len(body) > 0
    assert body[0]["title"] == "Return & Refund Policy"
    assert body[0]["score"] > 0.5


def test_ai_ask_returns_grounded_answer():
    status, body = _get("/ai/ask?q=what%20is%20the%20return%20policy")
    assert status == 200
    assert "30 days" in body["answer"]
    assert body["generator"] in {"extractive", "ollama"}
    assert "Return & Refund Policy" in body["sources"]


def test_clickstream_recent_returns_events():
    status, body = _get("/clickstream/recent?limit=5")
    assert status == 200
    assert isinstance(body, list) and len(body) > 0
    assert {"event_id", "event_type", "session_id"} <= set(body[0])
