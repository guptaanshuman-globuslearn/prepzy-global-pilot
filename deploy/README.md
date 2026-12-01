# Deploying to DigitalOcean (Droplet + Managed PostgreSQL)

The runnable version of `docs/HOSTING_DIGITALOCEAN.md` path A. Read that doc for the reasons, sizing,
costs and the pre-launch checklist; this file is just the commands.

| File | Where it runs | What it does |
|---|---|---|
| `bootstrap_droplet.sh` | Droplet, as root, once | `deploy` user, Docker, Caddy, ufw, unattended upgrades, SSH hardening |
| `Caddyfile` | `/etc/caddy/Caddyfile` | HTTPS for `app.global.prepzy.ai` -> `127.0.0.1:8000` |
| `docker-compose.prod.yml` | Droplet | `migrate` (per release), `app`, `scheduler`; no local DB or Mailpit |
| `deploy.sh <ref>` | Droplet, as deploy | fetch, build, config check, migrate, restart, health check |
| `backup.sh` | Droplet cron | nightly `pg_dump` to a Spaces bucket |

## 1. Create in the DigitalOcean panel (region BLR1, same VPC)

1. **Managed PostgreSQL 16**, Basic 1 GiB single node, `prepzy-db`. Add database `prepzy` and user `prepzy_app`.
   Copy the **VPC/private** connection string (port 25060, `sslmode=require`).
2. **Droplet** Ubuntu 24.04, Basic 2 vCPU / 4 GiB, SSH key auth, monitoring on, `prepzy-app-1`. Assign a **Reserved IP**.
3. Database > Settings > **Trusted sources**: add only the Droplet.
4. **Cloud Firewall** on the Droplet: inbound 22 from your IP, 80 + 443 from anywhere.
5. **DNS**: `A  app.global.prepzy.ai -> <Reserved IP>`.

## 2. Bootstrap the server

```bash
scp deploy/bootstrap_droplet.sh root@<ip>:
ssh root@<ip> bash bootstrap_droplet.sh
```

## 3. Get the code (as deploy)

Give the server read-only access to the GitHub repo with a **deploy key**:

```bash
ssh deploy@<ip>
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 -C prepzy-droplet && cat ~/.ssh/id_ed25519.pub
# GitHub > repo > Settings > Deploy keys > Add (read-only), paste the key
git clone git@github.com:guptaanshuman-globuslearn/prepzy-global-pilot.git /opt/prepzy/app
```

## 4. Secrets

```bash
cd /opt/prepzy/app
cp .env.example .env && chmod 600 .env
openssl rand -hex 32   # PREPZY_AUTH_SECRET
openssl rand -hex 32   # PROFILE_SECRET (different value)
openssl rand -hex 24   # PREPZY_METRICS_TOKEN
openssl rand -hex 24   # PREPZY_ADMIN_TOKEN
nano .env
```

Must set: `PREPZY_ENV=production`, `PREPZY_PUBLIC_URL`, `PREPZY_SITE_URL`, `DATABASE_URL` (managed DB, `sslmode=require`),
the four secrets above, `PREPZY_TRUSTED_PROXIES=172.16.0.0/12`, `PREPZY_SMTP_*` + `PREPZY_MAIL_FROM` (provider on an
**alternate port like 2525**: DigitalOcean blocks 25/465/587), `OPENAI_API_KEY`, Mathpix keys, AI spend caps.
**Never set** `PREPZY_LOCAL_STACK` or `PREPZY_CMS_DEV_LOGIN`. Keep a copy of `.env` in a password manager.

## 5. HTTPS

```bash
sudo cp deploy/Caddyfile /etc/caddy/Caddyfile   # edit the host name if different
sudo systemctl reload caddy
```

## 6. Deploy (first time and every release)

```bash
/opt/prepzy/app/deploy/deploy.sh main
curl https://app.global.prepzy.ai/readyz
```

Rollback: `deploy.sh <previous tag or commit>` (works unless a migration was destructive; migrations are forward-only).

## 7. Backups and monitoring

```bash
sudo apt -y install rclone && rclone config     # remote "spaces": S3 > DigitalOcean, endpoint blr1.digitaloceanspaces.com
echo '30 21 * * * deploy /opt/prepzy/app/deploy/backup.sh >> /var/log/prepzy-backup.log 2>&1' | sudo tee /etc/cron.d/prepzy-backup
sudo touch /var/log/prepzy-backup.log && sudo chown deploy /var/log/prepzy-backup.log
```

Spaces bucket `prepzy-backups` (BLR1, private, lifecycle delete after 35 days). Add DigitalOcean alerts
(CPU / memory / disk > 80%) and an uptime check on `/healthz`. Then work through the checklist in
`docs/HOSTING_DIGITALOCEAN.md` section 9 before inviting users.

## Day-to-day

```bash
cd /opt/prepzy/app
docker compose -f deploy/docker-compose.prod.yml --env-file .env ps
docker compose -f deploy/docker-compose.prod.yml --env-file .env logs -f app
docker compose -f deploy/docker-compose.prod.yml --env-file .env restart app scheduler   # after editing .env
```
