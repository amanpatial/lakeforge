"""Unit tests for the Iceberg catalog/config helpers (pure, no Spark)."""

from __future__ import annotations

from data_platform.processing.iceberg_catalog import (
    CATALOG,
    iceberg_spark_conf,
    jdbc_uri,
    silver_table,
)


def test_silver_table_fqtn():
    assert silver_table("orders") == "lakehouse.silver.orders"
    assert silver_table("customers", catalog="lh", namespace="s") == "lh.s.customers"


def test_jdbc_uri():
    assert jdbc_uri("postgres", 5432, "iceberg") == "jdbc:postgresql://postgres:5432/iceberg"
    assert jdbc_uri("h", "5432", "db") == "jdbc:postgresql://h:5432/db"


def test_iceberg_spark_conf_registers_jdbc_catalog():
    conf = iceberg_spark_conf(
        catalog_jdbc_uri="jdbc:postgresql://postgres:5432/iceberg",
        jdbc_user="platform",
        jdbc_password="secret",
        warehouse="s3a://warehouse",
    )
    prefix = f"spark.sql.catalog.{CATALOG}"
    assert conf["spark.sql.extensions"] == (
        "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions"
    )
    assert conf[prefix] == "org.apache.iceberg.spark.SparkCatalog"
    assert conf[f"{prefix}.type"] == "jdbc"
    assert conf[f"{prefix}.uri"] == "jdbc:postgresql://postgres:5432/iceberg"
    assert conf[f"{prefix}.jdbc.user"] == "platform"
    assert conf[f"{prefix}.jdbc.password"] == "secret"
    assert conf[f"{prefix}.warehouse"] == "s3a://warehouse"
    assert conf[f"{prefix}.io-impl"] == "org.apache.iceberg.hadoop.HadoopFileIO"


def test_iceberg_spark_conf_respects_custom_catalog_name():
    conf = iceberg_spark_conf("uri", "u", "p", "s3a://w", catalog="lakehouse2")
    assert conf["spark.sql.catalog.lakehouse2"] == "org.apache.iceberg.spark.SparkCatalog"
