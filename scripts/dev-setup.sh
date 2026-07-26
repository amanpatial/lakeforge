#!/usr/bin/env bash
# =============================================================================
# dev-setup.sh - one command to bring up the platform for local development.
# =============================================================================
# WHY a setup script: onboarding a new engineer should be "clone + run one
# command". Every manual step is a chance to get the environment wrong.
#
# Usage:
#     ./scripts/dev-setup.sh          # start services + wait for health
#     ./scripts/dev-setup.sh down     # stop services (keep data)
#     ./scripts/dev-setup.sh reset    # stop services + delete all data volumes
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
  down)
    echo ">>> Stopping services (data volumes preserved)..."
    docker compose down
    ;;
  reset)
    echo ">>> Stopping services and DELETING all data volumes..."
    docker compose down -v
    ;;
  *)
    echo "Unknown command: ${CMD}"
    echo "Usage: $0 [up|down|reset]"
    exit 1
    ;;
esac
