#!/usr/bin/env bash
# Release a git ref (branch, tag or commit) on the Droplet. Run as `deploy` from anywhere:
#   /opt/prepzy/app/deploy/deploy.sh main
#   /opt/prepzy/app/deploy/deploy.sh pilot-freeze-2026-11-30
set -euo pipefail

REF="${1:?usage: deploy.sh <git ref>}"
APP_DIR="${APP_DIR:-/opt/prepzy/app}"
cd "$APP_DIR"

[[ -f .env ]] || { echo ".env missing in $APP_DIR (copy .env.example, fill it, chmod 600)" >&2; exit 1; }
compose() { docker compose -f deploy/docker-compose.prod.yml --env-file .env "$@"; }

echo "==> fetch $REF"
git fetch --tags --prune origin
git checkout --quiet "$REF"
git rev-parse --abbrev-ref HEAD | grep -qx HEAD || git pull --ff-only origin "$REF"
echo "    at $(git rev-parse --short HEAD)"

echo "==> build"
compose build app

echo "==> production config check"
compose run --rm --no-deps app python -m prepzy_check.config check

echo "==> pre-release backup (docs/ROLLBACK_PLAN.md)"
if command -v rclone >/dev/null && rclone listremotes 2>/dev/null | grep -q '^spaces:'; then
  deploy/backup.sh
else
  echo "    !! rclone remote 'spaces' not configured: NO backup taken (set it up before inviting students)"
fi

echo "==> migrate"
compose --profile release run --rm --no-deps migrate

echo "==> start app + scheduler"
compose up -d app scheduler
compose ps

echo "==> health"
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8000/readyz >/dev/null; then echo "    ready"; break; fi
  [[ $i -eq 30 ]] && { echo "!! /readyz not ready after 60s"; compose logs --tail 80 app; exit 1; }
  sleep 2
done

PUBLIC_URL="$(grep -E '^PREPZY_PUBLIC_URL=' .env | cut -d= -f2- || true)"
[[ -n "$PUBLIC_URL" ]] && curl -fsS -o /dev/null -w "    public %{http_code} $PUBLIC_URL/healthz\n" "$PUBLIC_URL/healthz" || true

docker image prune -f >/dev/null
echo "==> deployed $(git rev-parse --short HEAD)"
