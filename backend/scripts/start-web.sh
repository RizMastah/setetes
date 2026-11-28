#!/usr/bin/env sh
# Start command for the web service on Render (or any container host).
set -e
python manage.py migrate --noinput
if [ "${SEED_DEMO:-false}" = "true" ]; then
  # Seed in the background so the port opens right away (Render stops a deploy
  # that does not bind a port within a few minutes). The seed is one transaction
  # and is skipped when data already exists.
  python manage.py seed_demo --if-empty &
fi
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers "${WEB_CONCURRENCY:-2}" --timeout 60
