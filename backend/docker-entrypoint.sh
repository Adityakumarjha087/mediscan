#!/bin/sh
set -eu

case "${1:-web}" in
  web)
    python manage.py migrate --noinput
    python manage.py load_reference_data
    if [ "${SEED_DEMO:-false}" = "true" ]; then
      python manage.py shell -c "from apps.accounts.models import User; import sys; sys.exit(0 if User.objects.filter(email='demo@mediscan.dev').exists() else 1)" \
        || python manage.py seed_demo --languages en,hi,es
    fi
    exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers "${WEB_CONCURRENCY:-3}" \
      --timeout 120 --forwarded-allow-ips="*"
    ;;
  worker)
    exec celery -A config worker -B --schedule /tmp/celerybeat-schedule --loglevel=INFO \
      --concurrency "${CELERY_CONCURRENCY:-2}"
    ;;
  *)
    exec "$@"
    ;;
esac
