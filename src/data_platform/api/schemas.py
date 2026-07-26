"""Pydantic response models for the API.

Typed responses give us automatic validation, JSON serialization, and OpenAPI
docs (Swagger UI) for free - a core reason to use FastAPI.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class Health(BaseModel):
    status: str
    catalog: str
    tables_reachable: bool


class Product(BaseModel):
    product_id: int
    sku: str
    product_name: str
    category: str
    list_price: float


class Customer(BaseModel):
    customer_id: int
    full_name: str
    email: str
    city: str | None = None
    country: str | None = None
    signup_date: datetime | None = None


class Order(BaseModel):
    order_id: int
    customer_id: int
    order_status: str
    order_ts: datetime | None = None
    currency: str | None = None
    num_line_items: int
    total_quantity: int
    order_total: float


class CategoryRevenue(BaseModel):
    category: str
    revenue: float
    units: int


class TopProduct(BaseModel):
    product_id: int
    product_name: str
    category: str
    revenue: float
    units: int


class FunnelStep(BaseModel):
    event_type: str
    events: int


class ClickstreamEvent(BaseModel):
    event_id: str
    event_ts: datetime | None = None
    event_type: str
    user_id: int | None = None
    session_id: str
    product_id: int | None = None
    url: str | None = None
    device: str | None = None


# ---- AI / RAG (Phase 10) --------------------------------------------------- #
class SearchHit(BaseModel):
    score: float
    title: str | None = None
    text: str | None = None
    source: str | None = None
    doc_type: str | None = None


class RagAnswer(BaseModel):
    question: str
    answer: str
    generator: str
    sources: list[str]
    contexts: list[SearchHit]


class IndexResult(BaseModel):
    collection: str
    documents_indexed: int
