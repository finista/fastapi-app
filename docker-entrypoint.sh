#!/bin/sh
set -e

echo "Running migrations"
alembic upgrade head

echo "Starting app"
exec uvicorn src.main:app \
  --port "${PORT:-8000}" \
  --host "${HOST:-0.0.0.0}" \
  --workers "${WORKERS:-1}" \
  --proxy-headers \
  --forwarded-allow-ips "*"
