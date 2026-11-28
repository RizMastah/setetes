#!/usr/bin/env sh
# Celery worker with an embedded Beat scheduler (one process is enough for the demo).
set -e
exec celery -A config worker --beat --loglevel info --concurrency "${CELERY_CONCURRENCY:-2}"
