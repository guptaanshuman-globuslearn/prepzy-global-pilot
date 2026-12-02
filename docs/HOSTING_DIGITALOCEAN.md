# Hosting the Prepzy pilot on DigitalOcean (20 Nov 2026)

Owner decision: the app is hosted on DigitalOcean. For the pilot, follow docs/PILOT_PACK_2026-12-01.md (section 6) and docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md first; where they disagree with this file, they win (skip the WhatsApp/AiSensy parts, key rotation and the counsel row for the pilot). This file was written as a companion to docs/HOSTING_PILOT_PACKAGE.md (superseded by the handover) and docs/42_DEPLOY_V016.md (the AWS-oriented first deploy, backups and launch checklist, whose application-level parts still apply). It covers a pilot of tens of users, then up to about 50.

**Nothing here has been run on a real DigitalOcean account.** Prices and limits below were read from DigitalOcean's own pages on 20 Nov 2026 and change; check the pricing pages before you buy. Where a step depends on something I could not confirm, it says "not verified".

## 1. Pick a path

| | A. One Droplet + Managed PostgreSQL (recommended) | B. App Platform + Managed PostgreSQL |
|---|---|---|
| Runs | The repo's `docker-compose.yml` services `migrate`, `app`, `scheduler`; Caddy for HTTPS | The repo's `Dockerfile` as a service, a pre-deploy job and a worker |
| You manage | The server (updates, firewall, Docker) | Almost nothing; DigitalOcean builds, deploys and terminates TLS |
| Client IP (matters, see 6.3) | You control it: Caddy on the same host, a known trusted proxy address | **Not verified**: how App Platform passes the visitor's address, and which proxy addresses to trust, was not found in its docs |
| Cost (pilot) | about US$44 a month | about US$50 to 57 a month (section 8) |
| Use it when | You have someone who can SSH in and patch a server | Nobody wants to run a server, and you accept testing the client-IP point first |

Both use **DigitalOcean Managed PostgreSQL** (not the compose `db` container) and need a **transactional email provider** (section 6.4: DigitalOcean blocks SMTP ports on Droplets).

Region: **BLR1 (Bangalore)** for a pilot in India. DigitalOcean's availability table lists BLR1 for Droplets, Managed PostgreSQL, Spaces (standard storage), App Platform (dynamic apps), Load Balancers and Container Registry (https://docs.digitalocean.com/products/platform/availability-matrix). Keep the Droplet, the database and the Spaces bucket in the same region and VPC.

## 2. The picture (path A)

```
 student phone/browser
        | https 443
        v
  Cloud Firewall (22 from your IP only, 80/443 from anywhere)
        |
  Droplet (BLR1, Ubuntu 24.04)  -- docker compose --
   Caddy :80/:443  -->  app container 127.0.0.1:8000   (uvicorn, 1 worker)
                        scheduler container            (daily jobs, run exactly one copy)
                        migrate (runs once per release, then exits)
        | private network (VPC), TLS (sslmode=require), port from the DO connection string
        v
  Managed PostgreSQL 16 (BLR1)  -- daily backups kept 7 days by DigitalOcean
        |
  nightly pg_dump  -->  Spaces bucket (BLR1)  -- lifecycle: delete after 35 days

  outbound from the Droplet: AiSensy (443), OpenAI (443), your email provider (alternate SMTP port)
```

## 3. Sizing for a pilot of 10 to 50 users

