#!/bin/sh
set -eu

if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
  alembic upgrade head
  if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
    python -m clausewise.seed
  fi
fi

exec "$@"
