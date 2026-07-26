"""Build the RAG corpus: curated knowledge docs + product docs from the lakehouse.

The corpus is intentionally grounded in OUR platform:
  * a small curated knowledge base (store policies, category overviews, FAQ), and
  * one document per Gold product (name, SKU, category, price).
So RAG answers questions about the business, not the open internet.
"""

from __future__ import annotations

from typing import Any

# --------------------------------------------------------------------------- #
# Curated knowledge base (static). In a real system these might be Confluence   #
# pages, policy PDFs, or support articles landed in the lake.                   #
# --------------------------------------------------------------------------- #
KNOWLEDGE_DOCS: list[dict[str, Any]] = [
    {
        "id": "kb-returns",
        "title": "Return & Refund Policy",
        "doc_type": "policy",
        "source": "knowledge_base",
        "text": (
            "Customers may return most items within 30 days of delivery for a full "
            "refund. Items must be unused and in original packaging. Refunds are "
            "issued to the original payment method within 5 business days of us "
            "receiving the return. Electronics have a 15-day return window."
        ),
    },
    {
        "id": "kb-shipping",
        "title": "Shipping & Delivery",
        "doc_type": "policy",
        "source": "knowledge_base",
        "text": (
            "Standard shipping takes 3-5 business days and is free on orders over "
            "$50. Express shipping (1-2 business days) is available at checkout. We "
            "currently ship to the United States, Canada, the United Kingdom, the "
            "Netherlands, and Germany."
        ),
    },
    {
        "id": "kb-payments",
        "title": "Payment Methods",
        "doc_type": "policy",
        "source": "knowledge_base",
        "text": (
            "We accept major credit cards (Visa, Mastercard, American Express), "
            "PayPal, and store gift cards. Orders can be placed in USD, EUR, and "
            "GBP; the currency is shown at checkout."
        ),
    },
    {
        "id": "kb-membership",
        "title": "Loyalty & Membership",
        "doc_type": "faq",
        "source": "knowledge_base",
        "text": (
            "Members earn 1 point per dollar spent; 100 points equal a $5 reward. "
            "Membership is free and also unlocks early access to seasonal sales."
        ),
    },
    {
        "id": "kb-cat-electronics",
        "title": "Category: Electronics",
        "doc_type": "category",
        "source": "knowledge_base",
        "text": (
            "Our Electronics category includes gadgets, accessories, and smart "
            "devices. Electronics carry a shorter 15-day return window and a "
            "one-year limited warranty."
        ),
    },
    {
        "id": "kb-cat-books",
        "title": "Category: Books",
        "doc_type": "category",
        "source": "knowledge_base",
        "text": (
            "The Books category spans fiction, non-fiction, and reference titles. "
            "Books ship media-rate and are eligible for the standard 30-day return."
        ),
    },
    {
        "id": "kb-cat-sports",
        "title": "Category: Sports",
        "doc_type": "category",
        "source": "knowledge_base",
        "text": (
            "Sports covers fitness equipment, apparel, and outdoor gear. Bulky "
            "sports items may incur an oversized shipping surcharge."
        ),
    },
    {
        "id": "kb-cat-home",
        "title": "Category: Home",
        "doc_type": "category",
        "source": "knowledge_base",
        "text": (
            "The Home category includes kitchen, decor, and furniture products. "
            "Furniture is delivered via a scheduled freight service."
        ),
    },
]


def product_document(row: dict[str, Any]) -> dict[str, Any]:
    """Turn one Gold product row into a searchable document (pure function)."""
    name = row.get("product_name", "Unknown product")
    category = row.get("category", "Uncategorized")
    sku = row.get("sku", "N/A")
    price = row.get("list_price", 0.0)
    pid = int(row.get("product_id", 0))
    return {
        "id": f"product-{pid}",
        "title": name,
        "doc_type": "product",
        "source": "gold.dim_products",
        "product_id": pid,
        "text": (
            f"{name} (SKU {sku}) is a {category} product priced at "
            f"${float(price):.2f}. Category: {category}."
        ),
    }


def build_corpus() -> list[dict[str, Any]]:
    """Assemble the full corpus: curated docs + one doc per Gold product."""
    from data_platform.api import catalog

    docs: list[dict[str, Any]] = list(KNOWLEDGE_DOCS)
    products = catalog.arrow_to_rows(
        catalog.load_arrow(
            "gold.dim_products",
            columns=("product_id", "sku", "product_name", "category", "list_price"),
        )
    )
    docs.extend(product_document(p) for p in products)
    return docs
