# kafka/

**Activates in Phase 7.**

Apache Kafka enables streaming / incremental ingestion. Producers emit events
(e.g. order updates) and consumers land them into the Bronze layer for
near-real-time processing.

Planned contents:

- `producers/` — event producers
- `consumers/` — sink consumers to MinIO/Iceberg
- `schemas/` — event schemas (Avro/JSON)
- compose overlay — Kafka broker + tooling

Empty in Phase 0.
