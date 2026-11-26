#!/usr/bin/env bash
# End-to-end sample run against the live docker compose stack (synthetic data only).
#   ./scripts/smoke.sh            # assumes `docker compose up -d --build` is running
set -euo pipefail
cd "$(dirname "$0")/.."
BASE="${1:-http://localhost:20500}"

echo "== Stack status"
docker compose ps --format '{{.Name}}\t{{.Status}}'
echo "== Security headers"
curl -sI "$BASE/" | grep -iE "content-security-policy|x-frame-options|x-content-type-options|referrer-policy" || true
echo "== Containers run as non-root"
for c in mediscan-backend mediscan-worker mediscan-frontend; do
  printf '%s uid=%s\n' "$c" "$(docker exec "$c" id -u)"
done
echo "== Feature walkthrough"
python3 scripts/smoke_test.py "$BASE"
echo "== Extraction benchmark inside the worker image (text PDF + Tesseract OCR)"
docker exec mediscan-worker python manage.py evaluate_extraction --reports 20 --mode both 2>/dev/null | grep mode
