# Phase 6 — dbt Core: the Gold Star Schema

---

## 1. Concept

Silver (Phase 5) gave us clean, typed, trustworthy Iceberg tables — but they're
still shaped like the **source** (normalized: orders, order_items, customers,
products). Analysts don't want to write five-table joins for every question.

Phase 6 uses **dbt Core** to build the **Gold** layer: business-facing models
organized as a **star schema** — a few wide **dimension** tables (the "who/what")
surrounding **fact** tables (the "events/measures"). dbt turns version-controlled,
tested SQL `SELECT`s into Gold **Iceberg tables**.

```
Silver (Iceberg, normalized)  ──dbt (SQL models)──▶  Gold (Iceberg star schema)
   customers, products,                                   dim_customers, dim_products,
   orders, order_items                                    fct_orders, fct_order_items
```

---

## 2. Why enterprises use it

dbt is the de facto standard for the **T** in ELT. It gives SQL-centric analytics
engineering the discipline of software engineering:

- **Models as `SELECT`s.** You write `SELECT`; dbt wraps it in `CREATE TABLE/VIEW`
  and manages dependencies. No hand-written DDL/DML.
- **`ref()` builds a DAG.** Models reference each other with `{{ ref('...') }}`; dbt
  computes the dependency graph and runs models in the right order.
- **Tests are first-class.** `unique`, `not_null`, `relationships`,
  `accepted_values` (and custom tests) catch data-quality regressions in CI.
- **Sources decouple inputs.** `{{ source(...) }}` names raw inputs (our Silver
  tables) so lineage is explicit and swappable.
- **Docs + lineage.** `dbt docs generate` produces a browsable model + column
  catalog with a lineage graph.
- **Materializations.** One config switches a model between `view`, `table`,
  `ephemeral`, or `incremental` — the SQL doesn't change.

---

## 3. Why these technologies were chosen

- **dbt Core** — open-source, SQL-first, the industry standard for transformation
  and modeling. Skills transfer everywhere.
- **dbt-spark over the Spark Thrift Server (HiveServer2)** — keeps Gold in the
  **same Iceberg lakehouse** as Silver. dbt issues SQL to Spark; Spark writes
  Iceberg. The Thrift Server is also how BI tools connect to Spark SQL.
- **Star schema** — dimensional modeling (Kimball) is the proven pattern for
  analytics: few joins, fast aggregations, intuitive for BI users. It's the
  deliberate opposite of the normalized OLTP source.
- **Ephemeral staging + table marts** — staging models inline as CTEs (no clutter
  in the catalog); marts persist as Iceberg tables for consumers.

---

## 4. Alternative technologies

| We chose | Alternatives | Why not (here) |
| --- | --- | --- |
| dbt-spark (thrift) | dbt-spark (session), dbt-trino, dbt-duckdb, dbt-postgres | Session method mishandles Iceberg on Spark 3.x (`SHOW TABLE EXTENDED is not supported for v2 tables` is uncaught). Trino/DuckDB would add cross-engine interop (scheme/catalog) friction against our Spark-written tables. Postgres would move Gold out of the lakehouse. Thrift keeps one engine end-to-end. |
| Spark Thrift Server | Livy, direct spark-submit per model | dbt speaks HiveServer2 natively; Thrift is the standard, long-lived SQL endpoint. |
| Star schema | One Big Table (OBT), Data Vault, normalized | OBT is simple but rigid; Data Vault is powerful but heavy. Star schema is the sweet spot for BI and the canonical teaching model. |

---

## 5. Tradeoffs

- **A Thrift Server is a long-running JVM.** It holds a Spark session open. That's
  the cost of a persistent SQL endpoint; the payoff is instant dbt/BI connectivity.
- **`table` materialization rebuilds fully.** Our marts recompute every run —
  simple and always-correct, but not incremental. High-volume facts would use
  `incremental` models (dbt supports it; a natural next step).
- **dbt-spark + Iceberg quirks.** The adapter falls back from `SHOW TABLE EXTENDED`
  to `DESCRIBE` for Iceberg v2 tables (fixed properly in Spark 4). We also had to
  create a `default` namespace because Spark sessions start there.
- **Two engines to reason about at build time.** dbt (Python) drives Spark (JVM).
  More moving parts than pure-SQL-in-one-DB, but it's the lakehouse reality.

---

## 6. Folder walkthrough

