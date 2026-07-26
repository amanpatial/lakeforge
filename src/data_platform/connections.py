"""Connection factories for PostgreSQL and MinIO (S3).

These are thin helpers, not heavy abstractions. In data engineering you want
connection logic in ONE place so credentials, retries, and endpoints are
consistent across ingestion jobs, transformations, tests, and the API.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import boto3
from botocore.client import Config as BotoConfig
from sqlalchemy import create_engine

from data_platform.config import Settings, get_settings

if TYPE_CHECKING:  # pragma: no cover - typing only
    from mypy_boto3_s3.client import S3Client
    from sqlalchemy.engine import Engine


def get_postgres_engine(settings: Settings | None = None) -> "Engine":
    """Create a SQLAlchemy engine for PostgreSQL.

    `pool_pre_ping=True` transparently checks a connection is alive before use,
    which prevents "server closed the connection unexpectedly" errors after the
    database restarts - a common pain point in long-running data services.
    """
    settings = settings or get_settings()
    return create_engine(settings.postgres_dsn, pool_pre_ping=True, future=True)


def get_s3_client(settings: Settings | None = None) -> "S3Client":
    """Create a boto3 S3 client pointed at MinIO.

    MinIO speaks the S3 API, so the SAME boto3 code works against AWS S3 later.
    Key details for S3-compatible stores:
      * endpoint_url must point at MinIO (not AWS).
      * signature_version 's3v4' is required by MinIO.
      * path-style addressing avoids DNS/virtual-host bucket issues locally.
    """
    settings = settings or get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.minio_url,
        aws_access_key_id=settings.minio_root_user,
        aws_secret_access_key=settings.minio_root_password,
        region_name=settings.minio_region,
        config=BotoConfig(signature_version="s3v4", s3={"addressing_style": "path"}),
    )
