"""Extract source data and land it, unmodified, in the MinIO `raw` bucket.

THE RAW ZONE - core data-engineering idea:
  * The raw zone stores an EXACT, IMMUTABLE copy of source data. We do not clean,
    rename, cast, or filter here. If a downstream bug corrupts Silver/Gold, we
    can always replay from raw. Raw is the platform's source of truth.
  * We organize objects by source and INGESTION DATE using a Hive-style path:
        {source_system}/{dataset}/ingest_date=YYYY-MM-DD/{filename}
    The `key=value` folder is a partition. Query engines (Spark, later) can prune
    partitions by date without reading every file - a huge performance win.

We land database tables as newline-delimited JSON (JSONL): one JSON object per
row. JSONL is append-friendly, schema-flexible, and readable by every engine.
Files (CSV/JSON/PDF) are landed as their original bytes.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.engine import Engine

from data_platform.config import get_settings
from data_platform.connections import get_postgres_engine
from data_platform.sources.ecommerce import ALL_TABLES
from data_platform.sources.files import GeneratedFile, generate_all
from data_platform.storage.object_store import ObjectStore

POSTGRES_SOURCE = "postgres_ecommerce"

# Lookup so tasks can extract a single table by name (used by the Airflow DAG).
_TABLES_BY_NAME = {t.name: t for t in ALL_TABLES}
TABLE_NAMES = [t.name for t in ALL_TABLES]


def raw_key(source_system: str, dataset: str, ingest_date: date, filename: str) -> str:
    """Build the partitioned object key for the raw zone."""
    return f"{source_system}/{dataset}/ingest_date={ingest_date.isoformat()}/{filename}"


def _json_default(value: object) -> object:
    """Serialize types JSON can't handle natively, without losing fidelity."""
    if isinstance(value, Decimal):
        # Keep exact precision by serializing as string (money must not become float).
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    raise TypeError(f"Unserializable type: {type(value)!r}")


def rows_to_jsonl(rows: list[dict]) -> bytes:
    """Encode rows as newline-delimited JSON bytes."""
    lines = [json.dumps(row, default=_json_default, separators=(",", ":")) for row in rows]
    return ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")


def extract_one_table(
    table_name: str,
    ingest_date: date,
    store: ObjectStore | None = None,
    bucket: str | None = None,
    engine: Engine | None = None,
) -> str:
    """Extract a SINGLE table to JSONL and land it in raw. Returns the key.

    This granularity lets an orchestrator (Airflow) run one task per table in
    parallel, retry a single failed table, and show per-table status.
    """
    if table_name not in _TABLES_BY_NAME:
        raise ValueError(f"Unknown table: {table_name!r}. Known: {TABLE_NAMES}")
    table = _TABLES_BY_NAME[table_name]
    store = store or ObjectStore()
    bucket = bucket or get_settings().bucket_raw
    engine = engine or get_postgres_engine()
    with engine.connect() as conn:
        rows = [dict(row) for row in conn.execute(select(table)).mappings().all()]
    payload = rows_to_jsonl(rows)
    key = raw_key(POSTGRES_SOURCE, table.name, ingest_date, f"{table.name}.jsonl")
    store.put_bytes(bucket, key, payload, content_type="application/x-ndjson")
    return key


def extract_postgres_tables(
    store: ObjectStore,
    bucket: str,
    ingest_date: date,
    engine: Engine | None = None,
) -> dict[str, str]:
    """Extract every ecommerce table to JSONL and land it in raw. Returns keys."""
    engine = engine or get_postgres_engine()
    return {
        name: extract_one_table(name, ingest_date, store=store, bucket=bucket, engine=engine)
        for name in TABLE_NAMES
    }


def generate_and_land_files(
    ingest_date: date,
    output_dir: str | Path = "sample-data/generated",
    seed: int = 42,
    store: ObjectStore | None = None,
    bucket: str | None = None,
) -> dict[str, str]:
    """Generate the file sources and land them in raw. Returns keys.

    Bundled so the Airflow "files" task is a single call over tested code.
    """
    store = store or ObjectStore()
    bucket = bucket or get_settings().bucket_raw
    files = generate_all(output_dir, seed=seed)
    return land_files(files, store, bucket, ingest_date)


def land_files(
    files: list[GeneratedFile],
    store: ObjectStore,
    bucket: str,
    ingest_date: date,
) -> dict[str, str]:
    """Upload generated file sources to raw, preserving original bytes. Returns keys."""
    landed: dict[str, str] = {}
    for f in files:
        key = raw_key(f.source_system, f.dataset, ingest_date, f.path.name)
        store.put_file(bucket, key, f.path)
        landed[f.dataset] = key
    return landed


def run(
    ingest_date: date | None = None,
    output_dir: str | Path = "sample-data/generated",
    seed: int = 42,
    engine: Engine | None = None,
    store: ObjectStore | None = None,
) -> dict[str, dict[str, str]]:
    """Full Phase 2 extract: generate files, land DB tables + files into raw."""
    settings = get_settings()
    store = store or ObjectStore()
    ingest_date = ingest_date or datetime.now(timezone.utc).date()
    bucket = settings.bucket_raw

    files = generate_all(output_dir, seed=seed)
    db_keys = extract_postgres_tables(store, bucket, ingest_date, engine=engine)
    file_keys = land_files(files, store, bucket, ingest_date)
    return {"postgres": db_keys, "files": file_keys}


def main() -> None:
    result = run()
    print("Landed into raw bucket:")
    for group, keys in result.items():
        print(f"  [{group}]")
        for dataset, key in keys.items():
            print(f"    {dataset:<20} -> {key}")
    print("Done. Raw zone is populated and immutable.")


if __name__ == "__main__":
    main()