```
dbt/
├── dbt_project.yml                # project config: paths, materializations
├── profiles.yml                   # connection: spark thrift @ spark-thrift:10000
└── models/
    ├── staging/                   # ephemeral: light rename/retype over Silver
    │   ├── _silver_sources.yml     # declares the Silver Iceberg tables as sources
    │   ├── stg_customers.sql
    │   ├── stg_products.sql
    │   ├── stg_orders.sql
    │   └── stg_order_items.sql
    └── marts/                     # Gold: persisted Iceberg tables + tests/docs
        ├── _marts.yml              # model docs + data tests
        ├── dim_customers.sql
        ├── dim_products.sql
        ├── fct_orders.sql          # order grain (aggregated)
        └── fct_order_items.sql     # line-item grain (finest)

docker/
├── dbt.Dockerfile                 # dbt-core + dbt-spark[PyHive]
├── dbt.yml                        # overlay: spark-thrift + dbt services
└── spark-defaults.conf            # Iceberg catalog + S3A, loaded by every session
```

---

## 7. Implementation

Bring it up and build Gold (Silver must already exist from Phase 5):

```bash
./scripts/dev-setup.sh dbt          # starts core + Spark + Thrift Server + dbt
docker exec dp_dbt dbt build        # run models + run tests
```

Key design points:

- **`spark-defaults.conf` centralizes config.** Every session (spark-submit,
  spark-sql, the Thrift Server, dbt) gets the `lakehouse` Iceberg catalog and MinIO
  wiring — no more long `--conf` lists. We set `spark.sql.defaultCatalog=lakehouse`
  so models use natural `silver.orders` / `gold.dim_customers` names.
- **Sources = Silver.** `_silver_sources.yml` declares the four Silver Iceberg
  tables; models read them via `{{ source('silver', ...) }}`.
- **Star schema.**
  - `dim_customers`, `dim_products` — dimensions (one row per entity).
  - `fct_order_items` — the finest-grain sales fact (one row per line item), with
    FKs to the dimensions and additive measures (`quantity`, `line_total`).
  - `fct_orders` — an order-grain fact aggregated from line items (`order_total`,
    `num_line_items`).
- **Iceberg output.** Marts are `+materialized: table, +file_format: iceberg`, so
  Gold lands as Iceberg tables in `lakehouse.gold` (in the MinIO `warehouse`).

---

## 8. Testing

dbt's own tests **are** the phase's data-quality gate. `dbt build` runs models then
tests in dependency order:

- **`unique` + `not_null`** on every primary key (`customer_id`, `product_id`,
  `order_item_id`, `order_id`).
- **`relationships`** — every fact FK must exist in its dimension (referential
  integrity across the star).
- **`accepted_values`** — `order_status` must be one of the five valid states.

Result: **PASS=22** (4 table models + 18 data tests), no warnings.

A quick business query confirms Gold is analytics-ready:

```sql
SELECT p.category, ROUND(SUM(f.line_total), 2) AS revenue
FROM gold.fct_order_items f
JOIN gold.dim_products p ON f.product_id = p.product_id
GROUP BY p.category ORDER BY revenue DESC;
-- Sports 1,077,170.75 · Books 943,426.08 · Electronics 932,756.80 · ...
```

The Python suite (unit + integration) remains **45 passed, 1 skipped**.

---

## 9. Common mistakes

- **dbt-spark session method with Iceberg.** It throws on `SHOW TABLE EXTENDED` for
  v2 tables on Spark 3.x. Use the **thrift** method (or Spark 4).
- **Missing `default` namespace.** Spark sessions open in `default`; with a custom
  default catalog it must exist, or connections fail. Create it once.
- **Business logic in staging.** Keep staging thin (rename/retype). Joins and
  measures belong in marts, so logic is defined once and reused.
- **No tests.** Untested models rot silently. Test keys, relationships, and
  domains — that's the whole point of dbt.
- **Wrong fact grain.** Mixing grains (order vs line item) in one fact causes
  double-counting. We keep two explicit facts at explicit grains.
- **Metastore in a read-only dir.** `spark-sql` wants to create a Derby metastore
  in its working dir; run it from a writable path (or rely on the Thrift Server).

---

## 10. Next step

**Phase 7 — Apache Kafka.** So far everything is batch. Kafka introduces
**streaming ingestion**: producers emit events, consumers land them continuously
into the lake — moving the platform from "daily batch" toward real-time.
