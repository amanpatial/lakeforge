"""Silver builder (Phase 5): Bronze Parquet -> Silver Iceberg tables.

WHAT SILVER IS:
  * The second medallion tier: CLEANED and TYPED data. We take Bronze (raw shape,
    everything inferred/stringly-typed) and produce trustworthy, well-typed tables
    an analyst can rely on - proper timestamps, decimal money, derived measures.

WHY ICEBERG (the point of this phase):
  * Bronze is a pile of Parquet files. Iceberg adds a TABLE FORMAT on top: atomic
    commits (ACID), snapshots + time travel, safe schema evolution, and HIDDEN
    partitioning (you partition by `months(order_ts)` without analysts needing to
    know the physical layout). The catalog tracks the current metadata pointer.

Run (inside the spark container):
  /opt/spark/bin/spark-submit --master 'local[*]' \
      /opt/app/spark/jobs/build_silver.py --ingest-date 2026-07-26
"""

from __future__ import annotations

import argparse
import os
from datetime import datetime, timezone

from data_platform.processing.bronze_paths import bronze_postgres_uri, s3a_conf
from data_platform.processing.iceberg_catalog import (
    CATALOG,
    NAMESPACE_SILVER,
    iceberg_spark_conf,
    jdbc_uri,
    silver_table,
)


def build_spark(app_name: str = "build_silver"):
    """SparkSession wired to MinIO (S3A) AND the Iceberg JDBC catalog."""
    from pyspark.sql import SparkSession

    conf = s3a_conf(
        os.environ.get("MINIO_ENDPOINT", "minio:9000"),
        os.environ.get("MINIO_ROOT_USER", "minioadmin"),
        os.environ.get("MINIO_ROOT_PASSWORD", "minioadmin"),
    )
    conf.update(
        iceberg_spark_conf(
            catalog_jdbc_uri=jdbc_uri(
                os.environ.get("POSTGRES_HOST", "postgres"),
                os.environ.get("POSTGRES_PORT", "5432"),
                os.environ.get("ICEBERG_CATALOG_DB", "iceberg"),
            ),
            jdbc_user=os.environ.get("POSTGRES_USER", "platform"),
            jdbc_password=os.environ.get("POSTGRES_PASSWORD", "platform_pass"),
            warehouse=f"s3a://{os.environ.get('BUCKET_WAREHOUSE', 'warehouse')}",
        )
    )
    builder = SparkSession.builder.appName(app_name)
    for key, value in conf.items():
        builder = builder.config(key, value)
    return builder.getOrCreate()


# ---- Per-table cleaning/typing. Each returns a well-typed DataFrame. ----------
# Bronze stored money + timestamps as STRINGS (JSONL has no decimal/timestamp),
# so Silver's job is to cast them to real types and derive measures.


def _customers(df):
    from pyspark.sql import functions as F

    return (
        df.select(
            F.col("customer_id").cast("long"),
            F.col("first_name").cast("string"),
            F.col("last_name").cast("string"),
            F.col("email").cast("string"),
            F.col("phone").cast("string"),
            F.col("city").cast("string"),
            F.col("country").cast("string"),
            F.to_timestamp("signup_date").alias("signup_date"),
            F.to_timestamp("created_at").alias("created_at"),
            F.to_timestamp("updated_at").alias("updated_at"),
        )
        .where(F.col("customer_id").isNotNull() & F.col("email").isNotNull())
        .dropDuplicates(["customer_id"])
    )


def _products(df):
    from pyspark.sql import functions as F

    return (
        df.select(
            F.col("product_id").cast("long"),
            F.col("sku").cast("string"),
            F.col("name").cast("string"),
            F.col("category").cast("string"),
            F.col("unit_price").cast("decimal(10,2)"),
            F.to_timestamp("created_at").alias("created_at"),
        )
        .where(F.col("product_id").isNotNull())
        .dropDuplicates(["product_id"])
    )


def _orders(df):
    from pyspark.sql import functions as F

    return (
        df.select(
            F.col("order_id").cast("long"),
            F.col("customer_id").cast("long"),
            F.col("order_status").cast("string"),
            F.to_timestamp("order_ts").alias("order_ts"),
            F.col("currency").cast("string"),
            F.to_timestamp("created_at").alias("created_at"),
            F.to_timestamp("updated_at").alias("updated_at"),
        )
        .where(F.col("order_id").isNotNull())
        .dropDuplicates(["order_id"])
    )


def _order_items(df):
    from pyspark.sql import functions as F

    qty = F.col("quantity").cast("int")
    price = F.col("unit_price").cast("decimal(10,2)")
    return (
        df.select(
            F.col("order_item_id").cast("long"),
            F.col("order_id").cast("long"),
            F.col("product_id").cast("long"),
            qty.alias("quantity"),
            price.alias("unit_price"),
            # Derived measure: line total, computed once here so every consumer agrees.
            (qty * price).cast("decimal(12,2)").alias("line_total"),
        )
        .where(F.col("order_item_id").isNotNull())
        .dropDuplicates(["order_item_id"])
    )


# table -> (transform fn, optional Iceberg partition transform expression)
TRANSFORMS = {
    "customers": (_customers, None),
    "products": (_products, None),
    "orders": (_orders, "months(order_ts)"),  # hidden partitioning demo
    "order_items": (_order_items, None),
}


def build_table(spark, table: str, bronze_bucket: str, ingest_date: str) -> int:
    from pyspark.sql import functions as F

    transform, partition_expr = TRANSFORMS[table]
    bronze = spark.read.parquet(bronze_postgres_uri(bronze_bucket, table))
    # Read only the requested Bronze batch (partition pruning on _ingest_date).
    bronze = bronze.where(F.col("_ingest_date") == F.lit(ingest_date).cast("date"))
    silver = transform(bronze).withColumn("_silver_loaded_at", F.current_timestamp())

    view = f"tmp_{table}"
    silver.createOrReplaceTempView(view)
    fqtn = silver_table(table)
    partition_clause = f"PARTITIONED BY ({partition_expr})" if partition_expr else ""
    # CTAS is atomic in Iceberg: the table flips to the new data in one commit.
    spark.sql(
        f"CREATE OR REPLACE TABLE {fqtn} USING iceberg {partition_clause} "
        f"AS SELECT * FROM {view}"
    )
    count = spark.table(fqtn).count()
    suffix = f" (partitioned by {partition_expr})" if partition_expr else ""
    print(f"[silver] {fqtn}: {count} rows{suffix}")
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Silver Iceberg tables from Bronze.")
    parser.add_argument(
        "--ingest-date",
        default=datetime.now(timezone.utc).date().isoformat(),
        help="Bronze partition date to process (YYYY-MM-DD). Defaults to today (UTC).",
    )
    args = parser.parse_args()
    bronze_bucket = os.environ.get("BUCKET_BRONZE", "bronze")

    spark = build_spark()
    spark.sparkContext.setLogLevel("WARN")
    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {CATALOG}.{NAMESPACE_SILVER}")
    print(f"Building Silver (Iceberg) for ingest_date={args.ingest_date}")

    total = 0
    for table in TRANSFORMS:
        total += build_table(spark, table, bronze_bucket, args.ingest_date)

    print(f"Silver build complete. Total rows across tables: {total}")
    print(f"Query them via the '{CATALOG}' catalog, e.g. SELECT * FROM {silver_table('orders')}")
    spark.stop()


if __name__ == "__main__":
    main()
