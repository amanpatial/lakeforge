"""Build the corpus and index it into Qdrant (Phase 10).

Run inside the api container (it has fastembed + qdrant-client + lakehouse access):
    docker exec dp_api python -m data_platform.ai.indexer

Idempotent: it recreates the collection each run, so re-indexing is safe.
"""

from __future__ import annotations

from data_platform.ai import rag


def main() -> None:
    print(f"Indexing corpus into Qdrant collection '{rag.COLLECTION}'...")
    count = rag.index_corpus(recreate=True)
    print(f"Indexed {count} documents (curated knowledge + Gold products).")


if __name__ == "__main__":
    main()
