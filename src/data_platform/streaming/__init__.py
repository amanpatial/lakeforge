"""Streaming helpers (Phase 7).

`events.py` is PURE (stdlib only) so it can be unit-tested without Kafka.
`producer.py` imports the Kafka client lazily, so importing this package (or
running the unit tests) never requires kafka-python to be installed.
"""
