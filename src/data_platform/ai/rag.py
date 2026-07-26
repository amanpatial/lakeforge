"""Vector search + RAG over the corpus, backed by Qdrant.

FLOW:
  index:  docs -> embed (fastembed) -> upsert into Qdrant
  search: query -> embed -> nearest-neighbour lookup in Qdrant -> ranked docs
  ask:    search -> build context -> synthesize an answer

GENERATION: by default we return an EXTRACTIVE answer (the best-matching passage)
so the stack runs fully offline with no LLM. If OLLAMA_URL is set, we call a local
Ollama model to generate a grounded answer from the retrieved context - real RAG,
still 100% local.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from data_platform.ai import embedding
from data_platform.ai.documents import build_corpus

COLLECTION = "knowledge_base"


@lru_cache(maxsize=1)
def get_client():
    """Qdrant client (cached). URL from QDRANT_URL (default the compose service)."""
    from qdrant_client import QdrantClient

    return QdrantClient(url=os.environ.get("QDRANT_URL", "http://qdrant:6333"))


def index_corpus(recreate: bool = True) -> int:
    """Build the corpus, embed it, and (re)load it into Qdrant. Returns doc count."""
    from qdrant_client.models import Distance, PointStruct, VectorParams

    client = get_client()
    docs = build_corpus()
    vectors = embedding.embed([d["text"] for d in docs])

    if recreate:
        client.recreate_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(size=embedding.EMBED_DIM, distance=Distance.COSINE),
        )

    points = [
        PointStruct(id=i, vector=vectors[i], payload=docs[i]) for i in range(len(docs))
    ]
    client.upsert(collection_name=COLLECTION, points=points)
    return len(docs)


def search(query: str, top_k: int = 5) -> list[dict[str, Any]]:
    """Semantic search: return the top_k most relevant documents with scores."""
    client = get_client()
    hits = client.query_points(
        collection_name=COLLECTION,
        query=embedding.embed_one(query),
        limit=top_k,
        with_payload=True,
    ).points
    results = []
    for h in hits:
        payload = h.payload or {}
        results.append(
            {
                "score": round(float(h.score), 4),
                "title": payload.get("title"),
                "text": payload.get("text"),
                "source": payload.get("source"),
                "doc_type": payload.get("doc_type"),
            }
        )
    return results


def _synthesize(query: str, contexts: list[dict[str, Any]]) -> str:
    """Produce an answer from retrieved context.

    Uses a local Ollama model if OLLAMA_URL is set; otherwise returns the best
    matching passage (extractive) so the stack works with no LLM installed.
    """
    if not contexts:
        return "I couldn't find anything relevant in the knowledge base."

    ollama_url = os.environ.get("OLLAMA_URL")
    if ollama_url:
        import requests

        context_block = "\n\n".join(f"- {c['title']}: {c['text']}" for c in contexts)
        prompt = (
            "Answer the question using ONLY the context below. If the answer isn't "
            f"there, say so.\n\nContext:\n{context_block}\n\nQuestion: {query}\nAnswer:"
        )
        resp = requests.post(
            f"{ollama_url}/api/generate",
            json={
                "model": os.environ.get("OLLAMA_MODEL", "llama3.2"),
                "prompt": prompt,
                "stream": False,
            },
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json().get("response", "").strip()

    # Extractive fallback: the top passage is the answer.
    return contexts[0]["text"]


def ask(query: str, top_k: int = 4) -> dict[str, Any]:
    """RAG: retrieve the top_k passages, then synthesize a grounded answer."""
    contexts = search(query, top_k=top_k)
    answer = _synthesize(query, contexts)
    generator = "ollama" if os.environ.get("OLLAMA_URL") else "extractive"
    return {
        "question": query,
        "answer": answer,
        "generator": generator,
        "sources": [c["title"] for c in contexts],
        "contexts": contexts,
    }
