# dbt/

**Active since Phase 6.**

dbt Core builds the **Gold** layer: a business-facing **star schema** (dimensions +
facts) as Iceberg tables, with tests and documentation. dbt connects to a **Spark
Thrift Server** (HiveServer2) and issues SQL that Spark executes against the
`lakehouse` Iceberg catalog.

## Layout

```
dbt/
├── dbt_project.yml     # paths + materializations (staging=ephemeral, marts=table/iceberg)
├── profiles.yml        # spark thrift connection (spark-thrift:10000, schema=gold)
└── models/
    ├── staging/        # ephemeral: thin rename/retype over the Silver sources
    │   └── _silver_sources.yml   # Silver Iceberg tables declared as sources
    └── marts/          # Gold Iceberg tables + tests/docs (_marts.yml)
        ├── dim_customers.sql   ├── fct_orders.sql
        └── dim_products.sql    └── fct_order_items.sql
```

## How to run

```bash
# Start core + Spark + Thrift Server + dbt (builds images):
./scripts/dev-setup.sh dbt

# Build the Gold models and run tests:
docker exec dp_dbt dbt build

# Other handy commands:
docker exec dp_dbt dbt run            # models only
docker exec dp_dbt dbt test           # tests only
docker exec dp_dbt dbt docs generate  # build the docs/lineage catalog
```

Prerequisite: the **Silver** Iceberg tables must exist (Phase 5
`build_silver.py`), since Gold models read them as sources.

## Design notes

- **dbt-spark, thrift method.** The `session` method mishandles Iceberg on Spark
  3.x (`SHOW TABLE EXTENDED` is unsupported for v2 tables and not caught); thrift
  falls back to `DESCRIBE` and works.
- **Config in `docker/spark-defaults.conf`.** The Iceberg `lakehouse` catalog, S3A
  wiring, and `spark.sql.defaultCatalog=lakehouse` are loaded by every session, so
  models use natural `silver.*` / `gold.*` names.
- **Star schema.** Two dimensions (`dim_customers`, `dim_products`) and two facts
  at explicit grains (`fct_order_items` = line item, `fct_orders` = order).
- **Tests** enforce keys (`unique`/`not_null`), referential integrity
  (`relationships` fact→dim), and domains (`accepted_values` on `order_status`).

See [`docs/phase-06-dbt-gold.md`](../docs/phase-06-dbt-gold.md) for the full lesson
and [`architecture/phase-06-diagram.md`](../architecture/phase-06-diagram.md) for
diagrams.
