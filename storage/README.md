# storage/

Object-storage (MinIO) notes and conventions. The medallion buckets (`raw`,
`bronze`, `silver`, `gold`) are created automatically by the `createbuckets`
service in `docker-compose.yml`.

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
