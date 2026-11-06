#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
POSTGRES_BIN="/usr/lib/postgresql/18/bin"
POSTGRES_DATA="${PROJECT_ROOT}/.postgres-data"
POSTGRES_LOG="${PROJECT_ROOT}/.postgres-log"

set -a
source "${PROJECT_ROOT}/.env"
set +a

if "${POSTGRES_BIN}/pg_ctl" -D "${POSTGRES_DATA}" status >/dev/null 2>&1; then
    echo "PostgreSQL is already running on port ${POSTGRES_PORT}."
    exit 0
fi

"${POSTGRES_BIN}/pg_ctl" \
    -D "${POSTGRES_DATA}" \
    -l "${POSTGRES_LOG}" \
    -o "-p ${POSTGRES_PORT} -h 127.0.0.1 -k /tmp" \
    start

"${POSTGRES_BIN}/pg_isready" \
    -h 127.0.0.1 \
    -p "${POSTGRES_PORT}" \
    -d "${POSTGRES_DB}" \
    -U "${POSTGRES_USER}"