| Part | Choice | Why | Price (20 Nov 2026) |
|---|---|---|---|
| Droplet | Basic, **2 vCPU / 4 GiB** | The image runs one uvicorn worker plus the scheduler and sandbox workers for the maths engine (`ISOLATION_IDLE_WORKERS`, default 4); 4 GiB leaves room for the OS, Docker and builds. 2 GiB (US$12 or 18) is enough only if you build the image elsewhere. | US$24 / month ([droplet pricing](https://digitalocean.com/pricing/droplets)) |
| Database | Managed PostgreSQL, **single node, 1 GiB** | The app holds one connection per process (app, scheduler, migrate), far below the plan's 22 backend connections ([limits](https://docs.digitalocean.com/products/databases/postgresql/details/limits/)). | US$15 / month ([pricing](https://docs.digitalocean.com/products/databases/postgresql/details/pricing/)) |
| Backups | Spaces, one bucket | 250 GiB storage and 1 TiB transfer included | US$5 / month ([Spaces pricing](https://digitalocean.com/pricing/spaces-object-storage)) |
| High availability | **Not for the pilot** | A standby doubles the database price (primary from US$30 plus a standby at US$30). DigitalOcean also announced that new Standard Edition clusters cannot add standby or read-only nodes on plans above 4 GiB from 15 Oct 2026 (new accounts) and 30 Nov 2026 (all). | |
| Load balancer | Not needed | Caddy terminates TLS on the Droplet. (A DigitalOcean load balancer is the upgrade path for two or more Droplets.) | |

When to grow: move the Droplet to 4 vCPU / 8 GiB when CPU stays above 70 percent in the DigitalOcean graphs, or the database to 2 GiB (47 connections) when you run more than one app container. The image is built for one worker per container; scale by adding containers (docs/42), and then rate-limit counters stay correct because they live in the database.

Not included in these figures: the domain, the email provider, AiSensy messages, and OpenAI usage (the AI spend caps in `.env` bound that: `PREPZY_AI_DAILY_CAP_USD`, `PREPZY_AI_MONTHLY_CAP_USD`).

## 4. Before you start

1. A DigitalOcean account with two-factor sign-in on, and a **team** (not a personal login) so more than one person can recover it. Add a billing alert.
2. A domain you control, for example `prepzy.example`; the app will live at `app.prepzy.example`.
3. A transactional email account (section 6.4) with the sending domain verified (SPF, DKIM).
4. The keys: OpenAI (for the live AI features) and Mathpix (required for handwriting in the pilot). AiSensy (docs/WHATSAPP_VERIFICATION.md section 9) is optional and not needed for the pilot. Keep them in a password manager until step 7.
5. The release you will deploy: tag `pilot-release-2026-12-02` (the export named in docs/PILOT_PACK_2026-12-01.md section 4).

## 5. Step by step (path A: Droplet)

### Step 1. Create the managed database
Control panel, Create, Databases. Engine PostgreSQL, version 16 (the repo's CI and compose use 16), region BLR1, plan Basic single node 1 GiB, name `prepzy-db`, in the project's default VPC.
- In the cluster: create a database `prepzy` and a user `prepzy_app` (do not use the admin `doadmin` user for the app).
- Note the **VPC (private) connection string**: it has a host, a port (DigitalOcean's managed databases use a port other than 5432; use whatever the panel shows) and `sslmode=require`. The app's production check needs `sslmode=require` or stronger.
- **Trusted sources**: after step 2, open the cluster's Settings and add only the Droplet. Remove any "allow all" entry. (Not verified here: the exact label in the current control panel.)

### Step 2. Create the Droplet
Create, Droplets: region BLR1, same VPC, image Ubuntu 24.04 LTS, Basic, 2 vCPU / 4 GiB, **SSH key** authentication (no password), enable monitoring, name `prepzy-app-1`. Assign a **Reserved IP** so the address survives a rebuild.
Then add the Droplet as a trusted source of the database (step 1).

### Step 3. Cloud Firewall
Networking, Firewalls, Create, applied to the Droplet:

| Direction | Port | From / to |
|---|---|---|
| Inbound | 22 (SSH) | your office or home IP only (or a VPN address) |
| Inbound | 80 and 443 | everywhere (Caddy needs 80 for certificate issue and renewal) |
| Outbound | all | allow (needs 443 to AiSensy and OpenAI, the database port inside the VPC, DNS, NTP, the email port) |

The compose file publishes the app only on `127.0.0.1:8000`, so it is not reachable from the internet even if the firewall is misconfigured. Do **not** publish the database port.

### Step 4. Prepare the server
SSH in as root once, then:
```bash
adduser deploy && usermod -aG sudo deploy          # then copy your SSH key to /home/deploy/.ssh
# disable root and password SSH login: PermitRootLogin no, PasswordAuthentication no in /etc/ssh/sshd_config.d/
apt update && apt -y upgrade && apt -y install unattended-upgrades ca-certificates curl git
# Docker Engine + compose plugin: follow https://docs.docker.com/engine/install/ubuntu/ (current instructions)
usermod -aG docker deploy
```
Set Docker log rotation so logs cannot fill the disk: `/etc/docker/daemon.json` with `{"log-driver":"json-file","log-opts":{"max-size":"20m","max-file":"5"}}`, then `systemctl restart docker`.

### Step 5. Domain and HTTPS
At your DNS host add an `A` record `app.prepzy.example` pointing to the Reserved IP. Wait until `dig +short app.prepzy.example` shows it.
Install Caddy from its official apt repository (https://caddyserver.com/docs/install#debian-ubuntu-raspbian) and set `/etc/caddy/Caddyfile`:
```
app.prepzy.example {
    encode zstd gzip
    reverse_proxy 127.0.0.1:8000
}
```
`systemctl reload caddy`. Caddy gets and renews a Let's Encrypt certificate by itself and sets `X-Forwarded-For`. (If you also serve the marketing site from the same app, `PREPZY_SITE_URL` is just the public origin; the app serves both.) Alternative without Caddy: a DigitalOcean Load Balancer with a managed certificate in front of the Droplet; then trust the load balancer's private address instead (section 6.3).

### Step 6. Get the code
```bash
sudo mkdir -p /opt/prepzy && sudo chown deploy:deploy /opt/prepzy
git clone <repo url> /opt/prepzy/app && cd /opt/prepzy/app && git checkout <release branch or tag>
```
(Use a deploy key with read-only access; do not leave your own credentials on the server.)

### Step 7. Secrets and configuration
Create `/opt/prepzy/app/.env` (`chmod 600`, owned by `deploy`; it is read by compose through `env_file: .env`). It is never committed (`.gitignore`) and never pasted in chat. Start from `.env.example`; the production check (below) tells you what is missing. Generate secrets on the server:
```bash
openssl rand -hex 32     # run once for PREPZY_AUTH_SECRET, again (different value) for PROFILE_SECRET
openssl rand -hex 24     # PREPZY_METRICS_TOKEN, and again for PREPZY_ADMIN_TOKEN
```

| Variable | Value |
|---|---|
| `PREPZY_ENV` | `production` |
| `PREPZY_PUBLIC_URL` | `https://app.prepzy.example` |
| `PREPZY_SITE_URL` | `https://prepzy.example` (or the same app origin) |
| `DATABASE_URL` | the VPC connection string for user `prepzy_app` and database `prepzy`, with `sslmode=require` (secret) |
| `PREPZY_AUTH_SECRET`, `PROFILE_SECRET` | two different 64-character random values (secrets). Back them up; losing `PROFILE_SECRET` orphans stored profiles; changing `PREPZY_AUTH_SECRET` signs everyone out and invalidates pending WhatsApp codes |
| `PREPZY_METRICS_TOKEN`, `PREPZY_ADMIN_TOKEN` | 24+ random characters each (secrets) |
| `PREPZY_TRUSTED_PROXIES` | see 6.3 |
| `PREPZY_SMTP_*`, `PREPZY_MAIL_FROM` | your email provider (6.4); the app cannot create accounts without working email in production |
| `PREPZY_ALERT_EMAIL` | the owner's address, plus `PREPZY_AI_DAILY_CAP_USD` and `PREPZY_AI_MONTHLY_CAP_USD` |
| `OPENAI_API_KEY` and the `PREPZY_LLM*` lines | as in docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md section 4, plus `PREPZY_MATHPIX_APP_ID` and `PREPZY_MATHPIX_APP_KEY`; the owner decided not to rotate the pasted keys (D42): set provider spend limits and alerts |
| `AISENSY_API_KEY` (secret), `AISENSY_CAMPAIGN_NAME` | optional, not needed for the pilot. From AiSensy (docs/WHATSAPP_VERIFICATION.md section 9). Leave `PREPZY_REQUIRE_PHONE_VERIFY=0` until the first live test passes |
| **Do not set** `PREPZY_LOCAL_STACK`, `PREPZY_CMS_DEV_LOGIN` | they relax production checks and are for laptops |

Run the strict production check **before** starting anything:
```bash
cd /opt/prepzy/app && docker compose build app
docker compose run --rm --no-deps app python -m prepzy_check.config check     # must print no errors
```

Where secrets live: in this root-owned file on the Droplet and in your password manager. Nobody else gets them, they are not in git or in the image, and application logs never print them (the code logs the masked phone number and never a key or code). To rotate a secret: edit `.env`, then `docker compose up -d --no-deps app scheduler`; for `AISENSY_API_KEY` regenerate it in AiSensy first.

### Step 8. Start the app against the managed database
The repo's compose file also defines a local `db` (PostgreSQL in a container) and `mail` (Mailpit, which catches and hides every email). **Do not start those in production**, and the file's own header says it is not a production deployment. Use only the three application services, with `--no-deps` so compose does not start `db` and `mail`:
```bash
cd /opt/prepzy/app
docker compose run --rm --no-deps migrate            # applies migrations to the managed database, then exits
docker compose up -d --no-deps app scheduler         # both set PREPZY_AUTO_MIGRATE=0 and restart unless stopped
docker compose ps && docker compose logs --tail 50 app
```
Run **one** `scheduler` only (it sends the weekly learning-memory email and does the daily jobs). `restart: unless-stopped` plus the Docker service enabled at boot brings both back after a reboot.

Keep these three commands in `/opt/prepzy/deploy.sh` so every release is the same:
```bash
set -euo pipefail
cd /opt/prepzy/app && git fetch --tags && git checkout "$1"
docker compose build
docker compose run --rm --no-deps app python -m prepzy_check.config check
docker compose run --rm --no-deps migrate
docker compose up -d --no-deps app scheduler
curl -fsS https://app.prepzy.example/readyz
```

### Step 9. Smoke test
1. `curl https://app.prepzy.example/healthz` returns 200; `/readyz` returns 200 and names the database and schema as ready (503 names what failed).
2. `scripts/regression.sh smoke` against the new URL (see docs/42 and the pilot package).
3. From a phone on mobile data (not your Wi-Fi): create an account, click the email link, answer one practice question.
4. Sign in to `/cms` with the admin account and its second factor.
5. When AiSensy is configured: the WhatsApp verification first live test (docs/WHATSAPP_VERIFICATION.md section 9).

### Step 10. Backups (database and a copy outside the database service)
1. **DigitalOcean's own backups.** Managed PostgreSQL takes a backup once a day, at a time DigitalOcean chooses, and keeps it seven days; you restore by choosing the latest point or a point in time, and the restore goes to a **new cluster** (https://docs.digitalocean.com/products/databases/postgresql/how-to/restore-from-backups/). Destroying a cluster destroys its backups too. Practise one restore before inviting users: Actions, Restore from backup, new cluster `prepzy-db-restore-test`; point a staging copy at it, run `python -m prepzy_check.migrate status` and `/readyz`, sign in as a test student, then delete the test cluster.
2. **A longer, separate copy in Spaces.** Create a Spaces bucket `prepzy-backups` in BLR1, **private**, and a limited access key for that bucket only (not your account-wide key). Add a lifecycle rule to delete objects after 35 days. On the Droplet, a nightly cron job (`/etc/cron.d/prepzy-backup`, run as `deploy`):
```bash
set -euo pipefail
cd /opt/prepzy/app && set -a && . ./.env && set +a
f=/tmp/prepzy-$(date -u +%F).dump
docker run --rm -e DATABASE_URL postgres:16-alpine sh -c 'pg_dump --format=custom "$DATABASE_URL"' > "$f"
# upload with any S3 client pointed at https://blr1.digitaloceanspaces.com using the limited key (s3cmd, rclone or aws cli)
rclone copyto "$f" spaces:prepzy-backups/$(basename "$f") && rm -f "$f"
```
Encrypt the dump before upload if the bucket key could be shared (`age` or `gpg`). Test a restore from a Spaces copy monthly (`pg_restore` into a scratch database).
3. **Erasure and backups.** A student's erase request deletes their rows now; copies in backups age out with the retention above. Keep total backup retention at or below 35 days and say so in the Privacy Notice (docs/42 section on backups; counsel to confirm).
4. The Droplet itself is stateless (code and `.env`). Keep an offline copy of `.env` in your password manager; do not put it in the bucket.

### Step 11. Monitoring and updates
- DigitalOcean Monitoring alerts on the Droplet (CPU, memory, disk above 80 percent) and on the database (CPU, disk). Send them to the owner's email.
- An external uptime check on `https://app.prepzy.example/healthz` and `/readyz` (a DigitalOcean Uptime check or any free monitor).
- Logs: `docker compose logs -f app` (JSON lines with request ids, personal data scrubbed). The `/admin` operator screen and token-protected `/metrics` are described in docs/42.
- Patches: `unattended-upgrades` handles OS security updates; schedule a monthly reboot window. Release with `deploy.sh <tag>`. Migrations only move forward (docs/42); take a manual database backup (Managed Databases, Backups, or a `pg_dump` run) before any release that adds a migration. Rollback means deploying the previous tag; it works unless the new migration was destructive.

## 6. Points that bite

### 6.1 Secrets
Never in git, in the image, in a screenshot, in chat or in an issue. The `.env` file is `chmod 600`. If a secret leaks: rotate it (for the OpenAI and Mathpix keys, follow D42 instead: they are not rotated; set provider spend limits and alerts. AiSensy: regenerate the API key; database: reset the `prepzy_app` password in the panel and update `DATABASE_URL`; `PREPZY_AUTH_SECRET`: replace, which signs everyone out).

### 6.2 Database access
Only the Droplet is a trusted source, the connection is TLS (`sslmode=require`), the app user is not the admin user, and the port is never opened on the Droplet's firewall.

### 6.3 Client IP and `PREPZY_TRUSTED_PROXIES` (this is not optional)
Sign-up, sign-in, password reset and the WhatsApp code limits count per client address (the WhatsApp send limit is **5 per address per day**). The app only believes `X-Forwarded-For` when the connection comes from an address listed in `PREPZY_TRUSTED_PROXIES`. If it is `none` behind Caddy, every student appears to come from the proxy's address, shares one set of limits, and after five WhatsApp codes in a day **nobody** can verify. Path A: Caddy runs on the Droplet and reaches the container through Docker's bridge, so the container sees Docker's gateway address as the peer; set `PREPZY_TRUSTED_PROXIES` to the Docker bridge network range (commonly `172.16.0.0/12`; confirm with `docker network inspect <project>_default`). Test it, once, after deploy: sign up or request a WhatsApp code from your phone on mobile data and from a laptop on Wi-Fi, then check in the database that the two requests were counted under different address keys (or simply check that both succeed when the limit is set to 1 in a staging copy). **Not verified on a real Droplet.** For path B, find out from DigitalOcean support how App Platform forwards the visitor's address before trusting any value.

### 6.4 Email (SMTP is blocked on Droplets)
DigitalOcean blocks outbound SMTP ports 25, 465 and 587 on Droplets by default and recommends a third-party email-as-a-service provider (https://docs.digitalocean.com/support/why-is-smtp-blocked/). Production sign-up needs email, so use a transactional provider that offers an **alternate SMTP port** (for example 2525 or 2587; confirm which your provider supports and that DigitalOcean does not block it, which is not verified) or its HTTPS API if you later add one. Set `PREPZY_SMTP_HOST`, `PREPZY_SMTP_PORT`, `PREPZY_SMTP_USER`, `PREPZY_SMTP_PASSWORD`, `PREPZY_SMTP_TLS`, `PREPZY_MAIL_FROM` and verify the sending domain (SPF and DKIM) before the first sign-up. Send yourself a test: sign up with a new address and click the link.

### 6.5 Outbound calls
The app must reach AiSensy (`backend.aisensy.com`, 443), your AI provider (443) and the email provider. If the Droplet firewall's outbound rules are ever tightened, allow those.

## 7. Path B: App Platform (shorter, with the caveats)

Not verified end to end; field names are from DigitalOcean's app spec reference (https://docs.digitalocean.com/products/app-platform/reference/app-spec/). Create an app from the git repository (it detects the root `Dockerfile`), in region BLR (dynamic apps are available there). An app spec like this, kept in the repo or pasted in the panel, captures it:
```yaml
name: prepzy
region: blr
services:
  - name: web
    dockerfile_path: Dockerfile
    github: {repo: <org>/<repo>, branch: <release branch>, deploy_on_push: false}
    http_port: 8000
    instance_size_slug: apps-s-1vcpu-2gb
    instance_count: 1
    health_check: {http_path: /healthz, initial_delay_seconds: 30}
    envs:
      - {key: PREPZY_ENV, value: production}
      - {key: PREPZY_AUTO_MIGRATE, value: "0"}
      - {key: DATABASE_URL, scope: RUN_TIME, type: SECRET, value: "<connection string>"}
      - {key: PREPZY_AUTH_SECRET, scope: RUN_TIME, type: SECRET, value: "<random>"}
      # ... every variable of section 5, step 7; mark each secret with type: SECRET
jobs:
  - name: migrate
    kind: PRE_DEPLOY
    dockerfile_path: Dockerfile
    run_command: python -m prepzy_check.migrate up
    # same envs as web
workers:
  - name: scheduler
    dockerfile_path: Dockerfile
    run_command: python scripts/daily_jobs.py --hour 2
    instance_count: 1
    # same envs as web, PREPZY_AUTO_MIGRATE "0"
```
- Create the Managed PostgreSQL database first and add the app's outbound as a trusted source through the panel (the app spec reference describes bindable database variables such as `${db.DATABASE_PRIVATE_URL}`; use them instead of copying the host name).
- TLS and the custom domain are handled by App Platform (Settings, Domains).
- Secrets are the `SECRET` environment type (encrypted after the first save).
- Run exactly one `scheduler` worker.
- Open points: the trusted-proxy value (6.3), whether SMTP is blocked for apps as it is for Droplets (6.4; not checked), and that the `web` size above is a starting guess: shared 1 vCPU / 2 GiB is US$25 a month ([App Platform pricing](https://docs.digitalocean.com/products/app-platform/details/pricing/index.html.md)).

## 8. Monthly cost, pilot (US$, 20 Nov 2026 list prices)

| Item | Path A | Path B |
|---|---|---|
| Compute | Droplet 2 vCPU / 4 GiB: 24 | App Platform 1 vCPU / 2 GiB service: 25, scheduler worker: about 5 to 12 |
| Database | Managed PostgreSQL 1 GiB single node: 15 | same: 15 |
| Backups bucket | Spaces: 5 | Spaces: 5 |
| Reserved IP | 0 while attached | not needed |
| Total before email, domain, AiSensy and AI usage | about 44 | about 50 to 57 |

(The 5 to 12 worker figure is an estimate from the same price table; confirm in the console.)

## 9. Checklist before inviting users

| # | Item | Done |
|---|---|---|
| 1 | Managed PostgreSQL in BLR1, app user is not admin, Droplet is the only trusted source, `sslmode=require` | |
| 2 | Cloud Firewall: SSH from known IPs only, 80/443 open, database port not exposed | |
| 3 | DNS and HTTPS work; HTTP redirects to HTTPS; `curl -I` shows HSTS | |
| 4 | `python -m prepzy_check.config check` prints no errors; `PREPZY_LOCAL_STACK` unset | |
| 5 | `PREPZY_TRUSTED_PROXIES` tested from two networks (6.3) | |
| 6 | Email provider verified; a real sign-up email arrives and the link works | |
| 7 | `migrate` ran; `/readyz` is 200; exactly one `scheduler` is running | |
| 8 | A restore from the managed backup into a new cluster was practised; a Spaces dump was restored to a scratch database | |
| 9 | Spaces key is limited to the one bucket; lifecycle deletes after 35 days | |
| 10 | Monitoring alerts and an external uptime check go to the owner | |
| 11 | Keys not rotated by owner decision (D42): provider spend limits and alerts set; `.env` is `chmod 600` and backed up in a password manager | |
| 12 | (Not needed for the pilot.) AiSensy template approved, campaign live, key set; first live WhatsApp test passed (docs/WHATSAPP_VERIFICATION.md section 9) | |
| 13 | Privacy Notice mentions the phone number, AiSensy and the backup retention; for the pilot the owner's one-line risk acceptance replaces counsel sign-off (D40) | |

## 10. What was not verified

No step was run on a real DigitalOcean account. Not verified: the current labels in the control panel (trusted sources, Spaces limited keys), the Docker bridge range and client-IP behaviour behind Caddy (6.3), how App Platform forwards visitor addresses, whether alternate SMTP ports are open from a Droplet, the exact memory the maths sandbox workers use under load, and the point-in-time recovery window beyond the seven days stated. Prices are list prices read on 20 Nov 2026.
