"""Typed configuration for the data platform.

WHY a typed config object instead of reading os.environ everywhere:
  * One place defines every setting, its default, and its type.
  * Typos in variable names fail fast instead of returning None.
  * Airflow, Spark, the API, and tests all import the SAME settings, so there
    is no drift between components.

We use pydantic-settings, which reads from environment variables (and a .env
file for local dev) and validates types automatically.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All platform configuration, loaded from env vars / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # ignore unrelated env vars instead of erroring
    )

    # ---- PostgreSQL ----
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "platform"
    postgres_user: str = "platform"
    postgres_password: str = "platform_pass"

    # ---- MinIO / S3 ----
    minio_endpoint: str = "localhost:9000"
    minio_root_user: str = "minioadmin"
    minio_root_password: str = "minioadmin"
    minio_region: str = "us-east-1"

    # ---- Bucket layout (medallion architecture) ----
    bucket_raw: str = "raw"
    bucket_bronze: str = "bronze"
    bucket_silver: str = "silver"
    bucket_gold: str = "gold"
    # Iceberg warehouse root (holds Iceberg table data + metadata files).
    bucket_warehouse: str = "warehouse"

    # ---- Iceberg catalog (Phase 5) ----
    iceberg_catalog_db: str = "iceberg"

    # ---- Kafka (Phase 7) ----
    # host tools use the EXTERNAL listener; in-network services the INTERNAL one.
    kafka_bootstrap_host: str = "localhost:9092"
    kafka_bootstrap_internal: str = "kafka:29092"
    kafka_topic_clickstream: str = "clickstream_events"

    @property
    def postgres_dsn(self) -> str:
        """SQLAlchemy-style connection string for PostgreSQL."""
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def minio_url(self) -> str:
        """HTTP endpoint URL for the MinIO S3 API."""
        return f"http://{self.minio_endpoint}"

    @property
    def iceberg_catalog_uri(self) -> str:
        """SQLAlchemy URI for the Iceberg JDBC catalog DB (used by PyIceberg)."""
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.iceberg_catalog_db}"
        )

    @property
    def all_buckets(self) -> list[str]:
        """Every bucket the platform provisions, handy for setup + health checks."""
        return [
            self.bucket_raw,
            self.bucket_bronze,
            self.bucket_silver,
            self.bucket_gold,
            self.bucket_warehouse,
        ]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance.

    Caching means the .env file is parsed once per process, and every caller
    shares the same immutable configuration object.
    """
    return Settings()
