# storage/

**Activates in Phase 2.**

Object-storage (MinIO) setup, bucket policies, and staging for raw data. In
Phase 0 the medallion buckets (`raw`, `bronze`, `silver`, `gold`) are created
automatically by the `createbuckets` service in `docker-compose.yml`.

Planned contents:

- bucket policy definitions (lifecycle, access)
- helper scripts for uploads/downloads
- notes on partitioning conventions

Mostly empty in Phase 0.
