"""Pure path + S3A configuration helpers for the Bronze Spark job.

Kept dependency-free (stdlib only) on purpose - see the package docstring.
The Spark job (spark/jobs/build_bronze.py) imports these so the URI/layout
rules have ONE definition, exercised by both the job and the unit tests.
"""

from __future__ import annotations

# Raw-zone source name used when landing the Postgres tables (Phase 2).
RAW_POSTGRES_SOURCE = "postgres_ecommerce"

# The Postgres tables we promote from raw into Bronze.
POSTGRES_TABLES = ["customers", "products", "orders", "order_items"]


def raw_table_uri(raw_bucket: str, table: str, ingest_date: str) -> str:
    """s3a URI of a landed Postgres table's JSONL for a given ingestion date."""
    return (
        f"s3a://{raw_bucket}/{RAW_POSTGRES_SOURCE}/{table}"
        f"/ingest_date={ingest_date}/{table}.jsonl"
    )


def raw_csv_uri(raw_bucket: str, dataset: str, ingest_date: str, filename: str) -> str:
    """s3a URI of a landed CSV file source for a given ingestion date."""
    return f"s3a://{raw_bucket}/files/{dataset}/ingest_date={ingest_date}/{filename}"


def bronze_postgres_uri(bronze_bucket: str, table: str) -> str:
    """Bronze output location for a Postgres table (partitioned by _ingest_date)."""
    return f"s3a://{bronze_bucket}/{RAW_POSTGRES_SOURCE}/{table}"


def bronze_files_uri(bronze_bucket: str, dataset: str) -> str:
    """Bronze output location for a file-based dataset."""
    return f"s3a://{bronze_bucket}/files/{dataset}"


def s3a_conf(endpoint: str, access_key: str, secret_key: str) -> dict[str, str]:
    """Spark/Hadoop settings to talk to MinIO (S3-compatible) over the S3A client.

    Notes for MinIO specifically:
      * path-style access (bucket in the PATH, not the host) - MinIO doesn't do
        virtual-host style buckets by default.
      * SSL disabled - local MinIO serves plain HTTP.
      * SimpleAWSCredentialsProvider - static access/secret key auth.
      * dynamic partitionOverwriteMode - overwrite only the partitions we write,
        leaving other ingest_date partitions untouched (idempotent re-runs).
    """
    scheme = "http" if not endpoint.startswith("http") else ""
    endpoint_url = endpoint if endpoint.startswith("http") else f"{scheme}://{endpoint}"
    return {
        "spark.hadoop.fs.s3a.endpoint": endpoint_url,
        "spark.hadoop.fs.s3a.access.key": access_key,
        "spark.hadoop.fs.s3a.secret.key": secret_key,
        "spark.hadoop.fs.s3a.path.style.access": "true",
        "spark.hadoop.fs.s3a.connection.ssl.enabled": "false",
        "spark.hadoop.fs.s3a.impl": "org.apache.hadoop.fs.s3a.S3AFileSystem",
        "spark.hadoop.fs.s3a.aws.credentials.provider": (
            "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider"
        ),
        "spark.sql.sources.partitionOverwriteMode": "dynamic",
    }
