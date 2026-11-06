#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
POSTGRES_BIN="/usr/lib/postgresql/18/bin"
POSTGRES_DATA="${PROJECT_ROOT}/.postgres-data"

if ! "${POSTGRES_BIN}/pg_ctl" -D "${POSTGRES_DATA}" status >/dev/null 2>&1; then
    echo "PostgreSQL is already stopped."
    exit 0
fi

"${POSTGRES_BIN}/pg_ctl" -D "${POSTGRES_DATA}" stop -m fast

