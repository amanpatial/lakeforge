"""Local text embeddings via fastembed (ONNX).

We use BAAI/bge-small-en-v1.5 (384-dim): small, fast, and good quality. fastembed
runs it with onnxruntime - no PyTorch, no GPU, no cloud API. The model is
downloaded once and cached (FASTEMBED_CACHE_PATH).
"""

from __future__ import annotations

import os
from functools import lru_cache

MODEL_NAME = "BAAI/bge-small-en-v1.5"
EMBED_DIM = 384


@lru_cache(maxsize=1)
def _model():
    """Load (once) the fastembed model; cached for the process."""
    from fastembed import TextEmbedding

    cache_dir = os.environ.get("FASTEMBED_CACHE_PATH")
    return TextEmbedding(model_name=MODEL_NAME, cache_dir=cache_dir)


def embed(texts: list[str]) -> list[list[float]]:
    """Embed a list of texts into 384-dim vectors (as plain Python lists)."""
    return [vec.tolist() for vec in _model().embed(texts)]


def embed_one(text: str) -> list[float]:
    """Embed a single text (e.g. a search query)."""
    return embed([text])[0]
