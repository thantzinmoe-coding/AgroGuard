#!/bin/sh
set -eu

# Optional pre-start Alembic migration hook for standalone API containers.
# The combined Railway supervisor runs migrations itself via AGROGUARD_RUN_MIGRATIONS.
if [ "${AGROGUARD_ENTRYPOINT_MIGRATE:-false}" = "true" ]; then
    echo "[entrypoint] Running Alembic database migrations..."
    (
        cd /app/backend/agroguard
        PYTHONPATH=/app/backend/agroguard/src alembic upgrade head
    )
fi

exec "$@"
