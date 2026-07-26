# =============================================================================
# API image (Phase 8): FastAPI serving layer over the Iceberg lakehouse.
# =============================================================================
# Reads Gold + Bronze Iceberg tables directly with PyIceberg + DuckDB, so no
# Spark/JVM is needed in this image - it stays small and starts fast.
# =============================================================================
FROM python:3.11-slim

WORKDIR /opt/app

# Install the shared package with the `api` extra. We copy only what's needed to
# build+install the package first (better layer caching), then the source.
COPY pyproject.toml README.md ./
COPY src ./src

# The API also hosts the Phase 10 RAG endpoints, so it carries the `ai` extra
# (fastembed for local embeddings + qdrant-client). fastembed is ONNX-based
# (no torch), keeping the image reasonable.
RUN pip install --no-cache-dir -e ".[api,ai]"

EXPOSE 8000

# Reload is off by default (production-like); mount + override for live reload.
CMD ["uvicorn", "data_platform.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
