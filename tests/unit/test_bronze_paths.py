"""Unit tests for the Bronze path + S3A config helpers.

These are pure-python (no Spark/Java), so they run in the lean dev venv and pin
the raw->bronze layout contract that the Spark job depends on.
"""

from __future__ import annotations

from data_platform.processing.bronze_paths import (
    POSTGRES_TABLES,
    RAW_POSTGRES_SOURCE,
    bronze_files_uri,
    bronze_postgres_uri,
    raw_csv_uri,
    raw_table_uri,
    s3a_conf,
)


def test_postgres_tables_are_the_expected_four():
    assert POSTGRES_TABLES == ["customers", "products", "orders", "order_items"]


def test_raw_table_uri_uses_hive_partition_layout():
    uri = raw_table_uri("raw", "orders", "2026-07-26")
    assert uri == (
        "s3a://raw/postgres_ecommerce/orders/ingest_date=2026-07-26/orders.jsonl"
    )


def test_raw_csv_uri_layout():
    uri = raw_csv_uri("raw", "marketing_campaigns", "2026-07-26", "marketing_campaigns.csv")
    assert uri == (
        "s3a://raw/files/marketing_campaigns/ingest_date=2026-07-26/marketing_campaigns.csv"
    )


def test_bronze_uris():
    assert bronze_postgres_uri("bronze", "customers") == (
        f"s3a://bronze/{RAW_POSTGRES_SOURCE}/customers"
    )
    assert bronze_files_uri("bronze", "marketing_campaigns") == (
        "s3a://bronze/files/marketing_campaigns"
    )


def test_s3a_conf_prepends_scheme_and_sets_minio_flags():
    conf = s3a_conf("minio:9000", "user", "secret")
    assert conf["spark.hadoop.fs.s3a.endpoint"] == "http://minio:9000"
    assert conf["spark.hadoop.fs.s3a.path.style.access"] == "true"
    assert conf["spark.hadoop.fs.s3a.connection.ssl.enabled"] == "false"
    assert conf["spark.hadoop.fs.s3a.access.key"] == "user"
    assert conf["spark.hadoop.fs.s3a.secret.key"] == "secret"
    assert conf["spark.sql.sources.partitionOverwriteMode"] == "dynamic"


def test_s3a_conf_keeps_existing_scheme():
    conf = s3a_conf("http://minio:9000", "user", "secret")
    assert conf["spark.hadoop.fs.s3a.endpoint"] == "http://minio:9000"
