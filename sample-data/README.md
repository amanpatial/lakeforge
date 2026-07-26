# sample-data/

Realistic, **deterministically generated** sample datasets used as data sources:

- Structured: customers, orders, products (also loaded into PostgreSQL)
- Files: CSV, JSON, PDF
- Mock APIs: currency, weather
- Mock systems: GitHub commits, Jira issues

Generated files land in `sample-data/generated/` (git-ignored) so the repo stays
small and datasets are reproducible from code.

Note: In **Phase 1**, the structured customers/orders/products data is generated
and loaded directly into **PostgreSQL** (see `data_platform.sources`), not into
files. File-based sources (CSV/JSON/PDF) are produced here starting in **Phase 2**.
