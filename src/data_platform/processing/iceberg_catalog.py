"""Pure Iceberg catalog + naming helpers for the Silver Spark job.

Dependency-free (stdlib only) so it is unit-testable in the lean dev venv and
importable inside the Spark container via PYTHONPATH.

WHAT A CATALOG IS (the key Iceberg concept):
  Iceberg separates three concerns:
    * STORAGE   - the data + metadata files (Parquet + manifests) in MinIO.
    * CATALOG   - a service/DB that tracks, per table, WHERE the current metadata
                  file lives. This pointer swap is what makes commits atomic.
    * COMPUTE   - Spark, which reads/writes files and asks the catalog to commit.
  We use a JDBC catalog backed by Postgres: the catalog's bookkeeping (a couple
  of small tables) lives in a dedicated `iceberg` database, while all real data
  lives in the `warehouse` bucket on MinIO.
"""

from __future__ import annotations

# Catalog name Spark will address tables through: e.g. lakehouse.silver.orders
CATALOG = "lakehouse"

# Medallion namespaces (databases) inside the catalog.
NAMESPACE_SILVER = "silver"


def silver_table(name: str, catalog: str = CATALOG, namespace: str = NAMESPACE_SILVER) -> str:
    """Fully-qualified Iceberg identifier for a Silver table."""
    return f"{catalog}.{namespace}.{name}"


def jdbc_uri(host: str, port: int | str, database: str) -> str:
    """Postgres JDBC URI for the Iceberg JDBC catalog backend."""
    return f"jdbc:postgresql://{host}:{port}/{database}"


def iceberg_spark_conf(
    catalog_jdbc_uri: str,
    jdbc_user: str,
    jdbc_password: str,
    warehouse: str,
    catalog: str = CATALOG,
) -> dict[str, str]:
    """Spark settings that register a JDBC-backed Iceberg catalog.

    Notes:
      * IcebergSparkSessionExtensions enables Iceberg SQL (MERGE, time travel,
        ALTER TABLE ... ADD COLUMN, CALL procedures, etc.).
      * type=jdbc stores the table pointers in a relational DB (our Postgres).
      * HadoopFileIO reuses the S3A client (hadoop-aws jars) we already ship, so
        Iceberg reads/writes the MinIO warehouse with the same fs.s3a.* config.
    """
    prefix = f"spark.sql.catalog.{catalog}"
    return {
        "spark.sql.extensions": (
            "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions"
        ),
        prefix: "org.apache.iceberg.spark.SparkCatalog",
        f"{prefix}.type": "jdbc",
        f"{prefix}.uri": catalog_jdbc_uri,
        f"{prefix}.jdbc.user": jdbc_user,
        f"{prefix}.jdbc.password": jdbc_password,
        f"{prefix}.warehouse": warehouse,
        f"{prefix}.io-impl": "org.apache.iceberg.hadoop.HadoopFileIO",
    }
