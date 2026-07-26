# Phase 7 — Architecture

Phase 7 adds **Apache Kafka** (streaming ingestion). A Python producer emits a
clickstream to a Kafka topic; a **Spark Structured Streaming** job consumes it and
appends to a **Bronze Iceberg table** with an exactly-once checkpoint.

## Services + flow

```mermaid
flowchart LR
    prod["producer\n(host venv)\ndata_platform.streaming.producer"]

    subgraph project [Docker Compose project: data-platform / network: platform]
        subgraph kafkastack [kafka overlay - docker/kafka.yml]
            kafka["kafka (KRaft)\nEXTERNAL :9092 (host)\nINTERNAL :29092 (net)"]
        end
        subgraph sparkstack [spark overlay]
            stream["Spark Structured Streaming\nstream_clickstream_bronze.py"]
        end
        subgraph core [Core]
            minio[("minio\nwarehouse + checkpoint")]
            pg[("postgres\niceberg catalog")]
        end
    end

    prod -->|"produce JSON\nlocalhost:9092"| kafka
    kafka -->|"readStream\nkafka:29092"| stream
    stream -->|"append Iceberg\n(data + snapshot)"| minio
    stream -->|"commit metadata pointer"| pg
    stream -->|"checkpoint offsets"| minio
```

## Batch vs stream (same engine, same table model)

```mermaid
flowchart TB
    subgraph batch [Batch - Phases 4-6]
        b1["spark.read...\n(bounded)"] --> b2["write / CTAS\nIceberg tables"]
    end
    subgraph strm [Stream - Phase 7]
        s1["spark.readStream (kafka)\n(unbounded table)"] --> s2["writeStream append\n+ checkpoint"]
    end
    note["Structured Streaming = the same DataFrame API,\ntreating the stream as an unbounded table."]
```

## The listener puzzle (why two addresses)

```mermaid
flowchart LR
    host["host client\n(producer)"] -->|localhost:9092| ext[EXTERNAL listener]
    net["in-network client\n(spark)"] -->|kafka:29092| int[INTERNAL listener]
    ext --> broker[(Kafka broker)]
    int --> broker
```

The broker advertises the address a client should use next; it must be reachable
*by that client*. Host and in-network clients need different addresses, hence two
advertised listeners.

## Verified

- Produce 2000 → stream → Bronze = **2000** rows.
- Re-run stream (no new events) → **2000** (exactly-once via checkpoint).
- Produce 500 more → re-run → **2500** (incremental append of new offsets only).
- Event-type funnel honored; Iceberg hidden partition `days(event_ts)`; 1 data
  file per micro-batch.
