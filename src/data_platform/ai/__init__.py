"""AI layer (Phase 10): local embeddings + Qdrant vector search + RAG.

Design:
  * EMBEDDINGS are computed locally with fastembed (ONNX; no torch, no cloud API).
  * A vector INDEX lives in Qdrant.
  * The corpus is built FROM the lakehouse (Gold products) plus a small curated
    knowledge base, so RAG answers questions grounded in our own data.
Heavy libraries (fastembed, qdrant_client) are imported lazily inside functions
so importing this package (and the unit tests) stays cheap.
"""
