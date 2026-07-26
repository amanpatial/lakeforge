"""Lakehouse access for the API: PyIceberg (catalog + scan) + DuckDB (analytics).

WHY THIS DESIGN (no Spark at query time):
  * PyIceberg reads the SAME JDBC catalog Spark writes (the `iceberg` Postgres DB)
    and the SAME data files in MinIO - but from pure Python. The API therefore
    does NOT need Spark/Thrift running to serve queries.
  * PyIceberg gives us catalog access + predicate/column PUSHDOWN into a scan
    (only the needed files/columns are read). We materialize the scan to an Arrow
    table, then use DuckDB for in-process SQL (joins, group-bys) over Arrow.
  * At lab scale this is fast and simple. At larger scale you'd push more work
    down (Trino/Spark) or pre-aggregate in Gold.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from data_platform.config import Settings, get_settings

CATALOG_NAME = "lakehouse"


@lru_cache(maxsize=1)
def get_catalog(settings: Settings | None = None):
    """Build (once) a PyIceberg SqlCatalog pointed at our JDBC catalog + MinIO.

    Interoperates with the tables Spark created: same catalog DB, same warehouse.
    """
    from pyiceberg.catalog.sql import SqlCatalog

    settings = settings or get_settings()
    return SqlCatalog(
        CATALOG_NAME,
        **{
            "uri": settings.iceberg_catalog_uri,
            "s3.endpoint": settings.minio_url,
            "s3.access-key-id": settings.minio_root_user,
            "s3.secret-access-key": settings.minio_root_password,
            "s3.region": settings.minio_region,
            "s3.path-style-access": "true",
        },
    )


def load_arrow(
    identifier: str,
    *,
    columns: tuple[str, ...] | None = None,
    row_filter: str = "",
    limit: int | None = None,
):
    """Scan an Iceberg table into an Arrow table with optional pushdown.

    `identifier` is namespace-qualified, e.g. "gold.dim_products".
    """
    from pyiceberg.expressions import AlwaysTrue

    table = get_catalog().load_table(identifier)
    scan = table.scan(
        row_filter=row_filter if row_filter else AlwaysTrue(),
        selected_fields=columns or ("*",),
        limit=limit,
    )
    return scan.to_arrow()


def query(sql: str, tables: dict[str, Any]) -> list[dict]:
    """Run DuckDB SQL over one or more Arrow tables; return rows as dicts.

    `tables` maps a name usable in the SQL to an Arrow table. Example:
        query("SELECT category, count(*) n FROM products GROUP BY category",
              {"products": products_arrow})
    """
    import duckdb

    con = duckdb.connect()
    try:
        for name, arrow in tables.items():
            con.register(name, arrow)
        return con.execute(sql).fetch_arrow_table().to_pylist()
    finally:
        con.close()


def arrow_to_rows(arrow) -> list[dict]:
    """Convert an Arrow table straight to a list of row dicts."""
    return arrow.to_pylist()
