"""Unit tests for the pure RAG document builders (no fastembed/Qdrant/network)."""

from __future__ import annotations

from data_platform.ai.documents import KNOWLEDGE_DOCS, product_document


def test_knowledge_docs_have_required_fields():
    assert len(KNOWLEDGE_DOCS) >= 5
    for doc in KNOWLEDGE_DOCS:
        assert {"id", "title", "text", "doc_type", "source"} <= set(doc)
        assert doc["text"].strip()


def test_knowledge_doc_ids_are_unique():
    ids = [d["id"] for d in KNOWLEDGE_DOCS]
    assert len(ids) == len(set(ids))


def test_product_document_shapes_text_and_id():
    row = {
        "product_id": 7,
        "sku": "SKU-007",
        "product_name": "Wireless Mouse",
        "category": "Electronics",
        "list_price": 24.5,
    }
    doc = product_document(row)
    assert doc["id"] == "product-7"
    assert doc["product_id"] == 7
    assert doc["doc_type"] == "product"
    assert "Wireless Mouse" in doc["text"]
    assert "SKU-007" in doc["text"]
    assert "$24.50" in doc["text"]
    assert "Electronics" in doc["text"]


def test_product_document_handles_missing_fields():
    doc = product_document({})
    assert doc["id"] == "product-0"
    assert doc["text"]  # still produces a non-empty description
