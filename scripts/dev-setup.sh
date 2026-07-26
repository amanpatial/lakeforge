#!/usr/bin/env bash
# =============================================================================
# dev-setup.sh - one command to bring up the platform for local development.
# =============================================================================
# WHY a setup script: onboarding a new engineer should be "clone + run one
# command". Every manual step is a chance to get the environment wrong.
#
# Usage:
#     ./scripts/dev-setup.sh            # start core (Postgres + MinIO)
#     ./scripts/dev-setup.sh airflow    # start core + Airflow (Phase 3, builds image)
#     ./scripts/dev-setup.sh spark      # start core + Spark (Phase 4, builds image)
#     ./scripts/dev-setup.sh dbt        # start core + Spark + Thrift Server + dbt (Phase 6)
#     ./scripts/dev-setup.sh kafka      # start core + Spark + Kafka (Phase 7, builds image)
#     ./scripts/dev-setup.sh api        # start core + FastAPI serving layer (Phase 8)
#     ./scripts/dev-setup.sh dashboard  # start core + API + Streamlit dashboard (Phase 9)
#     ./scripts/dev-setup.sh ai         # start core + API + Qdrant + build index (Phase 10)
#     ./scripts/dev-setup.sh down       # stop everything (keep data)
#     ./scripts/dev-setup.sh reset      # stop everything + delete all data volumes
# =============================================================================

set -euo pipefail

# Resolve the repo root regardless of where the script is invoked from.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${ROOT_DIR}"

# Ensure a .env exists so docker compose and the app share config.
if [[ ! -f .env ]]; then
  echo "No .env found - creating one from .env.example"
  cp .env.example .env
fi

# Airflow / Spark / dbt live in overlay files so the root compose stays readable.
AIRFLOW_FILES=(-f docker-compose.yml -f docker/airflow.yml)
SPARK_FILES=(-f docker-compose.yml -f docker/spark.yml)
# dbt needs the Spark image (Thrift Server) too, so it layers on the spark overlay.
DBT_FILES=(-f docker-compose.yml -f docker/spark.yml -f docker/dbt.yml)
# Kafka: broker + Spark (the streaming consumer runs in the spark container).
KAFKA_FILES=(-f docker-compose.yml -f docker/spark.yml -f docker/kafka.yml)
# API: only needs core (reads Iceberg directly via PyIceberg, no Spark).
API_FILES=(-f docker-compose.yml -f docker/api.yml)
# Dashboard: the Streamlit UI consumes the API, so it layers on the api overlay.
DASHBOARD_FILES=(-f docker-compose.yml -f docker/api.yml -f docker/dashboard.yml)
# AI: the RAG endpoints live in the API; Qdrant is the vector store.
AI_FILES=(-f docker-compose.yml -f docker/api.yml -f docker/ai.yml)
# down/reset should tear down anything any command may have started.
ALL_FILES=(-f docker-compose.yml -f docker/airflow.yml -f docker/spark.yml -f docker/dbt.yml -f docker/kafka.yml -f docker/api.yml -f docker/dashboard.yml -f docker/ai.yml)

CMD="${1:-up}"

