"""FastAPI serving layer (Phase 8).

Serves the curated Gold marts (and streaming Bronze) as a REST API. Reads the
Iceberg tables DIRECTLY with PyIceberg + DuckDB - no Spark at query time - so the
serving path is lightweight and decoupled from the batch/stream engines.
"""
