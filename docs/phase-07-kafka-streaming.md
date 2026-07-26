# Phase 7 — Apache Kafka: Streaming Ingestion

---

## 1. Concept

Everything so far has been **batch**: extract on a schedule, land files, process a
day's partition. Phase 7 introduces **streaming**: events arrive continuously and
are ingested as they happen.

We add **Apache Kafka** as a durable event log, a Python **producer** that emits a
realistic **clickstream** (page views, product views, add-to-cart, purchases…),
and a **Spark Structured Streaming** job that consumes the topic and materializes
it into a **Bronze Iceberg table** — with a checkpoint for exactly-once ingestion.

```
producer ──▶ Kafka topic (durable, replayable log) ──▶ Spark Structured Streaming ──▶ Bronze Iceberg table
 (host)          clickstream_events                        (checkpointed)              bronze.clickstream_events
```

A key mental model: **Kafka's topic IS the raw immutable layer** for streams. Its
retention log is the source of truth; Spark just projects it into the lakehouse.

---

## 2. Why enterprises use it

- **Decoupling.** Producers and consumers don't know about each other. Add a new
  consumer (fraud detection, real-time dashboards) without touching producers.
- **Durability + replay.** Events persist in the log for a retention window. A
  broken consumer can be fixed and **replay** from an earlier offset — you don't
  lose data because a downstream was down.
- **Backpressure + buffering.** Kafka absorbs traffic spikes; consumers read at
  their own pace instead of overwhelming a database.
- **Ordering + partitioning.** Within a partition, order is guaranteed. Keying by
  `session_id` keeps a session's events together and ordered.
- **The backbone of real-time.** Kafka is the de facto standard feeding stream
  processors (Spark, Flink), search indexes, caches, and warehouses.

---

## 3. Why these technologies were chosen

- **Apache Kafka (KRaft mode)** — the industry-standard event log. KRaft means
  Kafka runs its own consensus (no ZooKeeper), so a single container is broker +
  controller: fewer moving parts for a lab, same API as production.
- **Spark Structured Streaming** — we already run Spark + Iceberg, and Structured
  Streaming treats a stream as an *unbounded table*: the **same DataFrame API** as
  batch, plus checkpointing for exactly-once. One engine, batch and stream.
- **`kafka-python` producer** — pure-python, installs cleanly on the host; the
  producer is a thin client while all heavy lifting is Spark's.
- **Bronze Iceberg table (not raw JSONL)** — streaming writes commit as Iceberg
  snapshots (ACID), so consumers always see a consistent table, and hidden
  partitioning (`days(event_ts)`) organizes files automatically.

---

## 4. Alternative technologies

| We chose | Alternatives | Why not (here) |
| --- | --- | --- |
| Apache Kafka | Redpanda, RabbitMQ, AWS Kinesis, Pulsar | Redpanda is Kafka-compatible and lighter (good option!), but Kafka is the reference implementation to learn. RabbitMQ is a task queue, not a replayable log. Kinesis is cloud-only (rule violation). |
| KRaft (no ZooKeeper) | ZooKeeper-based Kafka | ZooKeeper is deprecated for Kafka; KRaft is the present and future. |
| Spark Structured Streaming | Apache Flink, Kafka Streams, Kafka Connect | Flink is superb for streaming but adds a whole new engine. Kafka Streams/Connect are JVM-library/config approaches. We reuse Spark for one mental model across batch + stream. |
| `availableNow` trigger | continuous `processingTime` trigger | `availableNow` drains the topic once and stops — deterministic and verifiable for a lab. The code comment shows the one-line switch to run forever. |

---

## 5. Tradeoffs

- **Streaming adds operational surface.** Checkpoints, offsets, and a long-running
  query are more to reason about than a cron batch. The payoff is freshness.
- **Small-files pressure.** Each micro-batch writes new file(s) (we saw 2 files for
  2 batches). Real streaming pipelines schedule Iceberg **compaction**
  (`rewrite_data_files`) to keep file counts healthy.
