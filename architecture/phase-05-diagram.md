# Phase 5 — Architecture

Phase 5 adds **Apache Iceberg** as the table format for the **Silver** layer. Spark
reads Bronze Parquet, cleans/types it, and writes Iceberg tables tracked by a
JDBC catalog (Postgres) with data + metadata files in the MinIO `warehouse` bucket.

## The three tiers of a lakehouse table

```mermaid
flowchart TB
    subgraph compute [COMPUTE]
        spark["Spark (build_silver)\nlocal[*] + iceberg-spark-runtime"]
    end
    subgraph catalog [CATALOG - what/where]
        jdbc[("Iceberg JDBC catalog\npostgres:5432/iceberg\n(iceberg_tables ...)")]
    end
    subgraph storage [STORAGE - the bytes]
        wh[("MinIO warehouse bucket\nwarehouse/silver/&lt;table&gt;/\n data/ + metadata/")]
    end

    spark -->|"1. write data + metadata files"| wh
    spark -->|"2. atomically commit new\nmetadata pointer"| jdbc
    spark -->|"3. read current pointer"| jdbc
    jdbc -.->|"points at latest\n*.metadata.json"| wh
```

## Job: build_silver (Bronze -> Silver)

```mermaid
flowchart LR
    subgraph bronze [bronze bucket - Parquet]
        b["postgres_ecommerce/&lt;table&gt;\n_ingest_date=..."]
    end
    job["build_silver.py\ncast types, derive line_total,\ndropDuplicates"]
    subgraph silver [lakehouse.silver - Iceberg]
        c["customers"]
        p["products"]
        o["orders\nPARTITIONED BY months(order_ts)"]
        oi["order_items\n+ line_total"]
    end

    b --> job
    job -->|"CREATE OR REPLACE TABLE ... USING iceberg AS SELECT"| c & p & o & oi
```

## Iceberg table layout on MinIO (verified)

```
warehouse/silver/orders/
├── data/                       # Parquet data files (per month partition)
└── metadata/
    ├── 00000-*.metadata.json   # one per commit; catalog points at the latest
    ├── snap-<id>-*.avro        # manifest list (one per snapshot)
    └── *-m0.avro / *-m1.avro   # manifests (track data files)
```

## Silver typing (Bronze string -> real type)

| Column(s) | Bronze | Silver |
| --- | --- | --- |
| `unit_price` | string | `decimal(10,2)` |
| `line_total` (derived) | — | `decimal(12,2)` = quantity × unit_price |
| `order_ts`, `created_at`, `updated_at`, `signup_date` | string | `timestamp` |
| `quantity` | long | `int` |

## Verified Iceberg features

- **Typed schema** (decimals + timestamps), **hidden partitioning** by
  `months(order_ts)` (monthly buckets in `orders.partitions`).
- **ACID `UPDATE`**, **time travel** (`VERSION AS OF <snapshot>`),
  **schema evolution** (`ALTER TABLE ADD COLUMN`), **snapshot lineage**
  (`append` → `overwrite`).
- Catalog bookkeeping (`iceberg_tables`) tracks all four `lakehouse.silver` tables.
