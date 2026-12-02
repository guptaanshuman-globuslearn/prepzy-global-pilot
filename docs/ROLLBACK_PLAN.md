# Rollback plan (pilot, 1 Dec 2026)

Goal: return to the previous good build in under 10 minutes, and restore the database if a release damaged data.
Rehearse it once before inviting students (pilot pack section 6) and after any release that adds a migration.

## Before every release
1. Tag the commit you deploy (`git tag -a pilot-<date>-<n>`); both sides refer to tags only.
2. Note the previous tag and the latest migration number (`ls src/prepzy_check/migrations | tail -1`).
3. Take a fresh database backup (`pg_dump`, as in `docs/HOSTING_DIGITALOCEAN.md` step 10) and confirm it is non-empty.

## Roll back the code (no data damage), under 10 minutes
```bash
cd /srv/prepzy && git fetch --tags && git checkout <previous-tag>
docker compose build app && docker compose up -d --no-deps app scheduler
curl -fsS https://app.global.prepzy.ai/healthz && curl -fsS https://app.global.prepzy.ai/readyz
```
Migrations only add tables and columns, so an older build runs on a newer schema; do not run old migrations backwards.
If the release only changed a feature flag, prefer turning the flag off in CMS > Feature flags (instant, audited).
For handwriting problems: CMS > Feature flags > `transcription_v2` > tick "Paused" > Save.

## Restore the database (data damaged), about 20 to 40 minutes
1. Stop writes: `docker compose stop app scheduler`.
2. Restore the last good dump into a NEW managed database (never over the live one first); check row counts of
   `accounts`, `attempts`, `mistakes`.
3. Point `DATABASE_URL` in `.env` at the restored database, check out the matching tag, start `app` and `scheduler`.
4. Run `/healthz`, `/readyz` and `scripts/regression.sh smoke`; sign in as a test student.
5. Tell the owner what was lost between the backup and the incident; record it in `docs/PILOT_PROGRESS.md`.

## Who decides
The developer may roll back code at once; a database restore needs the owner's go-ahead (data between the backup and
the incident is lost).
