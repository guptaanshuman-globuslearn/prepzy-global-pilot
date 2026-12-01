#!/usr/bin/env bash
# Nightly pg_dump of the managed database to a private DigitalOcean Spaces bucket (docs/HOSTING_DIGITALOCEAN.md step 10).
# Needs rclone configured for the deploy user with a remote named `spaces`
# (provider DigitalOcean, endpoint blr1.digitaloceanspaces.com, a key limited to the bucket).
# Install as cron (as root):
#   echo '30 21 * * * deploy /opt/prepzy/app/deploy/backup.sh >> /var/log/prepzy-backup.log 2>&1' > /etc/cron.d/prepzy-backup
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/prepzy/app}"
BUCKET="${BACKUP_BUCKET:-prepzy-backups}"
cd "$APP_DIR"
DATABASE_URL="$(grep -E '^DATABASE_URL=' .env | cut -d= -f2-)"
export DATABASE_URL

f="/tmp/prepzy-$(date -u +%F).dump"
trap 'rm -f "$f"' EXIT
docker run --rm -e DATABASE_URL postgres:16-alpine sh -c 'pg_dump --format=custom "$DATABASE_URL"' > "$f"
[[ -s "$f" ]] || { echo "empty dump" >&2; exit 1; }
rclone copyto "$f" "spaces:$BUCKET/$(basename "$f")"
echo "$(date -u +%FT%TZ) backed up $(basename "$f") ($(du -h "$f" | cut -f1))"
