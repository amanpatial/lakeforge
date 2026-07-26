# All Mermaid Diagrams — Knowledge Assistant Data Platform

A single reference file collecting every useful Mermaid diagram for the project.
These diagrams are intended for documentation, onboarding, architecture reviews,
and presentations. They complement the per-phase `phase-NN-diagram.md` files and
extend them with the full stack and future serving layer.

---

## Table of Contents

1. [End-to-End Platform Architecture](#1-end-to-end-platform-architecture)
2. [Technology Stack by Concern](#2-technology-stack-by-concern)
3. [Phase Roadmap](#3-phase-roadmap)
4. [Docker Compose Service Topology](#4-docker-compose-service-topology)
5. [Source Code Module Map](#5-source-code-module-map)
6. [Phase 0: Foundation](#6-phase-0-foundation)
7. [Phase 1: PostgreSQL Source System](#7-phase-1-postgresql-source-system)
8. [Phase 2: Extract → Raw](#8-phase-2-extract--raw)
9. [Phase 3: Airflow Orchestration](#9-phase-3-airflow-orchestration)
10. [Phase 4: Bronze Layer](#10-phase-4-bronze-layer)
11. [Phase 5: Silver Iceberg Layer](#11-phase-5-silver-iceberg-layer)
12. [Phase 6: dbt Gold Layer](#12-phase-6-dbt-gold-layer)
13. [Phase 7: Kafka Streaming](#13-phase-7-kafka-streaming)
14. [Phase 8: FastAPI Serving Layer](#14-phase-8-fastapi-serving-layer)
15. [Medallion Architecture Overview](#15-medallion-architecture-overview)
16. [Full Data Lineage](#16-full-data-lineage)
17. [Gold Star Schema](#17-gold-star-schema)
18. [Iceberg Table Internals](#18-iceberg-table-internals)
19. [Batch vs Streaming](#19-batch-vs-streaming)
20. [Kafka Listener Puzzle](#20-kafka-listener-puzzle)

---

## 1. End-to-End Platform Architecture

The complete target architecture: sources → ingestion → medallion lakehouse →
serving (API + analytics + AI).

```mermaid
flowchart LR
    subgraph sources [Data Sources]
        postgres[(PostgreSQL
Ecommerce)]
        rest_api[REST APIs
Currency / Weather]
        files[Files
CSV / JSON / PDF]
        clickstream[Clickstream
Kafka Producer]
    end

    subgraph ingestion [Ingestion]
        airflow[Airflow
raw_ingestion DAG]
        kafka[Kafka
clickstream_events]
    end

    subgraph lake [Lakehouse - Iceberg on MinIO]
        direction TB
        raw[(Raw Bucket
Immutable landing)]
        bronze[(Bronze Layer
Columnar Parquet)]
        silver[(Silver Layer
Typed Iceberg tables)]
        gold[(Gold Layer
Star schema marts)]
        stream_bronze[(Bronze Iceberg
Clickstream events)]
    end

    subgraph processing [Processing]
        spark[Apache Spark
PySpark jobs]
        dbt[dbt Core
Thrift Server]
    end

    subgraph serving [Serving]
        api[FastAPI
PyIceberg + DuckDB]
        dash[Dashboards
planned]
        rag[RAG / AI
planned]
    end

    postgres --> airflow --> raw
    files --> airflow --> raw
    rest_api --> airflow --> raw
    clickstream --> kafka

    raw --> spark --> bronze
    bronze --> spark --> silver
    silver --> dbt --> gold
    kafka --> spark --> stream_bronze

    gold --> api
    stream_bronze --> api
    gold --> dash
    gold --> rag
    stream_bronze --> dash
```

---

## 2. Technology Stack by Concern

Maps each platform concern to the chosen technology and the phase it was
introduced.

```mermaid
flowchart TB
    subgraph concerns [Platform Concerns]
        lang[Language]
        odb[Operational DB]
        obj[Object Storage]
        orch[Orchestration]
        proc[Batch Processing]
        table[Table Format]
        model[Transformation]
        stream[Streaming]
        api[API]
        viz[Analytics]
        ai[AI / RAG]
        cont[Containers]
        test[Testing]
    end

    subgraph tech [Technologies]
        python[Python 3.9+]
        postgres[PostgreSQL 16]
        minio[MinIO S3-compatible]
        airflow[Apache Airflow 2.10.5]
        spark[Apache Spark 3.5.3]
        iceberg[Apache Iceberg]
        dbt[dbt Core 1.x]
        kafka[Apache Kafka 3.8.1 KRaft]
        fastapi[FastAPI]
        dashboards[Dashboards]
        llama[LlamaIndex + Qdrant + OpenAI]
        docker[Docker + Compose]
        pytest[pytest]
    end

    subgraph phases [Phase]
        p0[0]
        p1[1]
        p2[2]
        p3[3]
        p4[4]
        p5[5]
        p6[6]
        p7[7]
        p8[8]
        p9[9]
        p10[10]
    end

    lang --> python --> p0
    odb --> postgres --> p1
    obj --> minio --> p0
    orch --> airflow --> p3
    proc --> spark --> p4
    table --> iceberg --> p5
    model --> dbt --> p6
    stream --> kafka --> p7
    api --> fastapi --> p8
    viz --> dashboards --> p9
    ai --> llama --> p10
    cont --> docker --> p0
    test --> pytest --> p0
```

---

## 3. Phase Roadmap

A timeline view of the phased build-out.

```mermaid
gantt
    title Enterprise Data Platform Build Phases
    dateFormat YYYY-MM-DD
    axisFormat %m/%y

    section Foundation
    Phase 0 :done, p0, 2025-01-01, 30d

    section Sources
    Phase 1 :done, p1, after p0, 14d
    Phase 2 :done, p2, after p1, 14d

    section Orchestration
    Phase 3 :done, p3, after p2, 14d

    section Batch Lakehouse
    Phase 4 :done, p4, after p3, 14d
    Phase 5 :done, p5, after p4, 14d
    Phase 6 :done, p6, after p5, 14d

    section Streaming
    Phase 7 :done, p7, after p6, 14d

    section Serving & AI
    Phase 8 :crit, p8, after p7, 14d
    Phase 9 :p9, after p8, 14d
    Phase 10 :p10, after p9, 14d
```

---

## 4. Docker Compose Service Topology

All services across the root compose and every phase overlay.

```mermaid
flowchart TB
    subgraph root [Root Compose — Phase 0]
        postgres[(postgres
:5432)]
        minio[(minio
S3 :9000 / UI :9001)]
        createbuckets[createbuckets
init container]
    end

    subgraph airflow_overlay [Airflow Overlay — Phase 3]
        af_db[(airflow-postgres
metadata)]
        af_init[airflow-init]
        af_web[airflow-webserver
:8080]
        af_sched[airflow-scheduler]
        dag[raw_ingestion DAG]
    end

    subgraph spark_overlay [Spark Overlay — Phase 4]
        spark[spark
local[*] :4040]
    end

    subgraph dbt_overlay [dbt Overlay — Phase 6]
        thrift[spark-thrift
:10000]
        dbt[dbt
builder]
    end

    subgraph kafka_overlay [Kafka Overlay — Phase 7]
        kafka[kafka
:9092 / :29092]
    end

    subgraph api_overlay [API Overlay — Phase 8]
        api[api
FastAPI :8000]
    end

    createbuckets --> minio

    af_init --> af_db
    af_web --> af_db
    af_sched --> af_db
    af_sched --> dag
    dag --> postgres
    dag --> minio

    spark --> minio
    thrift --> minio
    dbt --> thrift

    kafka --> spark --> minio

    api --> minio
    api --> postgres

    postgres -->|Iceberg catalog DB| thrift
    postgres -->|Iceberg catalog DB| spark
    postgres -->|Iceberg catalog DB| api
```

---

## 5. Source Code Module Map

How the `src/data_platform` Python library is organized.

```mermaid
flowchart TB
    subgraph lib [data_platform library]
        config[config.py
pydantic-settings]
        connections[connections.py
Postgres + S3 clients]

        subgraph sources [sources]
            ecommerce[ecommerce.py
schema]
            generator[generator.py
seeded data]
            seed[seed.py
loader]
            files[files.py
mock files]
        end

        subgraph storage [storage]
            object_store[object_store.py
ObjectStore]
        end

        subgraph ingestion [ingestion]
            extract_raw[extract_raw.py
Extract -> Raw]
        end

        subgraph processing [processing]
            bronze_paths[bronze_paths.py
S3A config + paths]
            iceberg_catalog[iceberg_catalog.py
catalog helpers]
        end

        subgraph streaming [streaming]
            events[events.py
clickstream generator]
            producer[producer.py
Kafka client]
        end

        subgraph api [api]
            main[main.py
FastAPI app]
            catalog_api[catalog.py
PyIceberg + DuckDB]
            schemas[schemas.py
Pydantic models]
        end
    end

    config --> connections
    connections --> sources
    connections --> storage
    storage --> ingestion
    ingestion --> processing
    processing --> streaming
    processing --> api
```

---

## 6. Phase 0: Foundation

The starting point: Postgres + MinIO + a shared Python library + test harness.

```mermaid
flowchart TB
    dev["Engineer / pytest"]

    subgraph compose [Docker Compose — network: platform]
        postgres[(PostgreSQL 16
:5432)]
        minio[(MinIO
S3 :9000 / UI :9001)]
        createbuckets[createbuckets
one-shot init]
    end

    lib["data_platform library
config.py + connections.py"]

    dev --> lib
    lib -->|SQLAlchemy engine| postgres
    lib -->|boto3 S3 client| minio
    createbuckets -->|mc mb idempotent| minio
```

### Medallion bucket layout

```mermaid
flowchart LR
    subgraph minio [MinIO Buckets]
        raw[(raw)]
        bronze[(bronze)]
        silver[(silver)]
        gold[(gold)]
        warehouse[(warehouse)]
    end

    raw -->|Phase 2| bronze -->|Phase 4| silver -->|Phase 6| gold
    silver -.->|Phase 5| warehouse
    gold -.->|Phase 6| warehouse
```

---

## 7. Phase 1: PostgreSQL Source System

Normalized OLTP source data that later phases ingest from.

```mermaid
flowchart LR
    subgraph gen [Python: data_platform.sources]
        generator["generator.py
seeded, deterministic"]
        seed["seed.py
idempotent loader"]
    end

    subgraph pg [PostgreSQL — schema: ecommerce]
        customers[(customers
500 rows)]
        products[(products
120 rows)]
        orders[(orders
2,000 rows)]
        order_items[(order_items
5,857 rows)]
    end

    generator --> seed
    seed -->|TRUNCATE + bulk insert| customers
    seed --> products
    seed --> orders
    seed --> order_items

    customers -.->|future extraction| minio[(MinIO raw)]
```

### Entity relationships

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : "appears in"

    CUSTOMERS {
        int customer_id PK
        string email UK
        string first_name
        string last_name
        string city
        string country
        timestamptz signup_date
    }
    PRODUCTS {
        int product_id PK
        string sku UK
        string name
        string category
        numeric unit_price
    }
    ORDERS {
        int order_id PK
        int customer_id FK
        string order_status
        timestamptz order_ts
        string currency
    }
    ORDER_ITEMS {
        int order_item_id PK
        int order_id FK
        int product_id FK
        int quantity
        numeric unit_price
    }
```

---

## 8. Phase 2: Extract → Raw

Source data lands unmodified in the `raw` bucket under dated partitions.

```mermaid
flowchart LR
    subgraph sources [Sources]
        pg[(PostgreSQL
ecommerce schema)]
        files["Files
CSV / JSON / PDF"]
        apis["Mock APIs
currency / weather"]
        systems["Mock systems
GitHub / Jira"]
    end

    subgraph ingest [data_platform.ingestion.extract_raw]
        extract["extract_postgres_tables
rows -> JSONL"]
        land["land_files
original bytes"]
    end

    subgraph raw [MinIO — raw bucket]
        direction TB
        p1["postgres_ecommerce/{table}/
ingest_date=YYYY-MM-DD/*.jsonl"]
        p2["files|currency_api|weather_api|github|jira/{dataset}/
ingest_date=YYYY-MM-DD/*"]
    end

    pg --> extract --> p1
    files --> land
    apis --> land
    systems --> land
    land --> p2
```

---

## 9. Phase 3: Airflow Orchestration

Airflow schedules and runs the Extract → Store Raw pipeline.

### Services

```mermaid
flowchart TB
    subgraph project [Docker Compose project: data-platform]
        subgraph core [Core]
            pg[(postgres
source)]
            minio[(minio
raw bucket)]
        end

        subgraph af [Airflow Overlay]
            afdb[(airflow-postgres
metadata DB)]
            init[airflow-init]
            web[airflow-webserver
:8080]
            sched[airflow-scheduler
LocalExecutor]
        end
    end

    init --> afdb
    web --> afdb
    sched --> afdb
    sched --> dag
    dag[raw_ingestion DAG] -->|read| pg
    dag -->|write raw| minio
```

### DAG: raw_ingestion

```mermaid
flowchart LR
    start((start)) --> eg

    subgraph eg [extract_postgres TaskGroup]
        c[extract_customers]
        p[extract_products]
        o[extract_orders]
        oi[extract_order_items]
    end

    start --> lf[land_files]
    eg --> done((end))
    lf --> done
```

---

## 10. Phase 4: Bronze Layer

Spark reads raw JSONL/CSV and writes columnar, partitioned Parquet to the Bronze
bucket.

```mermaid
flowchart LR
    subgraph raw [raw bucket]
        rj["postgres_ecommerce/{table}/
ingest_date=YYYY-MM-DD/*.jsonl"]
        rc["files/marketing_campaigns/
ingest_date=YYYY-MM-DD/*.csv"]
    end

    job["build_bronze.py
Spark local[*]"]

    subgraph bronze [bronze bucket]
        bt["postgres_ecommerce/{table}/
_ingest_date=YYYY-MM-DD/*.snappy.parquet"]
        bc["files/marketing_campaigns/
_ingest_date=YYYY-MM-DD/*.snappy.parquet"]
    end

    rj --> job
    rc --> job
    job -->|"+ audit cols, coalesce(1),
partitionBy _ingest_date"| bt
    job --> bc
```

---

## 11. Phase 5: Silver Iceberg Layer

Spark converts Bronze Parquet into typed, ACID Iceberg tables tracked by a
JDBC catalog.

### The three tiers of a lakehouse table

```mermaid
flowchart TB
    subgraph compute [COMPUTE]
        spark["Spark (build_silver)
local[*] + iceberg-spark-runtime"]
    end

    subgraph catalog [CATALOG — what/where]
        jdbc[(Iceberg JDBC catalog
postgres:5432/iceberg)]
    end

    subgraph storage [STORAGE — the bytes]
        wh[(MinIO warehouse bucket
warehouse/silver/{table}/
data/ + metadata/)]
    end

    spark -->|1. write data + metadata files| wh
    spark -->|2. atomically commit metadata pointer| jdbc
    spark -->|3. read current pointer| jdbc
    jdbc -.->|points at latest metadata| wh
```

### Job: build_silver

```mermaid
flowchart LR
    subgraph bronze [bronze bucket — Parquet]
        b["postgres_ecommerce/{table}
_ingest_date=..."]
    end

    job["build_silver.py
cast types, derive line_total,
dropDuplicates"]

    subgraph silver [lakehouse.silver — Iceberg]
        c[customers]
        p[products]
        o[orders
PARTITIONED BY months(order_ts)]
        oi[order_items
+ line_total]
    end

    b --> job
    job -->|CREATE OR REPLACE TABLE ... USING iceberg AS SELECT| c & p & o & oi
```

---

## 12. Phase 6: dbt Gold Layer

dbt builds a star schema of Iceberg tables via a Spark Thrift Server.

### Services + flow

```mermaid
flowchart TB
    subgraph project [Docker Compose project: data-platform]
        subgraph core [Core]
            pg[(postgres
+ iceberg catalog DB)]
            minio[(minio
warehouse bucket)]
        end

        subgraph dbtstack [dbt Overlay]
            thrift[spark-thrift
HiveServer2 :10000]
            dbt[dbt
(dbt-spark, thrift)]
        end
    end

    dbt -->|SQL over HiveServer2| thrift
    thrift -->|read Silver Iceberg| minio
    thrift -->|write Gold Iceberg| minio
    thrift -->|commit metadata pointers| pg
```

### dbt model DAG

```mermaid
flowchart LR
    subgraph src [Silver sources]
        sc[(silver.customers)]
        sp[(silver.products)]
        so[(silver.orders)]
        soi[(silver.order_items)]
    end

    subgraph stg [staging — ephemeral]
        stc[stg_customers]
        stp[stg_products]
        sto[stg_orders]
        stoi[stg_order_items]
    end

    subgraph gold [gold — Iceberg tables]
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

---

## 13. Phase 7: Kafka Streaming

A Python producer emits clickstream events; Spark Structured Streaming consumes
them into a Bronze Iceberg table with exactly-once checkpointing.

### Services + flow

```mermaid
flowchart LR
    prod["producer
(host venv)
data_platform.streaming.producer"]

    subgraph project [Docker Compose project: data-platform]
        subgraph kafkastack [Kafka Overlay]
            kafka["kafka (KRaft)
EXTERNAL :9092
INTERNAL :29092"]
        end

        subgraph sparkstack [Spark Overlay]
            stream["Spark Structured Streaming
stream_clickstream_bronze.py"]
        end

        subgraph core [Core]
            minio[(minio
warehouse + checkpoint)]
            pg[(postgres
iceberg catalog)]
        end
    end

    prod -->|produce JSON
localhost:9092| kafka
    kafka -->|readStream
kafka:29092| stream
    stream -->|append Iceberg
(data + snapshot)| minio
    stream -->|commit metadata pointer| pg
    stream -->|checkpoint offsets| minio
```

---

## 14. Phase 8: FastAPI Serving Layer

The API reads Gold marts and the streaming Bronze table directly through
PyIceberg + DuckDB, without needing Spark at query time.

```mermaid
flowchart LR
    subgraph lakehouse [Iceberg Lakehouse on MinIO]
        pg[(postgres
iceberg catalog)]
        minio[(minio
warehouse bucket)]
    end

    subgraph api [FastAPI Service :8000]
        fastapi[FastAPI app]
        catalog[PyIceberg catalog
+ DuckDB queries]
    end

    subgraph consumers [Consumers]
        browser[Web UI / Dashboards]
        rag[RAG / AI agent]
        bi[BI tools]
    end

    fastapi --> catalog
    catalog -->|JDBC| pg
    catalog -->|S3| minio
    pg -.->|metadata pointer| minio

    browser -->|HTTP / REST| fastapi
    rag -->|HTTP / REST| fastapi
    bi -->|HTTP / REST| fastapi
```

### API endpoints

```mermaid
flowchart TB
    subgraph dimensions [Dimensions]
        products[/products]
        product[/products/{product_id}]
        customers[/customers/{customer_id}]
        orders[/orders/{order_id}]
    end

    subgraph analytics [Analytics]
        rev[/analytics/revenue-by-category]
        top[/analytics/top-products]
        funnel[/analytics/funnel]
    end

    subgraph streaming [Streaming]
        recent[/clickstream/recent]
    end

    api[FastAPI] --> dimensions
    api --> analytics
    api --> streaming
```

---

## 15. Medallion Architecture Overview

The canonical Bronze / Silver / Gold layering used by the lakehouse.

```mermaid
flowchart LR
    subgraph sources [Sources]
        postgres[(PostgreSQL)]
        files[Files]
        apis[APIs]
        kafka[Kafka clickstream]
    end

    subgraph medallion [Medallion Lakehouse]
        raw[(Raw
immutable copy)]
        bronze[(Bronze
columnar, audited)]
        silver[(Silver
typed, clean)]
        gold[(Gold
business marts)]
    end

    subgraph consumers [Consumers]
        api[FastAPI]
        dashboards[Dashboards]
        rag[RAG]
        ml[ML]
    end

    sources -->|Airflow / Kafka| raw
    raw -->|Spark| bronze
    bronze -->|Spark + Iceberg| silver
    silver -->|dbt| gold
    gold --> consumers
```

---

## 16. Full Data Lineage

Trace every data asset from source to consumer.

```mermaid
flowchart LR
    subgraph source [Sources]
        postgres[(PostgreSQL
ecommerce)]
        files[Files / APIs]
        clickstream[Clickstream events]
    end

    subgraph landing [Landing]
        raw[(raw bucket)]
        kafka[(Kafka topic
clickstream_events)]
    end

    subgraph refine [Refinement]
        bronze[(bronze bucket)]
        silver[(silver.silver namespace)]
        gold[(gold.gold namespace)]
    end

    subgraph serving [Serving]
        api[FastAPI]
        dash[Dashboards]
        rag[RAG]
    end

    postgres -->|Airflow raw_ingestion| raw
    files -->|Airflow raw_ingestion| raw
    clickstream -->|kafka-python producer| kafka

    raw -->|Spark build_bronze| bronze
    bronze -->|Spark build_silver| silver
    silver -->|dbt build| gold
    kafka -->|Spark Structured Streaming
stream_clickstream_bronze| bronze_clickstream[(bronze.clickstream_events)]

    gold --> api
    gold --> dash
    gold --> rag
    bronze_clickstream --> api
    bronze_clickstream --> dash
```

---

## 17. Gold Star Schema

The dimensional model exposed to analysts and applications.

```mermaid
erDiagram
    DIM_CUSTOMERS ||--o{ FCT_ORDER_ITEMS : "bought via"
    DIM_PRODUCTS ||--o{ FCT_ORDER_ITEMS : "sold in"
    DIM_CUSTOMERS ||--o{ FCT_ORDERS : "placed"

    DIM_CUSTOMERS {
        int customer_id PK
        string email
        string first_name
        string last_name
        string full_name
        string city
        string country
        date signup_date
    }

    DIM_PRODUCTS {
        int product_id PK
        string sku
        string product_name
        string category
        decimal list_price
    }

    FCT_ORDERS {
        int order_id PK
        int customer_id FK
        string order_status
        timestamp order_ts
        string currency
        int num_line_items
        int total_quantity
        decimal order_total
    }

    FCT_ORDER_ITEMS {
        int order_item_id PK
        int order_id FK
        int customer_id FK
        int product_id FK
        string order_status
        timestamp order_ts
        string currency
        int quantity
        decimal unit_price
        decimal line_total
    }
```

---

## 18. Iceberg Table Internals

What lives inside a Silver/Gold Iceberg table on MinIO.

```mermaid
flowchart TB
    subgraph catalog [Catalog: postgres/iceberg]
        iceberg_tables[(iceberg_tables
→ latest metadata.json)]
    end

    subgraph table [Table: warehouse/silver/orders/]
        metadata[metadata/
00001-*.metadata.json
snap-*.avro
*-m0.avro]
        data[data/
*.parquet per partition]
    end

    query_engine[Spark / dbt / PyIceberg]

    query_engine -->|1. resolve table name| catalog
    catalog -->|2. return latest metadata file| query_engine
    query_engine -->|3. read manifests| metadata
    metadata -->|4. locate data files| data
    query_engine -->|5. read matching Parquet| data
```

---

## 19. Batch vs Streaming

The same Spark engine handles bounded batch and unbounded streaming.

```mermaid
flowchart TB
    subgraph batch [Batch — Phases 4-6]
        b1["spark.read.parquet(...)
(bounded input)"]
        b2["write / CTAS
Iceberg tables"]
    end

    subgraph stream [Stream — Phase 7]
        s1["spark.readStream.format('kafka')
(unbounded table)"]
        s2["writeStream.format('iceberg')
append + checkpoint"]
    end

    note["Structured Streaming = same DataFrame API,
treating the stream as an unbounded table."]

    b1 --> b2
    s1 --> s2
```

---

## 20. Kafka Listener Puzzle

Why the Kafka broker needs two advertised listeners in Docker.

```mermaid
flowchart LR
    subgraph host [Host Clients]
        producer[Python producer
(host venv)]
    end

    subgraph docker [Docker Network: platform]
        spark[Spark Streaming job]
        kafka["Kafka broker
INTERNAL listener
:29092
EXTERNAL listener
:9092"]
    end

    producer -->|localhost:9092| ext[EXTERNAL listener]
    spark -->|kafka:29092| int[INTERNAL listener]
    ext --> broker[(Kafka broker)]
    int --> broker
```

The broker advertises the address a client should use next; it must be reachable
by that client. Host clients and in-network clients need different addresses,
hence two listeners.
