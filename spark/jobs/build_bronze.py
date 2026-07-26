"""Bronze builder (Phase 4): raw zone -> Bronze layer with Apache Spark.

WHAT BRONZE IS:
  * The first REFINED tier of the medallion architecture. We take the raw,
    immutable landings (JSONL/CSV in the `raw` bucket) and rewrite them into an
    analytics-friendly COLUMNAR format (Parquet), partitioned and with audit
    columns. We do NOT do heavy business cleaning here - that's Silver.

WHY SPARK:
  * Distributed, in-memory processing engine. It reads many files in parallel,
    infers/applies schema, and writes partitioned columnar output. The same
    code scales from a laptop (local[*]) to a cluster (--master ...) unchanged.

Run (inside the spark container):
  /opt/spark/bin/spark-submit --master 'local[*]' \
      /opt/app/spark/jobs/build_bronze.py --ingest-date 2026-07-26
"""

from __future__ import annotations

import argparse
import os
from datetime import datetime, timezone

# Pure helpers live in the shared package (importable via PYTHONPATH=/opt/app/src).
from data_platform.processing.bronze_paths import (
    POSTGRES_TABLES,
    RAW_POSTGRES_SOURCE,
    bronze_files_uri,
    bronze_postgres_uri,
    raw_csv_uri,
    raw_table_uri,
    s3a_conf,
)


def build_spark(app_name: str = "build_bronze"):
    """Create a SparkSession wired to talk to MinIO via S3A."""
    from pyspark.sql import SparkSession

    conf = s3a_conf(
        os.environ.get("MINIO_ENDPOINT", "minio:9000"),
        os.environ.get("MINIO_ROOT_USER", "minioadmin"),
        os.environ.get("MINIO_ROOT_PASSWORD", "minioadmin"),
    )
    builder = SparkSession.builder.appName(app_name)
    for key, value in conf.items():
        builder = builder.config(key, value)
    return builder.getOrCreate()


def _add_audit_columns(df, ingest_date: str, source: str):
    """Attach lineage columns every Bronze row should carry."""
    from pyspark.sql import functions as F

    return (
        df.withColumn("_source", F.lit(source))
        .withColumn("_ingest_date", F.lit(ingest_date))
        .withColumn("_bronze_loaded_at", F.lit(datetime.now(timezone.utc).isoformat()))
    )


def _write_bronze(df, output_uri: str) -> None:
    """Write partitioned, compressed Parquet.

    OPTIMIZATION NOTES:
      * coalesce(1): our data is small; one file per partition avoids the
        "small files problem" (thousands of tiny files kill query performance).
        At real scale you'd tune this (repartition to a target file size).
      * Parquet + snappy: columnar + compressed = fast scans and less I/O.
      * partitionBy(_ingest_date) + dynamic overwrite: re-running one date only
        rewrites that date's partition.
    """
    (
        df.coalesce(1)
        .write.mode("overwrite")
        .partitionBy("_ingest_date")
        .parquet(output_uri)
    )


def process_postgres_table(spark, table, raw_bucket, bronze_bucket, ingest_date) -> int:
    df = spark.read.json(raw_table_uri(raw_bucket, table, ingest_date))
    bronze = _add_audit_columns(df, ingest_date, RAW_POSTGRES_SOURCE)
    count = bronze.count()
    _write_bronze(bronze, bronze_postgres_uri(bronze_bucket, table))
    print(f"[bronze] {table}: {count} rows -> {bronze_postgres_uri(bronze_bucket, table)}")
    return count


def process_marketing_csv(spark, raw_bucket, bronze_bucket, ingest_date) -> int:
    uri = raw_csv_uri(raw_bucket, "marketing_campaigns", ingest_date, "marketing_campaigns.csv")
    df = spark.read.option("header", "true").option("inferSchema", "true").csv(uri)
    bronze = _add_audit_columns(df, ingest_date, "files")
    count = bronze.count()
    _write_bronze(bronze, bronze_files_uri(bronze_bucket, "marketing_campaigns"))
    print(f"[bronze] marketing_campaigns: {count} rows")
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Bronze layer from raw.")
    parser.add_argument(
        "--ingest-date",
        default=datetime.now(timezone.utc).date().isoformat(),
        help="Raw partition date to process (YYYY-MM-DD). Defaults to today (UTC).",
    )
    args = parser.parse_args()

    raw_bucket = os.environ.get("BUCKET_RAW", "raw")
    bronze_bucket = os.environ.get("BUCKET_BRONZE", "bronze")

    spark = build_spark()
    spark.sparkContext.setLogLevel("WARN")
    print(f"Building Bronze for ingest_date={args.ingest_date}")

    total = 0
    for table in POSTGRES_TABLES:
        total += process_postgres_table(spark, table, raw_bucket, bronze_bucket, args.ingest_date)
    try:
        process_marketing_csv(spark, raw_bucket, bronze_bucket, args.ingest_date)
    except Exception as exc:  # noqa: BLE001 - CSV is optional; warn and continue.
        print(f"[bronze] WARNING: skipped marketing_campaigns CSV: {exc}")

    print(f"Bronze build complete. Total Postgres rows written: {total}")
    spark.stop()


if __name__ == "__main__":
    main()
