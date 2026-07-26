# Phase 6 — Architecture

Phase 6 adds **dbt Core** (via a **Spark Thrift Server**) to build the **Gold**
layer as an Iceberg **star schema** from the Silver tables.

## Services + flow

```mermaid
flowchart TB
    subgraph project [Docker Compose project: data-platform / network: platform]
        subgraph core [Core]
            pg[("postgres\n(+ iceberg catalog DB)")]
            minio[("minio\n warehouse bucket")]
        end
        subgraph dbtstack [dbt overlay - docker/dbt.yml]
            thrift["spark-thrift\nHiveServer2 :10000\n(Iceberg catalog)"]
            dbt["dbt\n(dbt-spark, thrift)"]
        end
    end

    dbt -->|"SQL over HiveServer2"| thrift
    thrift -->|"read Silver Iceberg"| minio
    thrift -->|"write Gold Iceberg"| minio
    thrift -->|"commit metadata pointers"| pg
```

## dbt model DAG (ref graph)

```mermaid
flowchart LR
    subgraph src [Silver sources]
        sc[(silver.customers)]
        sp[(silver.products)]
        so[(silver.orders)]
        soi[(silver.order_items)]
    end
    subgraph stg [staging - ephemeral CTEs]
        stc[stg_customers]
        stp[stg_products]
        sto[stg_orders]
        stoi[stg_order_items]
    end
    subgraph gold [gold - Iceberg tables]
        dc[dim_customers]
        dp[dim_products]
        foi[fct_order_items]
        fo[fct_orders]
    end

    sc --> stc --> dc
    sp --> stp --> dp
    so --> sto
    soi --> stoi
    sto --> foi
    stoi --> foi
    sto --> fo
    stoi --> fo
```

## Star schema (Gold)

```mermaid
flowchart TB
    dc[dim_customers\ncustomer_id PK]
    dp[dim_products\nproduct_id PK]
    foi[fct_order_items\norder_item_id PK\ncustomer_id FK, product_id FK\nquantity, line_total]
    fo[fct_orders\norder_id PK\ncustomer_id FK\norder_total, num_line_items]

    dc --> foi
    dp --> foi
    dc --> fo
```

## Why the Thrift Server (not dbt-spark `session`)

`dbt-spark`'s session method throws `SHOW TABLE EXTENDED is not supported for v2
tables` on Iceberg (Spark 3.x) and doesn't catch it. The **thrift** method wraps
that error and falls back to `DESCRIBE`, so Iceberg works. Config lives once in
`docker/spark-defaults.conf` (Iceberg `lakehouse` catalog + S3A + default catalog).

## Verified

- `dbt debug` → connection OK (adapter spark=1.11.0).
- `dbt build` → **PASS=22** (4 Iceberg table models + 18 data tests): unique,
  not_null, relationships (fact→dim), accepted_values.
- Gold tables registered in the catalog (`gold.dim_customers`, `gold.dim_products`,
  `gold.fct_orders`, `gold.fct_order_items`) and queryable (revenue-by-category).
