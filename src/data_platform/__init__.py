"""data_platform - shared library for the Enterprise Data Platform.

This package is intentionally small in Phase 0. It provides:
  - `config`: a single, typed source of truth for environment configuration.
  - `connections`: thin factory helpers to reach PostgreSQL and MinIO.

Later phases add ingestion, transformation, and serving helpers here.
"""

__version__ = "0.1.0"
