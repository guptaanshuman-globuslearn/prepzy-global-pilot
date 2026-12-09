# Deploying to DigitalOcean (Droplet + Managed PostgreSQL)

The runnable version of `docs/HOSTING_DIGITALOCEAN.md` path A, for release tag `pilot-release-2026-12-02`.
The developer's main document is `docs/PILOT_PACK_2026-12-01.md` section 6; every variable is in
`docs/ENVIRONMENT_VARIABLES.md`; rollback is `docs/ROLLBACK_PLAN.md` (it says `/srv/prepzy` and the root compose
file; on this server use `/opt/prepzy/app` and the commands at the bottom of this file).

| File | Where it runs | What it does |
|---|---|---|
| `bootstrap_droplet.sh` | Droplet, as root, once | `deploy` user, Docker, Caddy, ufw, unattended upgrades, SSH hardening |
| `Caddyfile` | `/etc/caddy/Caddyfile` | HTTPS for `app.global.prepzy.ai` -> `127.0.0.1:8000` (no `basic_auth`: owner decision D41) |
| `docker-compose.prod.yml` | Droplet | `migrate` (per release), `app`, `scheduler`; no local DB or Mailpit |
| `deploy.sh <ref>` | Droplet, as deploy | fetch, build, config check, backup, migrate, restart, health check |
| `backup.sh` | Droplet cron | nightly `pg_dump` to a Spaces bucket |

## 1. DigitalOcean panel (region BLR1, same VPC)

1. Managed PostgreSQL 16 `prepzy-db`: database `prepzy`, user `prepzy_app`; copy the **VPC** connection string.
2. Droplet Ubuntu 24.04, 2 vCPU / 4 GiB, SSH key, monitoring; assign a **Reserved IP**.
3. Database > Trusted sources: only the Droplet.
4. Cloud Firewall: inbound 22 from your IP, 80 + 443 from anywhere.
5. DNS: `A app.global.prepzy.ai -> <Reserved IP>`.

## 2. Bootstrap the server

```bash
scp deploy/bootstrap_droplet.sh root@<ip>:
ssh root@<ip> bash bootstrap_droplet.sh
```

## 3. Database ownership (PostgreSQL 15+ denies CREATE on `public` to non-owners)

```bash
ssh deploy@<ip>
docker run --rm -it postgres:16-alpine psql "<doadmin VPC connection string, database prepzy>" \
  -c "GRANT ALL ON DATABASE prepzy TO prepzy_app;" -c "GRANT ALL ON SCHEMA public TO prepzy_app;"
```

## 4. Code

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 -C prepzy-droplet && cat ~/.ssh/id_ed25519.pub
# GitHub > repo > Settings > Deploy keys > Add (read-only)
git clone git@github.com:guptaanshuman-globuslearn/prepzy-global-pilot.git /opt/prepzy/app
```

## 5. Secrets: `/opt/prepzy/app/.env`

```bash
cd /opt/prepzy/app && cp .env.example .env && chmod 600 .env
openssl rand -hex 32; openssl rand -hex 32   # PREPZY_AUTH_SECRET, PROFILE_SECRET
openssl rand -hex 24; openssl rand -hex 24   # PREPZY_METRICS_TOKEN, PREPZY_ADMIN_TOKEN
nano .env
```

Set: `PREPZY_ENV=production`, `PREPZY_PUBLIC_URL=https://app.global.prepzy.ai`, `PREPZY_SITE_URL`, `DATABASE_URL`,
the four secrets, `PREPZY_TRUSTED_PROXIES=172.16.0.0/12`, `PREPZY_SMTP_*` (port 2587/2525; DO blocks 25/465/587),
`PREPZY_MAIL_FROM`, `PREPZY_ALERT_EMAIL`, `PREPZY_AI_DAILY_CAP_USD`,
`PREPZY_AI_MONTHLY_CAP_USD`. Keep `PREPZY_SIGNUP_MODE=verify`. **Never set** `PREPZY_LOCAL_STACK` or `PREPZY_CMS_DEV_LOGIN`.
Leave the AI lines for step 8.

## 6. HTTPS

```bash
sudo cp deploy/Caddyfile /etc/caddy/Caddyfile && sudo systemctl reload caddy
```

