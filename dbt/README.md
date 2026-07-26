# dbt/

**Activates in Phase 6.**

dbt Core builds the **Gold** layer: business models organized as a star schema
(facts + dimensions) with tests and documentation. dbt transforms Silver tables
into analytics-ready marts using SQL.

Planned contents:

- `models/staging`, `models/marts` — SQL models
- `seeds/`, `snapshots/`, `tests/`
- `dbt_project.yml`, `profiles.yml`

Empty in Phase 0.
