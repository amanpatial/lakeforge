# kafka/

**Active since Phase 7.**

Apache Kafka provides **streaming ingestion**: a durable, replayable event log. A
producer emits a clickstream; a Spark Structured Streaming job consumes it and
appends to a Bronze Iceberg table with an exactly-once checkpoint.

## Where the code lives

Rather than mirror everything under this folder, Phase 7 reuses the shared package
and the Spark/compose layout:

- **Broker** — `docker/kafka.yml` (KRaft, single node, dual listeners).
- **Spark connector jars** — `docker/spark.Dockerfile`.
- **Event generator (pure)** — `src/data_platform/streaming/events.py`.
- **Producer** — `src/data_platform/streaming/producer.py`
  (`python -m data_platform.streaming.producer`).
- **Streaming consumer (sink)** — `spark/jobs/stream_clickstream_bronze.py`.

## Run

```bash
# Start core + Spark + Kafka:
./scripts/dev-setup.sh kafka

# Produce events (host venv; install once: pip install -e ".[dev,streaming]"):
python -m data_platform.streaming.producer --count 2000

# Stream them into the Bronze Iceberg table:
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/stream_clickstream_bronze.py
```

## Key ideas

- **The topic is the raw layer.** Kafka's retained log is the source of truth;
  Spark projects it into `lakehouse.bronze.clickstream_events`.
- **Two listeners.** `localhost:9092` for host clients, `kafka:29092` for
  in-network clients — see `docker/kafka.yml` for the "listener puzzle".
- **Exactly-once.** The Structured Streaming checkpoint (on MinIO) tracks offsets,
  so re-runs never duplicate and pick up only new events.

See [`docs/phase-07-kafka-streaming.md`](../docs/phase-07-kafka-streaming.md) and
[`architecture/phase-07-diagram.md`](../architecture/phase-07-diagram.md).
