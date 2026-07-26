# =============================================================================
# dbt image (Phase 6): dbt Core + the Spark adapter (thrift/HiveServer2).
# =============================================================================
# dbt connects to the Spark Thrift Server and issues SQL to build the Gold
# models as Iceberg tables. The Spark adapter's `thrift` method needs PyHive,
# which pulls SASL libraries - hence libsasl2-dev + a compiler at build time.
# =============================================================================
FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libsasl2-dev libsasl2-2 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "dbt-spark[PyHive]>=1.8,<2.0"

WORKDIR /opt/dbt
# Project + profiles are mounted here at runtime; keep them co-located.
ENV DBT_PROFILES_DIR=/opt/dbt

# Idle so we can `docker exec` dbt commands on demand.
ENTRYPOINT ["sleep", "infinity"]
