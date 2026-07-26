"""Streaming ingestion (Phase 7): Kafka -> Bronze Iceberg with Structured Streaming.

WHAT THIS DEMONSTRATES:
  * Kafka is the durable, replayable RAW log (the "source of truth" buffer).
  * Spark Structured Streaming reads the topic and MATERIALIZES it into a Bronze
    Iceberg table (append-only), with a CHECKPOINT so re-runs are exactly-once
    (no duplicates, no gaps) and resume from the last committed Kafka offset.

BATCH vs STREAM (the key idea):
  Structured Streaming treats a stream as an UNBOUNDED TABLE. The SAME DataFrame
  API you use for batch works here; you just readStream / writeStream. We use the
  `availableNow` trigger so this job drains whatever is currently in the topic and
  then STOPS - perfect for a verifiable lab run. Flip to a processingTime trigger
  (see bottom) to run it continuously.

Run (inside the spark container, after producing events):
  /opt/spark/bin/spark-submit --master 'local[*]' \
      /opt/app/spark/jobs/stream_clickstream_bronze.py
"""

from __future__ import annotations

import os

# s3a + iceberg config also come from /opt/spark/conf/spark-defaults.conf, but we
# set them programmatically too so the job is self-contained (portable to a
# cluster with a plain --master change).
from data_platform.processing.bronze_paths import s3a_conf
from data_platform.processing.iceberg_catalog import (
    CATALOG,
    iceberg_spark_conf,
    jdbc_uri,
)

NAMESPACE_BRONZE = "bronze"
TABLE = "clickstream_events"
FQTN = f"{CATALOG}.{NAMESPACE_BRONZE}.{TABLE}"


def build_spark(app_name: str = "stream_clickstream_bronze"):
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


def event_schema():
    """Schema of the JSON payload produced by data_platform.streaming.producer."""
    from pyspark.sql.types import (
        LongType,
        StringType,
        StructField,
        StructType,
    )

    return StructType(
        [
            StructField("event_id", StringType()),
            StructField("event_ts", StringType()),  # ISO8601 string -> cast below
            StructField("event_type", StringType()),
            StructField("user_id", LongType()),
            StructField("session_id", StringType()),
            StructField("product_id", LongType()),
            StructField("url", StringType()),
            StructField("device", StringType()),
        ]
    )


def main() -> None:
    from pyspark.sql import functions as F

    bootstrap = os.environ.get("KAFKA_BOOTSTRAP", "kafka:29092")
    topic = os.environ.get("KAFKA_TOPIC_CLICKSTREAM", "clickstream_events")
    warehouse = os.environ.get("BUCKET_WAREHOUSE", "warehouse")
    checkpoint = f"s3a://{warehouse}/_checkpoints/{NAMESPACE_BRONZE}_{TABLE}"

    spark = build_spark()
    spark.sparkContext.setLogLevel("WARN")

    # Bronze namespace + table must exist before streaming appends into it.
    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {CATALOG}.{NAMESPACE_BRONZE}")
    spark.sql(
        f"""
        CREATE TABLE IF NOT EXISTS {FQTN} (
            event_id string,
            event_ts timestamp,
            event_type string,
            user_id bigint,
            session_id string,
            product_id bigint,
            url string,
            device string,
            _source string,
            _kafka_partition int,
            _kafka_offset bigint,
            _ingest_ts timestamp
        ) USING iceberg
        PARTITIONED BY (days(event_ts))
        """
    )

    print(f"Streaming from Kafka topic '{topic}' @ {bootstrap} -> {FQTN}")

    raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", bootstrap)
        .option("subscribe", topic)
        .option("startingOffsets", "earliest")
        .load()
    )

    parsed = (
        raw.select(
            F.from_json(F.col("value").cast("string"), event_schema()).alias("e"),
            F.col("partition").alias("_kafka_partition"),
            F.col("offset").alias("_kafka_offset"),
        )
        .select(
            F.col("e.event_id"),
            F.to_timestamp("e.event_ts").alias("event_ts"),
            F.col("e.event_type"),
            F.col("e.user_id"),
            F.col("e.session_id"),
            F.col("e.product_id"),
            F.col("e.url"),
            F.col("e.device"),
            F.lit("kafka").alias("_source"),
            F.col("_kafka_partition"),
            F.col("_kafka_offset"),
            F.current_timestamp().alias("_ingest_ts"),
        )
    )

    query = (
        parsed.writeStream.format("iceberg")
        .outputMode("append")
        .option("checkpointLocation", checkpoint)
        # availableNow: process everything currently in the topic, then stop.
        .trigger(availableNow=True)
        .toTable(FQTN)
    )
    query.awaitTermination()

    total = spark.table(FQTN).count()
    print(f"Stream batch complete. {FQTN} now has {total} rows.")
    spark.stop()


if __name__ == "__main__":
    # To run CONTINUOUSLY instead of draining once, replace the trigger above with:
    #   .trigger(processingTime="10 seconds")
    # and remove the .count() afterwards (the query never terminates on its own).
    main()
