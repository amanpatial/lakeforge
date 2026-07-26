# storage/

Object-storage (MinIO) notes and conventions. The medallion buckets (`raw`,
`bronze`, `silver`, `gold`) plus the Iceberg `warehouse` bucket are created
automatically by the `createbuckets` service in `docker-compose.yml`.

Bucket roles:

- `raw` — immutable exact copies (Phase 2), Hive-partitioned by `ingest_date`.
- `bronze` — columnar Parquet, partitioned + audited (Phase 4).
- `warehouse` — **Iceberg** table data + metadata files (Phase 5). Silver Iceberg
  tables live under `warehouse/silver/<table>/{data,metadata}/`.
- `silver` / `gold` — reserved plain buckets; Silver is managed as Iceberg tables
  in `warehouse`, and Gold arrives with dbt (Phase 6).

**Phase 2 (done):** the Python code that reads/writes objects lives in
`src/data_platform/storage/object_store.py` (the `ObjectStore` wrapper). The raw
landing pipeline is in `src/data_platform/ingestion/extract_raw.py`.

Raw zone key convention (Hive-style partitioning):

```
{source_system}/{dataset}/ingest_date=YYYY-MM-DD/{filename}
```

See [docs/phase-02-minio-raw-data.md](../docs/phase-02-minio-raw-data.md) for the
full lesson, and [architecture/phase-02-diagram.md](../architecture/phase-02-diagram.md)
for the data flow.

Planned later: bucket lifecycle/retention policies and access control.
