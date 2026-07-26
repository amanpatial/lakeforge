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

# Airflow / Spark live in overlay files so the root compose stays readable.
AIRFLOW_FILES=(-f docker-compose.yml -f docker/airflow.yml)
SPARK_FILES=(-f docker-compose.yml -f docker/spark.yml)
# down/reset should tear down anything any command may have started.
ALL_FILES=(-f docker-compose.yml -f docker/airflow.yml -f docker/spark.yml)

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
    echo "Usage: $0 [up|airflow|spark|down|reset]"
    exit 1
    ;;
esac