case "${CMD}" in
  up)
    echo ">>> Starting PostgreSQL + MinIO (and creating buckets)..."
    docker compose up -d
    echo ">>> Waiting for services to report healthy..."
    # createbuckets exits 0 after buckets exist; that's our readiness signal.
    docker compose up createbuckets
    echo ""
    echo "Platform is up."
    echo "  Postgres : localhost:${POSTGRES_PORT:-5432}"
    echo "  MinIO S3 : http://localhost:${MINIO_API_PORT:-9000}"
    echo "  MinIO UI : http://localhost:${MINIO_CONSOLE_PORT:-9001}  (user: ${MINIO_ROOT_USER:-minioadmin})"
    ;;
  airflow)
    echo ">>> Building + starting core services AND Airflow (LocalExecutor)..."
    docker compose "${AIRFLOW_FILES[@]}" up -d --build
    echo ">>> Ensuring medallion buckets exist..."
    docker compose up createbuckets
    echo ""
    echo "Platform + Airflow are up."
    echo "  Airflow UI : http://localhost:8080  (user: admin / pass: admin)"
    echo "  MinIO UI   : http://localhost:${MINIO_CONSOLE_PORT:-9001}"
    echo "  Postgres   : localhost:${POSTGRES_PORT:-5432}"
    echo ""
    echo "Note: the webserver may take ~30-60s to report healthy on first boot."
    ;;
  spark)
    echo ">>> Building + starting core services AND Spark (local[*])..."
    docker compose "${SPARK_FILES[@]}" up -d --build
    echo ">>> Ensuring medallion + warehouse buckets exist..."
    docker compose up createbuckets
    echo ">>> Ensuring Iceberg catalog database exists (Phase 5)..."
    # JDBC-catalog metadata lives in a dedicated DB on the source postgres.
    # createdb is idempotent-by-guard: it errors if the DB already exists.
    docker compose exec -T postgres sh -lc \
      'createdb -U "$POSTGRES_USER" "${ICEBERG_CATALOG_DB:-iceberg}" 2>/dev/null \
        && echo "  created ${ICEBERG_CATALOG_DB:-iceberg}" \
        || echo "  ${ICEBERG_CATALOG_DB:-iceberg} already present"'
    echo ""
    echo "Platform + Spark are up."
    echo "  Spark node : container 'dp_spark' (idle; exec spark-submit into it)"
    echo "  MinIO UI   : http://localhost:${MINIO_CONSOLE_PORT:-9001}"
    echo ""
    echo "Build Bronze (Phase 4):"
    echo "  docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \\"
    echo "      /opt/app/spark/jobs/build_bronze.py --ingest-date \$(date -u +%F)"
    echo "Build Silver Iceberg tables (Phase 5):"
    echo "  docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \\"
    echo "      /opt/app/spark/jobs/build_silver.py --ingest-date \$(date -u +%F)"
    ;;
  dbt)
    echo ">>> Building + starting core, Spark, the Spark Thrift Server, and dbt..."
    docker compose "${DBT_FILES[@]}" up -d --build
    echo ">>> Ensuring medallion + warehouse buckets exist..."
    docker compose up createbuckets
    echo ">>> Ensuring Iceberg catalog database exists..."
    docker compose exec -T postgres sh -lc \
      'createdb -U "$POSTGRES_USER" "${ICEBERG_CATALOG_DB:-iceberg}" 2>/dev/null \
        && echo "  created ${ICEBERG_CATALOG_DB:-iceberg}" \
        || echo "  ${ICEBERG_CATALOG_DB:-iceberg} already present"'
    echo ">>> Ensuring Iceberg 'default' namespace exists (Spark sessions open there)..."
    # Run from /tmp so spark-sql can create its Derby scratch metastore.
    docker compose "${DBT_FILES[@]}" exec -T -w /tmp spark \
      /opt/spark/bin/spark-sql -e "CREATE NAMESPACE IF NOT EXISTS lakehouse.default" \
      >/dev/null 2>&1 && echo "  ok" || echo "  (will be created on first Silver build)"
    echo ""
    echo "Platform + Spark Thrift Server + dbt are up."
    echo "  Thrift/HiveServer2 : localhost:10000"
    echo ""
    echo "Build the Gold models (Phase 6) once Silver exists:"
    echo "  docker exec dp_dbt dbt build"
    echo ""
    echo "Note: the Thrift Server can take ~30-45s to accept connections on first boot."
    ;;
  kafka)
    echo ">>> Building + starting core, Spark, and Kafka (KRaft)..."
    docker compose "${KAFKA_FILES[@]}" up -d --build
    echo ">>> Ensuring medallion + warehouse buckets exist..."
    docker compose up createbuckets
    echo ">>> Ensuring Iceberg catalog database exists..."
    docker compose exec -T postgres sh -lc \
      'createdb -U "$POSTGRES_USER" "${ICEBERG_CATALOG_DB:-iceberg}" 2>/dev/null \
        && echo "  created ${ICEBERG_CATALOG_DB:-iceberg}" \
        || echo "  ${ICEBERG_CATALOG_DB:-iceberg} already present"'
    echo ""
    echo "Platform + Spark + Kafka are up."
    echo "  Kafka (host)     : localhost:9092"
    echo "  Kafka (internal) : kafka:29092"
    echo ""
    echo "1) Produce clickstream events (host venv, needs the 'streaming' extra):"
    echo "     python -m data_platform.streaming.producer --count 2000"
    echo "2) Stream them into the Bronze Iceberg table:"
    echo "     docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \\"
    echo "         /opt/app/spark/jobs/stream_clickstream_bronze.py"
    echo ""
    echo "Note: the broker can take ~20-30s to report healthy on first boot."
    ;;
  api)
    echo ">>> Building + starting core AND the FastAPI serving layer..."
    docker compose "${API_FILES[@]}" up -d --build
    echo ">>> Ensuring medallion + warehouse buckets exist..."
    docker compose up createbuckets
    echo ""
    echo "Platform + API are up."
    echo "  API       : http://localhost:8000"
    echo "  Swagger UI: http://localhost:8000/docs"
    echo ""
    echo "The API serves the Gold marts (and streaming Bronze). Build them first:"
    echo "  Phase 6:  ./scripts/dev-setup.sh dbt && docker exec dp_dbt dbt build"
    echo "  Phase 7:  ./scripts/dev-setup.sh kafka  (+ produce + stream)"
    ;;
  dashboard)
    echo ">>> Building + starting core, the API, and the Streamlit dashboard..."
    docker compose "${DASHBOARD_FILES[@]}" up -d --build
    echo ">>> Ensuring medallion + warehouse buckets exist..."
    docker compose up createbuckets
    echo ""
    echo "Platform + API + Dashboard are up."
    echo "  Dashboard : http://localhost:8501"
    echo "  API       : http://localhost:8000  (Swagger: /docs)"
    ;;
  ai)
    echo ">>> Building + starting core, the API (with AI deps), and Qdrant..."
    docker compose "${AI_FILES[@]}" up -d --build
    echo ">>> Ensuring medallion + warehouse buckets exist..."
    docker compose up createbuckets
    echo ""
    echo ">>> Building the vector index (Gold products + curated knowledge)..."
    echo "    (first run downloads the embedding model; this can take a minute)"
    docker exec dp_api python -m data_platform.ai.indexer || \
      echo "    Index build skipped/failed - run it after Gold exists: docker exec dp_api python -m data_platform.ai.indexer"
    echo ""
    echo "Platform + API + Qdrant are up."
    echo "  RAG ask  : http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy"
    echo "  API docs : http://localhost:8000/docs"
    echo "  Qdrant UI: http://localhost:6333/dashboard"
    ;;
  down)
    echo ">>> Stopping all services (data volumes preserved)..."
    docker compose "${ALL_FILES[@]}" down
    ;;
  reset)
    echo ">>> Stopping all services and DELETING all data volumes..."
    docker compose "${ALL_FILES[@]}" down -v
    ;;
  *)
    echo "Unknown command: ${CMD}"
    echo "Usage: $0 [up|airflow|spark|dbt|kafka|api|dashboard|ai|down|reset]"
    exit 1
    ;;
esac
