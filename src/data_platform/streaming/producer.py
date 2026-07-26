"""Kafka producer for the clickstream source (Phase 7).

Publishes generated events (events.py) to a Kafka topic. Run it from the host
(the EXTERNAL listener is exposed on localhost:9092):

    python -m data_platform.streaming.producer --count 2000

The Kafka client is imported LAZILY inside produce(), so importing this module
(or collecting the unit tests) never requires kafka-python.
"""

from __future__ import annotations

import argparse
import json
import os
import time

from data_platform.streaming.events import generate_events


def produce(
    count: int,
    *,
    topic: str,
    bootstrap_servers: str,
    seed: int = 42,
    rate_per_sec: float = 0.0,
) -> int:
    """Generate and send `count` events to `topic`. Returns messages sent.

    `rate_per_sec` > 0 throttles the send loop to roughly that many events per
    second (to simulate a live stream); 0 means "as fast as possible".
    """
    from kafka import KafkaProducer  # lazy: only needed at runtime

    producer = KafkaProducer(
        bootstrap_servers=bootstrap_servers,
        # Events are JSON; key by session so a session's events share a partition
        # (preserves per-session ordering).
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8") if k else None,
        acks="all",  # wait for the leader to persist - safest for a lab
        linger_ms=20,
    )

    sleep_s = 1.0 / rate_per_sec if rate_per_sec > 0 else 0.0
    sent = 0
    try:
        for event in generate_events(count, seed=seed):
            producer.send(topic, key=event["session_id"], value=event)
            sent += 1
            if sent % 500 == 0:
                print(f"  ...sent {sent}/{count}")
            if sleep_s:
                time.sleep(sleep_s)
    finally:
        producer.flush()
        producer.close()
    print(f"Produced {sent} events to topic '{topic}'.")
    return sent


def main() -> None:
    parser = argparse.ArgumentParser(description="Produce clickstream events to Kafka.")
    parser.add_argument("--count", type=int, default=2000, help="Number of events to send.")
    parser.add_argument(
        "--topic",
        default=os.environ.get("KAFKA_TOPIC_CLICKSTREAM", "clickstream_events"),
    )
    parser.add_argument(
        "--bootstrap-servers",
        default=os.environ.get("KAFKA_BOOTSTRAP_HOST", "localhost:9092"),
        help="Kafka bootstrap (host default: localhost:9092).",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--rate",
        type=float,
        default=0.0,
        help="Throttle to ~N events/sec (0 = as fast as possible).",
    )
    args = parser.parse_args()

    produce(
        args.count,
        topic=args.topic,
        bootstrap_servers=args.bootstrap_servers,
        seed=args.seed,
        rate_per_sec=args.rate,
    )


if __name__ == "__main__":
    main()
