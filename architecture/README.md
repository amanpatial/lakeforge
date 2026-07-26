# architecture/

Architecture and data-model diagrams, plus Architecture Decision Records (ADRs).
Diagrams use Mermaid so they render directly in GitHub/most viewers and stay in
version control alongside the code.

## Contents

- [Phase 0 diagram](phase-00-diagram.md) — foundational services (Postgres, MinIO).
- [Phase 1 diagram](phase-01-diagram.md) — e-commerce source system + ER model.
- [Phase 2 diagram](phase-02-diagram.md) — Extract -> Store Raw into MinIO.
- [Phase 3 diagram](phase-03-diagram.md) — Airflow services + raw_ingestion DAG.
- [Phase 4 diagram](phase-04-diagram.md) — Spark node + build_bronze (raw -> Bronze).
- [Phase 5 diagram](phase-05-diagram.md) — Iceberg catalog + build_silver (Bronze -> Silver).
- [Phase 6 diagram](phase-06-diagram.md) — dbt + Thrift Server, Gold star schema (Silver -> Gold).
- [Phase 7 diagram](phase-07-diagram.md) — Kafka + Spark Structured Streaming -> Bronze Iceberg.

Each phase extends the architecture; new diagrams are added here as
`phase-NN-diagram.md`.
