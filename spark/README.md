# spark/

**Activates in Phase 4.**

Apache Spark (PySpark) reads raw data from MinIO and performs distributed
transformations, partitioning, and optimization, writing to the Bronze/Silver
layers (as Iceberg tables from Phase 5).

Planned contents:

- `jobs/` — PySpark job scripts
- `lib/` — reusable transformation functions
- `tests/` — job unit tests with local Spark

Empty in Phase 0.
