"""FastAPI application (Phase 8): serve the Gold marts + streaming Bronze.

Run (in the api container):
    uvicorn data_platform.api.main:app --host 0.0.0.0 --port 8000

Interactive docs (Swagger UI) are auto-generated at /docs.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query

from data_platform.api import catalog
from data_platform.api.schemas import (
    CategoryRevenue,
    ClickstreamEvent,
    Customer,
    FunnelStep,
    Health,
    IndexResult,
    Order,
    Product,
    RagAnswer,
    SearchHit,
    TopProduct,
)

app = FastAPI(
    title="Knowledge Assistant Data API",
    version="1.0.0",
    description=(
        "Serving layer over the Iceberg lakehouse. Reads Gold marts and streaming "
        "Bronze directly with PyIceberg + DuckDB (no Spark at query time)."
    ),
)

GOLD_PRODUCTS = "gold.dim_products"
GOLD_CUSTOMERS = "gold.dim_customers"
GOLD_ORDERS = "gold.fct_orders"
GOLD_ORDER_ITEMS = "gold.fct_order_items"
BRONZE_CLICKSTREAM = "bronze.clickstream_events"


@app.get("/", tags=["meta"])
def root() -> dict:
    return {"service": app.title, "version": app.version, "docs": "/docs"}


@app.get("/health", response_model=Health, tags=["meta"])
def health() -> Health:
    """Confirm the API can reach the Iceberg catalog + read a Gold table."""
    try:
        catalog.load_arrow(GOLD_PRODUCTS, columns=("product_id",), limit=1)
        reachable = True
    except Exception:
        reachable = False
    return Health(
        status="ok" if reachable else "degraded",
        catalog=catalog.CATALOG_NAME,
        tables_reachable=reachable,
    )


# --------------------------------------------------------------------------- #
# Dimensions (lookups)                                                        #
# --------------------------------------------------------------------------- #
@app.get("/products", response_model=list[Product], tags=["catalog"])
def list_products(
    category: str | None = None,
    limit: int = Query(50, ge=1, le=500),
) -> list[Product]:
    row_filter = f"category == '{category}'" if category else ""
    rows = catalog.arrow_to_rows(
        catalog.load_arrow(GOLD_PRODUCTS, row_filter=row_filter, limit=limit)
    )
    return [Product(**r) for r in rows]


@app.get("/products/{product_id}", response_model=Product, tags=["catalog"])
def get_product(product_id: int) -> Product:
    rows = catalog.arrow_to_rows(
        catalog.load_arrow(GOLD_PRODUCTS, row_filter=f"product_id == {product_id}", limit=1)
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"product {product_id} not found")
    return Product(**rows[0])


@app.get("/customers/{customer_id}", response_model=Customer, tags=["catalog"])
def get_customer(customer_id: int) -> Customer:
    rows = catalog.arrow_to_rows(
        catalog.load_arrow(GOLD_CUSTOMERS, row_filter=f"customer_id == {customer_id}", limit=1)
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"customer {customer_id} not found")
    return Customer(**rows[0])


@app.get("/orders/{order_id}", response_model=Order, tags=["catalog"])
def get_order(order_id: int) -> Order:
    rows = catalog.arrow_to_rows(
        catalog.load_arrow(GOLD_ORDERS, row_filter=f"order_id == {order_id}", limit=1)
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"order {order_id} not found")
    return Order(**rows[0])


# --------------------------------------------------------------------------- #
# Analytics (aggregations over the star schema)                               #
# --------------------------------------------------------------------------- #
@app.get("/analytics/revenue-by-category", response_model=list[CategoryRevenue], tags=["analytics"])
def revenue_by_category() -> list[CategoryRevenue]:
    items = catalog.load_arrow(GOLD_ORDER_ITEMS, columns=("product_id", "quantity", "line_total"))
    products = catalog.load_arrow(GOLD_PRODUCTS, columns=("product_id", "category"))
    rows = catalog.query(
        """
        SELECT p.category AS category,
               CAST(SUM(i.line_total) AS DOUBLE) AS revenue,
               CAST(SUM(i.quantity) AS BIGINT)  AS units
        FROM items i JOIN products p USING (product_id)
        GROUP BY p.category
        ORDER BY revenue DESC
        """,
        {"items": items, "products": products},
    )
    return [CategoryRevenue(**r) for r in rows]


@app.get("/analytics/top-products", response_model=list[TopProduct], tags=["analytics"])
def top_products(limit: int = Query(10, ge=1, le=100)) -> list[TopProduct]:
    items = catalog.load_arrow(GOLD_ORDER_ITEMS, columns=("product_id", "quantity", "line_total"))
    products = catalog.load_arrow(
        GOLD_PRODUCTS, columns=("product_id", "product_name", "category")
    )
    rows = catalog.query(
        f"""
        SELECT p.product_id AS product_id,
               p.product_name AS product_name,
               p.category AS category,
               CAST(SUM(i.line_total) AS DOUBLE) AS revenue,
               CAST(SUM(i.quantity) AS BIGINT)  AS units
        FROM items i JOIN products p USING (product_id)
        GROUP BY p.product_id, p.product_name, p.category
        ORDER BY revenue DESC
        LIMIT {limit}
        """,
        {"items": items, "products": products},
    )
    return [TopProduct(**r) for r in rows]


@app.get("/analytics/funnel", response_model=list[FunnelStep], tags=["analytics"])
def clickstream_funnel() -> list[FunnelStep]:
    events = catalog.load_arrow(BRONZE_CLICKSTREAM, columns=("event_type",))
    rows = catalog.query(
        """
        SELECT event_type, CAST(count(*) AS BIGINT) AS events
        FROM events GROUP BY event_type ORDER BY events DESC
        """,
        {"events": events},
    )
    return [FunnelStep(**r) for r in rows]


@app.get("/clickstream/recent", response_model=list[ClickstreamEvent], tags=["streaming"])
def recent_clickstream(limit: int = Query(20, ge=1, le=200)) -> list[ClickstreamEvent]:
    events = catalog.load_arrow(
        BRONZE_CLICKSTREAM,
        columns=(
            "event_id",
            "event_ts",
            "event_type",
            "user_id",
            "session_id",
            "product_id",
            "url",
            "device",
        ),
    )
    rows = catalog.query(
        f"SELECT * FROM events ORDER BY event_ts DESC LIMIT {limit}",
        {"events": events},
    )
    return [ClickstreamEvent(**r) for r in rows]


# --------------------------------------------------------------------------- #
# AI / RAG (Phase 10): semantic search + retrieval-augmented answers           #
# --------------------------------------------------------------------------- #
@app.post("/ai/index", response_model=IndexResult, tags=["ai"])
def build_index() -> IndexResult:
    """(Re)build the vector index from the lakehouse + curated knowledge base."""
    from data_platform.ai import rag

    try:
        count = rag.index_corpus(recreate=True)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"indexing failed: {exc}") from exc
    return IndexResult(collection=rag.COLLECTION, documents_indexed=count)


@app.get("/ai/search", response_model=list[SearchHit], tags=["ai"])
def ai_search(
    q: str = Query(..., min_length=2, description="Natural-language query"),
    top_k: int = Query(5, ge=1, le=25),
) -> list[SearchHit]:
    """Semantic search over the knowledge base (nearest-neighbour in Qdrant)."""
    from data_platform.ai import rag

    try:
        hits = rag.search(q, top_k=top_k)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"search unavailable: {exc}") from exc
    return [SearchHit(**h) for h in hits]


@app.get("/ai/ask", response_model=RagAnswer, tags=["ai"])
def ai_ask(
    q: str = Query(..., min_length=2, description="Natural-language question"),
    top_k: int = Query(4, ge=1, le=10),
) -> RagAnswer:
    """RAG: retrieve grounded context, then synthesize an answer."""
    from data_platform.ai import rag

    try:
        result = rag.ask(q, top_k=top_k)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"ask unavailable: {exc}") from exc
    return RagAnswer(**result)