- **Exactly-once needs a durable checkpoint.** We checkpoint to MinIO so re-runs
  resume correctly. Lose the checkpoint and you'd reprocess from `earliest`.
- **At-least-once vs exactly-once.** Spark + Iceberg gives exactly-once *into the
  table*; the producer side uses `acks=all` for durability. True end-to-end
  exactly-once also needs idempotent/transactional producers (out of scope here).

---

## 6. Folder walkthrough

```
docker/
├── kafka.yml                        # KRaft broker, dual listeners (host + internal)
└── spark.Dockerfile                 # + Kafka connector jars (spark-sql-kafka, kafka-clients, ...)

src/data_platform/streaming/
├── events.py                        # PURE deterministic clickstream generator (unit-tested)
└── producer.py                      # kafka-python producer (lazy import), CLI

spark/jobs/
└── stream_clickstream_bronze.py     # Structured Streaming: Kafka -> Bronze Iceberg

tests/unit/
└── test_events.py                   # generator determinism + domain tests
```

The **listener puzzle** (the classic Kafka-in-Docker gotcha) is solved in
`kafka.yml`: two advertised listeners — `kafka:29092` for in-network clients (the
Spark job) and `localhost:9092` for host clients (the producer). One address would
break one client type.

---

## 7. Implementation

```bash
# 1. Start core + Spark + Kafka (rebuilds the Spark image with connector jars)
./scripts/dev-setup.sh kafka

# 2. Produce a clickstream (host venv; install once: pip install -e ".[dev,streaming]")
python -m data_platform.streaming.producer --count 2000

# 3. Drain the topic into the Bronze Iceberg table
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/stream_clickstream_bronze.py
```

Design points:

- **Deterministic generator.** `events.py` is seeded and stdlib-only, so it's
  unit-testable and reproducible. Ids reuse the batch ranges (customers 1–500,
  products 1–120) so events can later join to the Gold dimensions.
- **Schema-on-read.** Kafka values are opaque bytes; the job applies a schema with
  `from_json`, casts `event_ts` to a real timestamp, and adds audit columns
  (`_source`, `_kafka_partition`, `_kafka_offset`, `_ingest_ts`).
- **Iceberg streaming sink.** `writeStream.format("iceberg").outputMode("append")`
  with a `checkpointLocation` on MinIO; partitioned by `days(event_ts)`.

---

## 8. Testing

**Unit tests** (`test_events.py`, no Kafka needed): determinism per seed, event
domains (valid types, id ranges, product_id only on product events), and
monotonically increasing timestamps.

**End-to-end verification** (observed):

| Step | Action | Result |
| --- | --- | --- |
| 1 | Produce 2000 events, run stream | Bronze table = **2000** rows |
| 2 | Re-run stream (no new events) | still **2000** — exactly-once, no duplicates |
| 3 | Produce 500 more, re-run stream | **2500** — only new offsets consumed |
| 4 | Inspect data | funnel weights honored; partition `days(event_ts)`, 2 files (1 per batch) |

Full Python suite: **50 passed, 1 skipped**; `ruff` clean.

---

## 9. Common mistakes

- **Advertised-listener misconfig.** The #1 Kafka-in-Docker failure: the broker
  advertises an address the client can't reach. Use two listeners (host vs
  internal), as we do.
- **Missing connector jars.** `spark-sql-kafka-0-10` needs `kafka-clients`,
  `commons-pool2`, and the token provider — all four, version-matched, or you get
  `ClassNotFound` at stream start.
- **No / ephemeral checkpoint.** Without a durable `checkpointLocation` you lose
  exactly-once and re-read from `earliest` (duplicates).
- **Ignoring small files.** Every micro-batch writes files; schedule Iceberg
  compaction in real pipelines.
- **Requiring kafka-python everywhere.** We keep `events.py` pure and import the
  Kafka client lazily, so unit tests and imports don't need the client installed.

---

## 10. Next step

**Phase 8 — FastAPI serving layer.** Expose the Gold marts (and now streaming
Bronze) through a clean REST API, so applications and the eventual RAG/AI layer can
query curated data without touching Spark or the lake directly.