## 7. Deploy

```bash
deploy/deploy.sh pilot-release-2026-12-02      # or: main
curl https://app.global.prepzy.ai/readyz
```
The config check must print "ready for production"; it exits 1 and stops the deploy while any problem remains.

## 8. Turn the pilot features on (pilot pack section 6, step 7)

```bash
cd /opt/prepzy/app
C="docker compose -f deploy/docker-compose.prod.yml --env-file .env"
# in .env: PREPZY_LLM=openai  PREPZY_LLM_MODEL=gpt-6-luna  PREPZY_UNPINNED_MODEL_ALLOW=gpt-6-luna
#          OPENAI_API_KEY=...  PREPZY_MATHPIX_APP_ID=...  PREPZY_MATHPIX_APP_KEY=...
$C up -d app scheduler
$C run --rm --no-deps app python scripts/pilot_enable.py            # dry run: read it
$C run --rm --no-deps app python scripts/pilot_enable.py --apply
# in .env: PREPZY_TRANSCRIPTION_V2=1
$C up -d app scheduler
$C run --rm --no-deps app python scripts/verify_providers.py         # must PASS for OpenAI and Mathpix
```
Also set monthly spend limits and alerts in the OpenAI and Mathpix dashboards (keys are not rotated: D42).

## 9. Backups and monitoring

```bash
sudo apt -y install rclone && rclone config     # remote "spaces": s3 > DigitalOcean, endpoint blr1.digitaloceanspaces.com
echo '30 21 * * * deploy /opt/prepzy/app/deploy/backup.sh >> /var/log/prepzy-backup.log 2>&1' | sudo tee /etc/cron.d/prepzy-backup
sudo touch /var/log/prepzy-backup.log && sudo chown deploy /var/log/prepzy-backup.log
deploy/backup.sh
```
Spaces bucket `prepzy-backups` (BLR1, private, lifecycle 35 days). DO alerts (CPU/memory/disk > 80%), uptime check
on `/healthz`. Once backups work, `deploy.sh` takes a backup before every migration.

## 10. Before inviting testers (pilot pack section 6, steps 5-11)

- `scripts/smoke.sh https://app.global.prepzy.ai`; mail end to end (sign-up link, "Send the link again", reviews-due email).
- `scripts/regression.sh full` on the server with `PREPZY_TEST_POSTGRES_URL` pointing at a **scratch** database.
- Real-device test (iPad + Pencil, Android + stylus, iPhone camera).
- Two staff accounts with a second factor; one backup restore drill.
- Tell the owner it is live; the owner records the dated risk acceptance first.

## Day to day and rollback

```bash
cd /opt/prepzy/app
C="docker compose -f deploy/docker-compose.prod.yml --env-file .env"
$C ps;  $C logs -f app;  $C up -d app scheduler        # last one after editing .env
deploy/deploy.sh <previous-tag>                         # code rollback; migrations only add, so old code runs fine
```
Handwriting trouble: CMS > Feature flags > `transcription_v2` > Paused. Database restore: `docs/ROLLBACK_PLAN.md`
(owner's go-ahead needed).

## Automatic deploys (GitHub Actions)

`.github/workflows/deploy-droplet.yml` runs `deploy/deploy.sh <commit>` on this server over SSH after every push to
`main` whose CI passes, and on demand (Actions > "Deploy to Droplet" > Run workflow, with any branch, tag or commit;
run it with the previous tag to roll back). One-time setup, in the repository's Settings > Secrets and variables >
Actions (secrets, best in an environment named `production`):

| Secret | Value |
|---|---|
| `DROPLET_HOST` | `168.144.0.223` |
| `DROPLET_USER` | `deploy` |
| `DROPLET_SSH_KEY` | a private key whose `.pub` is in `/home/deploy/.ssh/authorized_keys`; use a key made only for CI |
| `DROPLET_SSH_PASSPHRASE` | only if that key has one |
| `DROPLET_KNOWN_HOSTS` | `ssh-keyscan -t ed25519 168.144.0.223`, compared once with the server's own fingerprint |

The Cloud Firewall must let GitHub's runners reach port 22 (or run the job on a self-hosted runner).
