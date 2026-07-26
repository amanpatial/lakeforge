# architecture/

Architecture and data-model diagrams, plus Architecture Decision Records (ADRs).
Diagrams use Mermaid so they render directly in GitHub/most viewers and stay in
version control alongside the code.

## Contents

- [Phase 0 diagram](phase-00-diagram.md) — foundational services (Postgres, MinIO).
- [Phase 1 diagram](phase-01-diagram.md) — e-commerce source system + ER model.
- [Phase 2 diagram](phase-02-diagram.md) — Extract -> Store Raw into MinIO.

Each phase extends the architecture; new diagrams are added here as
`phase-NN-diagram.md`.
