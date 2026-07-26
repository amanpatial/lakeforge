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

# Airflow lives in an overlay file so the root compose stays readable.
AIRFLOW_FILES=(-f docker-compose.yml -f docker/airflow.yml)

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
  down)
    echo ">>> Stopping all services (data volumes preserved)..."
    docker compose "${AIRFLOW_FILES[@]}" down
    ;;
  reset)
    echo ">>> Stopping all services and DELETING all data volumes..."
    docker compose "${AIRFLOW_FILES[@]}" down -v
    ;;
  *)
    echo "Unknown command: ${CMD}"
    echo "Usage: $0 [up|airflow|down|reset]"
    exit 1
    ;;
esac
