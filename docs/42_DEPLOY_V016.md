# 42 · Deploy guide (current)

Status: current for v0.19.1. The file keeps its original name because code, tests and workflows link to it.
Target: AWS `ap-south-1` (Mumbai); GCP `asia-south1` notes in section 7.

## Summary of what is deployed

| Piece | What | Where |
|---|---|---|
| Image | One image for the app, the migration step and the scheduler. Multi-stage `python:3.12-slim`, hash-pinned `requirements.lock` (`uv pip compile`), non-root uid 10001, `/healthz` HEALTHCHECK, one uvicorn worker | `Dockerfile`, `requirements-prod.in`, `requirements.lock`, `.dockerignore` |
| Services | `app` (HTTP, port 8000), `migrate` (one-off release step), `scheduler` (daily jobs) | `docker-compose.yml`, section 1 |
| Configuration | Registry of every environment variable the code reads (83), `.env.example` generated from it, production start-up refusal | `src/prepzy_check/config.py`, section 10 |
| Database | PostgreSQL 16 through `DATABASE_URL` (psycopg 3); SQLite for development and tests. SQL is written once in the SQLite dialect and translated | `db.py`, `sqlcompat.py` |
| Migrations | 0001 onwards (the latest is the highest number in `migrations/`): versioned, checksummed SQL files, one transaction each, advisory-locked, recorded in `schema_migrations`, forward-only | `migrate.py`, `migrations/` |
| Mail | Verified-TLS SMTP (SES or any), timeouts, retry with back-off on transient errors only | `mail.py`, `notifications.py` |
| Edge | CSP with script hashes computed from the served HTML (no `unsafe-inline` for scripts), HSTS in production, nosniff, Referrer-Policy, Permissions-Policy, `frame-ancestors 'none'`; trusted-proxy client IP | `security.py` |
| Observability | JSON logs with request id and personal-data scrubbing, `/healthz`, `/readyz`, token-protected `/metrics`; operator screen `/admin` | `observability.py`, `web/admin.html` |
| Staff | CMS at `/cms` with its own accounts, mandatory TOTP and a first-admin command | docs/48, section 2 step 9 |
| AI | Optional model provider; pinned and priced models, per-student budgets, global spend caps, per-feature routing from the CMS | `ai_cost.py`, `ai_routing.py`, section 2 |
| Payments | Stripe (USD) and Razorpay (INR) checkout with signed webhooks | `billing.py`, section 6a |
| Pipeline | CI, nightly run, and a tag-triggered release: signed image, SBOM, staging, approved production on ECS | `.github/workflows/`, section 9, docs/51 |

## What has been verified, and what has not

Verified on the build machine (docs/52 section 2, docs/51):

- The complete test suite on SQLite; migrations from an empty database, replay, upgrade from every earlier
  release and schema parity on PostgreSQL 16; the regression journey and the mock concurrency test on PostgreSQL.
- The deploy files are tested statically (`tests/test_deploy_files.py`) and the configuration registry against
  the source (`tests/test_config.py`).
- CSP in a real browser (`scripts/check_csp_browser.py`, headless Chromium): the app and site render with zero
  violations, an injected inline script is blocked, the app cannot be framed.
- Logs carry no e-mail addresses, tokens, passwords or working text (`tests/test_log_privacy.py`).
- SMTP against a local server with a real STARTTLS handshake.

Not verified (no Docker daemon, no cloud account, no provider accounts were available):

1. `docker build`, `docker compose up`, the Mailpit wiring and the read-only root filesystem option. Run
   `docker compose up --build` once before relying on them.
2. Every AWS step in the runbook (service names and console paths should be checked against the current
   console, quotas, pricing and SES production-access wording), and SES itself.
3. The GitHub workflows have never run on GitHub; the ECS deploy job has never run (section 9).
4. Stripe and Razorpay against a sandbox or live account (section 6a has the checklist).
5. The complete suite on PostgreSQL on the final tree (CI runs it).

Design limits to know:

1. One database connection per process with an advisory lock around writes: fine for a launch; add a pool if
   p95 latency under load says so. No load test exists.
2. Metrics and rate limits are per process, so run one worker per container and scale by adding tasks. What must
   hold across tasks lives in the database: a mock exam's read-modify-write takes a claim row (`mock_locks`, 30 s
   lease) and each daily job takes a claim per UTC day.
3. `style-src-attr 'unsafe-inline'` remains (inline `style=""` attributes in the app); scripts have no
   `unsafe-inline`.
4. Razorpay: CSP allows its checkout origins; whether the payment permission (`Permissions-Policy: payment`) is
   needed is **to be verified** against Razorpay's current documentation before enabling payments.
5. `assistant.py` has a `GROUP BY` that PostgreSQL rejects; it is patched by name in `sqlcompat.PATCHES`.
6. `/v1/release` hashes the source tree on every call: do not use it as a health check.
7. Timestamps are UTC `TEXT` on both engines (identical behaviour).
8. Errors rendered by Starlette's outer `ServerErrorMiddleware` (an unhandled 500) bypass the header middleware.
9. Migrations are forward-only; a roll-back returns the code, not the schema (section 2, Rollback).

## 1. Architecture in one picture

```
Route 53 -> ALB (TLS, ACM cert; WAF optional) -> ECS Fargate service "prepzy" (2+ tasks, 1 uvicorn worker each)
                                                      |-> RDS PostgreSQL 16 (Multi-AZ, private subnets, TLS)
                                                      |-> SES SMTP (email-smtp.ap-south-1.amazonaws.com:587)
                                                      |-> Secrets Manager / SSM (injected as env at task start)
                                                      |-> CloudWatch Logs (JSON), Prometheus scrape of /metrics
ECS one-off task "prepzy-migrate" (same image): python -m prepzy_check.migrate up   (release step)
ECS service "prepzy-scheduler" (same image, no load balancer): python scripts/daily_jobs.py --hour 2
Outbound, only when configured: model provider (Anthropic or OpenAI), Mathpix, Stripe, Razorpay
S3: only for things that identify no student (static exports, build artefacts, log archives after scrubbing)
```

ECS Fargate is recommended over App Runner: App Runner cannot run a pre-deploy migration task, offers fewer
network controls to RDS, and gives no stable way to scrape `/metrics`. App Runner works for a demo; the
settings are the same (port 8000, health check path `/healthz`).

## 2. Runbook: first deploy, AWS Mumbai (about a day)

This is the manual path. Once the repository is on GitHub, the release pipeline in section 9 performs steps 2
(image), 7 (migrations), 8 (service update) and 11 (smoke test) on every version tag; the AWS resources in steps
1 and 3 to 6 are still created once by hand.

Order matters; each step ends with a check.

1. **Account and region.** Work only in `ap-south-1`. Create a VPC with 2 AZs: public subnets for the ALB, private
   subnets for tasks and RDS. NAT gateway (or VPC endpoints for ECR, Logs, Secrets Manager) so tasks can pull images.
2. **Registry.** By hand: ECR repo `prepzy-check`; scan on push on. Build and push:
   `docker build -t prepzy-check . && docker tag ... && docker push ...`. Tag with the git SHA, never only `latest`.
   With the release pipeline the image is instead published to GHCR (`ghcr.io/<owner>/<repo>`), signed, and
   deployed by digest; the task definition then needs `repositoryCredentials` while the package is private.
3. **Database.** RDS PostgreSQL 16, Multi-AZ, `db.t4g.medium` to start, gp3 storage with autoscaling, encryption with a
   KMS key, not publicly accessible, security group allowing 5432 only from the task security group, parameter group
   `rds.force_ssl=1`, automated backups with a 14-day retention (see section 4). Create database `prepzy` and a
   non-superuser role `prepzy_app` that owns it.
   `DATABASE_URL=postgresql://prepzy_app:<pw>@<endpoint>:5432/prepzy?sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt`
   (use `sslmode=require` if you do not ship the RDS CA bundle; the start-up check accepts `require` and `verify-*`).
4. **Secrets.** Create in Secrets Manager (or SSM Parameter Store SecureString) and reference them from the ECS task
   definition `secrets` block, never in the image or plain `environment`:
   `PREPZY_AUTH_SECRET`, `PROFILE_SECRET` (each `openssl rand -hex 32`, different from each other),
   `DATABASE_URL`, `PREPZY_SMTP_USER`, `PREPZY_SMTP_PASSWORD`, `PREPZY_METRICS_TOKEN` and `PREPZY_ADMIN_TOKEN` (each
   `openssl rand -hex 24`), plus payment, sign-in and model keys when those features are switched on. Section
   10 marks every secret variable. Plain `environment` is fine for
   non-secret settings. Rotating `PREPZY_AUTH_SECRET` signs everybody out: schedule it.
5. **Mail.** In SES (Mumbai) verify the sending domain (DKIM, SPF, DMARC `p=quarantine` to start), request
   production access (the account starts in the sandbox, which only delivers to verified addresses), create SMTP
   credentials (these are not your IAM keys). Settings: `PREPZY_SMTP_HOST=email-smtp.ap-south-1.amazonaws.com`,
   `PREPZY_SMTP_PORT=587`, `PREPZY_SMTP_TLS=starttls`, `PREPZY_MAIL_FROM="Prepzy <no-reply@your-domain>"`.
   Optional `PREPZY_SES_CONFIGURATION_SET` for bounce and complaint events. Check from a task shell:
   `python -m prepzy_check.mail check` then `python -m prepzy_check.mail send-test you@your-domain`.
6. **Load balancer and DNS.** ALB listener 443 with an ACM certificate for `app.<domain>` and the apex; listener 80
   redirects to 443. Target group: HTTP, port 8000, health check `GET /healthz` expecting 200, interval 15 s,
   healthy 2, unhealthy 3, deregistration delay 30 s (the app drains for 25 s).
   Set `PREPZY_TRUSTED_PROXIES` to the ALB subnet CIDRs (e.g. `10.0.0.0/20,10.0.16.0/20`); behind an ALB the
   rightmost untrusted `X-Forwarded-For` entry is the student's address, which the rate limits rely on.
   Uvicorn runs with `--no-proxy-headers` on purpose: the app does the proxy handling itself.
7. **Migrate, then start.** Run the one-off task with the same image and task role:
   `python -m prepzy_check.migrate status` (shows pending files), then `python -m prepzy_check.migrate up`.
   A new database receives every migration from 0001 onwards; a database last deployed at an earlier release receives
   only the ones it lacks (for example 0007 AI cost, 0008 analytics, 0009 CMS, 0010 AI configuration, 0011 mock claims, 0012 scheduled-job claims, 0013 AI spend holds, and 0014 onwards; docs/02 section 5 lists them).
   All are additive (new tables and columns), so the previous image keeps working on the new schema.
   Run this as a pipeline step before each service update. With `PREPZY_AUTO_MIGRATE=0` on the service, a task
   refuses to start if the schema is behind instead of migrating at boot (recommended once the pipeline exists;
   until then leaving the default lets the first task migrate, and concurrent tasks are safe: they serialise on an
   advisory lock).
8. **Service.** ECS Fargate, 0.5 vCPU / 1 GB per task to start, desired count 2 across both AZs, rolling update
   (minimum healthy 100 %, maximum 200 %), the ALB health check above plus the container HEALTHCHECK, log driver
   `awslogs` into a group with 30-day retention, `readonlyRootFilesystem` only after you tested it (not verified).
   Environment: `PREPZY_ENV=production`, `PREPZY_PUBLIC_URL=https://app.<domain>`,
   `PREPZY_SITE_URL=https://<domain>`, `PREPZY_LOG_FORMAT=json`. The start-up check lists every missing or weak
   setting in the task's first log lines and exits non-zero, so a bad configuration never serves traffic.
9. **First CMS admin.** Staff accounts are separate from student accounts and there is no sign-up. Create the
   first admin once per environment, from a task shell (ECS Exec, or a one-off task with a TTY) that has the
   app's `DATABASE_URL` and `PREPZY_AUTH_SECRET`:
   `python -m prepzy_check.cms_admin create-admin --email <address> --name "<name>"`. It prompts for a password
   of 12 or more characters and prints nothing secret (`--password-stdin` for automation). The admin then opens
   `https://app.<domain>/cms`, signs in, enrols an authenticator app (TOTP is mandatory; the app shows the
   issuer `PREPZY_CMS_TOTP_ISSUER`, default "Prepzy CMS") and must change the password. Every other staff
   member is created inside the CMS by an admin. `python -m prepzy_check.cms_admin list` shows accounts;
   `reset-totp --email <address>` clears a lost second factor. Rotating `PREPZY_AUTH_SECRET` invalidates
   stored TOTP secrets as well as student sessions: every staff member then needs `reset-totp` (docs/48
   section 3).
10. **Scheduler.** Start the daily-jobs service (section 6a): the same image and secrets, command
   `python scripts/daily_jobs.py --hour 2`, no load balancer.
11. **Smoke test.** `curl https://app.<domain>/healthz` -> 200; `/readyz` -> 200 with `database`, `schema`,
   `retention` all ok; response headers contain `strict-transport-security`, a `content-security-policy` with
   `sha256-` script hashes, `x-content-type-options: nosniff`; `curl -H "Authorization: Bearer $TOKEN"
   https://app.<domain>/metrics` -> Prometheus text and the same call without the token -> 401/403 (check the code
   you get). `scripts/smoke.sh https://app.<domain>` runs the same probes plus a sign-up, a practice answer, the
   admin page and a refused CMS sign-in. Sign up with a real inbox, receive the verification mail, sign in, run
   one check. Run
   `PYTHONPATH=src:. python scripts/check_csp_browser.py --env ...` against a staging copy if you can (it starts its own server;
   to test the live URL, open the app in Chrome with DevTools console and confirm no CSP violations).

### Domain plan
- `https://<domain>` (apex) and `www`: marketing site. The same container serves it under `/home`, `/trust`,
  `/exams/*`, `/guides/*`, `/facts`, `/legal/*`. Point the apex at the same target group and set
  `PREPZY_SITE_URL` to it: when the request's host is the site host and differs from the app host, the app
  itself answers `/` with a 301 to `/home`, and `robots.txt` on the app host disallows everything
  (`site_routes.is_site_host`, docs/50). Canonical URLs, the sitemap and `llms.txt` follow `PREPZY_SITE_URL`.
- `https://app.<domain>`: the student app (`/` is the app). Set `PREPZY_PUBLIC_URL` to this origin: e-mailed links
  and payment redirects use it.
- Mail sends from the apex domain (SPF, DKIM, DMARC on the apex). Keep `no-reply@` and a monitored `support@`.
- Splitting marketing into its own service later needs no code change: point the apex at a second service running the
  same image.

### Rollback
Redeploy the previous image tag. Migrations are forward-only and additive (new tables and columns); the previous
image runs on the new schema. A destructive migration needs its own plan and a restore point (section 4).

### AI cost control settings (`ai_cost.py`)
Only matter when `PREPZY_LLM` is set. All are plain `environment` values (none is a secret); defaults in brackets.

| Variable | Meaning |
|---|---|
| `PREPZY_LLM_MODEL` | Exact dated snapshot id, e.g. `claude-sonnet-4-5-20250929`. Start-up refuses in production an id without a `-YYYYMMDD` / `-YYYY-MM-DD` suffix, one containing `latest`, or one with no price. |
| `PREPZY_LLM_PRICES` | JSON `{"model-id": [input, output]}` in USD per million tokens, merged over the built-in table [built-in]. Confirm the built-in list prices before launch. |
| `PREPZY_AI_TOKENS_DAILY_FREE` / `_MONTHLY_FREE` | Tokens per free-plan student per UTC day / month [40000 / 300000]. |
| `PREPZY_AI_TOKENS_DAILY_PAID` / `_MONTHLY_PAID` | Tokens per paid-plan student [300000 / 3000000]. |
| `PREPZY_AI_DAILY_CAP_USD` / `PREPZY_AI_MONTHLY_CAP_USD` | Global spend caps [25 / 500]. At the cap every AI feature returns its code-built answer until the period ends. |
| `PREPZY_AI_ALERT_PCT` | One alert per period at this share of a cap, one more at 100% [80]. |
| `PREPZY_ALERT_EMAIL` | Where alerts go (through the app's SMTP settings). Unset: logged only (logger `prepzy.ai_cost`). |

Cost per feature and model (today, this month, last 30 days), cap state and cost-per-active-student percentiles:
`curl -H "X-Admin-Token: $PREPZY_ADMIN_TOKEN" https://app.<domain>/v1/admin/ai-cost`, or the AI cost tab of
`/admin`. Create a log alarm on `AI spend cap reached` (level ERROR).

Every model call is metered. A signed-in student's call is claimed against that student's budget before the
call; a call with no signed-in student (CMS question generation, the `tools benchmark` provider) is reserved
against the global daily and monthly caps before the call. The student sees the remaining allowance in Ask
Prepzy and in Settings.

### AI routing settings (`ai_routing.py`, CMS → AI settings)
`PREPZY_LLM` and `PREPZY_LLM_MODEL` are the master switch and the fallback. On top of them an admin can choose,
in the CMS, the provider and model for each feature (chat, ask a question, tutor, photo reading, extraction,
English scoring, question generation) and the generation routes per exam, content area and skill; changes
reach every app process within about five seconds, with no restart (docs/48 section 9).

- Keys never enter the database: set `ANTHROPIC_API_KEY` and/or `OPENAI_API_KEY` as secrets for every provider
  the CMS may route to. A provider without its key cannot be chosen.
- A model can be chosen only when it is a dated snapshot, has a price (built-in table or `PREPZY_LLM_PRICES`)
  and is in the catalog with the needed capability. `PREPZY_AI_CATALOG` (JSON) adds models to the catalog;
  the production start-up check validates it.
- Without `PREPZY_LLM` the app starts keyless: CMS rows are stored and not used until the app is restarted
  with a provider.
- Speech (text to speech, speech to text) stays on the device; a server provider for it is refused.

## 3. Observability

- Logs: one JSON object per line (`ts`, `level`, `logger`, `msg`, `request_id`, route template, status, duration).
  Request ids come from `X-Request-Id` if sane, else generated, and are echoed in the response. E-mail addresses,
  bearer and session tokens, JWTs and link tokens are scrubbed; exceptions log type and stack, not message text.
- Alarms to create (CloudWatch metric filters or Prometheus rules): ALB 5xx rate, target unhealthy count, `/readyz`
  failures, RDS CPU, free storage and connection count, SES bounce rate (> 2 %) and complaint rate (> 0.1 %).
- Metrics (`/metrics`, header `Authorization: Bearer $PREPZY_METRICS_TOKEN`): request counts and latency histograms by
  route template, verdict counts, abstention rate (`needs_review` share of verdicts), retention task last run.
  A rising abstention rate is a content or model signal, not an outage.
- `/readyz` returns 503 with the failing check named when the database is unreachable, the schema is behind, or the
  data-retention task stopped (it also deletes expired data; a dead task is a privacy incident).

## 4. Backups and point-in-time recovery

- RDS automated backups, retention 14 days (35 is the maximum); PITR restores to any second in that window into a
  NEW instance. Practise it before launch: restore to a new instance, point a staging task at it, run `/readyz`.
- Take a manual snapshot before every release that carries a migration; keep the last 5. Copy snapshots to a second
  region only if the data-residency policy allows it (student data stays in India by default).
- Deletion and erasure: a student's erase request (`/v1/me/erase`) removes their rows; backups age out within the
  retention window. State that window in the privacy policy ("to be verified" by the owner against the live policy).
- Restore drill checklist: restore, run `python -m prepzy_check.migrate status`, run `/readyz`, sign in with a test
  account, confirm the retention task has re-run (so data already erased is not resurrected beyond the window).
- S3 is for nothing student-identifying. Do not store photos, working text, exports or logs with identifiers there.

## 5. TWA and Google Play (from docs/34)

1. Domain live over HTTPS with the manifest and icons (`scripts/build_pwa_icons.py --check`).
2. Choose the Android package id (draft in docs/34: `app.prepzy.twa`, to confirm) and set `PREPZY_ANDROID_PACKAGE`.
3. Create the Play Console app and enrol in Play App Signing. Take the SHA-256 of the **app signing** key (not the
   upload key) from Play Console and set `PREPZY_ANDROID_SHA256` (comma-separated if you also test a debug key).
   Redeploy; `https://app.<domain>/.well-known/assetlinks.json` must now return 200 (404 until both are set).
4. `npm i -g @bubblewrap/cli`; `bubblewrap init --manifest https://app.<domain>/manifest.webmanifest`;
   `bubblewrap build`; upload the AAB to an internal test track first.
5. Play listing needs a privacy policy URL (`/legal/privacy`), the Data safety form, and, because students under 18
   use the product, the Families policy review. These answers must match the privacy page.
6. Payments caveat (docs/34): Google Play requires Play Billing for digital goods sold inside an app; web checkout
   inside the wrapper may conflict. Confirm the current Play policy before shipping paid passes in the TWA; until
   then hide checkout in the TWA or ship it free-only. **To be verified.**
7. CSP and the TWA: the app runs in Chrome's engine under the same headers; the headless check covers that.

## 6. Launch checklist (owners left blank)

| # | Item | Owner | Done |
|---|---|---|---|
| 1 | AWS account, billing alarm, MFA on root, region locked to `ap-south-1` | | |
| 2 | VPC, subnets, security groups reviewed | | |
| 3 | RDS created, TLS enforced, backups 14 days, PITR drill done | | |
| 4 | Secrets created and rotated schedule agreed | | |
| 5 | SES domain verified, DKIM/SPF/DMARC, production access granted | | |
| 6 | ECR image built from the tagged commit; scan clean | | |
| 7 | Migration task run; `status` shows nothing pending | | |
| 8 | Service healthy in both AZs; `/readyz` 200 | | |
| 9 | Headers present (HSTS, CSP, nosniff, Referrer-Policy, Permissions-Policy) | | |
| 10 | Browser console clean on app and site; microphone prompt works | | |
| 11 | Real sign-up, verification mail, password reset mail, guardian-consent mail received | | |
| 12 | Alarms wired to a person | | |
| 13 | Metrics scrape works; token stored | | |
| 14 | Privacy policy, terms and retention window reviewed by the data owner | | |
| 15 | Payments: gateway live-mode keys, webhook URL and events (section 6a), sandbox checklist done, Razorpay auto-capture on; CSP/payment permission verified | | |
| 15a | Scheduler service running; first daily run logged (section 6a) | | |
| 15b | First CMS admin created, signed in with TOTP, password changed (section 2 step 9) | | |
| 15c | AI: model id pinned, prices confirmed against the vendors' pages, caps and alert address set; `/v1/admin/ai-cost` answers | | |
| 16 | Marketing claims checked against the benchmark report the site cites (`site_content.BENCHMARK_REPORT`, now `reports/v022_round3_benchmark.md`) and `tests/test_v24_claims.py` green | | |
| 17 | assetlinks.json serves; Play internal track installs | | |
| 18 | Play Billing question decided | | |
| 19 | On-call and rollback owner named; rollback rehearsed | | |
| 20 | Restore drill repeated after first week | | |

## 6a. Payments and daily jobs

Code: `src/prepzy_check/billing.py` (module docstring has the full flow), `scripts/daily_jobs.py`, tests
`tests/test_v18_billing_async.py`, `tests/test_v18_daily_jobs.py`. Everything below was verified only with signed
fixture payloads in tests; nothing has been run against a live or sandbox provider account yet.

### Webhook endpoints and events to subscribe to

| Provider | Endpoint (on `PREPZY_PUBLIC_URL`) | Events | Secret |
|---|---|---|---|
| Stripe | `POST /v1/billing/webhooks/stripe` | `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `checkout.session.async_payment_failed`, `charge.refunded`, `charge.dispute.created` | `STRIPE_WEBHOOK_SECRET` (the endpoint's `whsec_...` signing secret) |
| Razorpay | `POST /v1/billing/webhooks/razorpay` | `payment.captured`, `refund.processed`, `payment.dispute.created`, `payment.dispute.lost` | `RAZORPAY_WEBHOOK_SECRET` (the secret you type when creating the webhook) |

Subscribe to exactly these; other events are verified and ignored. Stripe events are rejected when older than
300 seconds (signature timestamp), so keep server clocks on NTP.

What each Stripe checkout event does:
- `checkout.session.completed` with `payment_status` `paid` (cards, wallets): the pass is granted.
- `checkout.session.completed` with `payment_status` `unpaid` (delayed bank methods, e.g. ACH Direct Debit): the
  checkout is recorded as `pending`; nothing is granted yet. The student's pass starts when the bank confirms.
- `checkout.session.async_payment_succeeded`: the pass is granted (once, whichever order the events arrive in).
- `checkout.session.async_payment_failed`: the checkout is marked `failed`, nothing is granted, and the student
  gets an in-app notice ("Your payment did not go through").
- `no_payment_required` is never granted: every session we create has a fixed non-zero price and no discounts.

Delayed methods appear in Stripe Checkout only if you enable them under the Dashboard's payment-method settings
(the session does not list methods, so the Dashboard decides). Without the two async events subscribed, a
student who pays by bank debit is charged and never receives the pass; subscribe to them before enabling any
delayed method.

Razorpay: the app grants on the page's signed confirmation (`/v1/billing/razorpay/verify`) or on
`payment.captured`, never on `payment.authorized`. The page's confirmation proves authorisation, so payment
capture must be set to **automatic** in the Razorpay Dashboard (payment capture settings; exact menu path to be
verified); with manual capture, an uncaptured payment is later released to the student while the pass stays.
A `payment.captured` that carries no `ref` note is matched to its checkout by order id, so the pass is granted
even when the student closes the tab before the page confirms.

Checkout states (`checkouts.status`, no migration needed): `created` (Razorpay `created:<order id>`) ->
`pending` (Stripe delayed method) -> `paid` or `failed`; `paid` -> `refunded` or `disputed`. Unpaid rows
(`created`, `pending`, `failed`) are deleted after 30 days by the retention purge; Stripe's delayed methods
settle well inside that window.

### Daily jobs (scheduler)

`scripts/daily_jobs.py` runs each registered job once per UTC day from `--hour` (default 02:00 UTC, 07:30 IST).
It runs one job, `python -m prepzy_check.memory` (weekly learning-memory email; at most one email per
student per ISO week, so a daily run is the intended use). Before running a job the scheduler takes a database
claim for that job and UTC day, so a second scheduler copy, or a restart on the same day, does not run it again
and no student receives a duplicate weekly email. The data-retention purge is not a scheduler job: it
runs inside every app process. To add a job, append a `Job(...)` to `JOBS`.

- Local: the `scheduler` service in `docker-compose.yml` (same image, starts after `migrate`). Its output is in
  `docker compose logs scheduler`; the weekly mail lands in Mailpit.
- AWS: a second ECS service from the same task definition image with command
  `python scripts/daily_jobs.py --hour 2`, desired count 1 (one copy is enough; a second copy is harmless
  because of the per-day claim), no load balancer, the same secrets as the app (it needs `DATABASE_URL`, `PREPZY_AUTH_SECRET`, SMTP settings and
  `PREPZY_PUBLIC_URL`). Alternative: an EventBridge Scheduler rule that runs the task once a day with
  `python scripts/daily_jobs.py --once` (exit code non-zero when a job failed).
- Failure handling: each job runs in its own process with a 30-minute timeout; a failed job is retried hourly up
  to 3 times that day and the loop keeps running. Alarm on the log line `daily job ... finished: exit=` with a
  non-zero exit, or on `giving up until tomorrow`.
- Check after deploy: `python scripts/daily_jobs.py --list` in a task shell, then `--once` and read the
  `weekly learning-memory email: sent=.. skipped=..` line.

### Sandbox test checklist (owner, before live keys)

Use Stripe test mode and Razorpay test mode keys on a staging deploy whose webhook endpoints are registered with
the events above. For each row, confirm the result in the app (Plans screen / entitlement), in the
`checkouts` table status, and in the provider dashboard's webhook delivery log (every delivery answered 200;
a 400 means a signature, amount or unknown-checkout problem worth reading).

| # | Provider | Pass | Action | Expected |
|---|---|---|---|---|
| 1 | Stripe | 1-month | Buy with a test card | Pass active 30 days; `paid`; in-app "Payment received" |
| 2 | Stripe | 1-month | Full refund in the Dashboard | Pass removed (unused days only); `refunded`; in-app notice |
| 3 | Stripe | 1-month | Buy with the test card that opens a dispute | Pass removed; `disputed`; in-app notice |
| 4 | Stripe | 3-month | Rows 1 to 3 again for the 3-month pass | Same, with 90 days |
| 5 | Stripe | 1-month | Partial refund | Access stays (support decision, docs/29) |
| 6 | Stripe | either | Buy with a delayed method (enable ACH Direct Debit in test mode; use Stripe's documented test bank account that **succeeds**) | Right after checkout: `pending`, no pass. After `async_payment_succeeded`: pass active once; `paid` |
| 7 | Stripe | either | Same with Stripe's test bank account that **fails** | `failed`; no pass; in-app "Your payment did not go through" |
| 8 | Stripe | any | Redeliver a `checkout.session.completed` or `async_payment_succeeded` from the Dashboard | 200, nothing changes (no extra days) |
| 9 | Razorpay | 1-month | Buy with a test card / UPI test id | Pass active; `paid`; one grant even though both verify and `payment.captured` arrive |
| 10 | Razorpay | 1-month | Buy, then close the tab before the success screen | Pass still granted by `payment.captured` |
| 11 | Razorpay | 1-month | Full refund in the Dashboard | Pass removed; `refunded` |
| 12 | Razorpay | 1-month | Raise a test dispute (if the test Dashboard offers it) | Pass removed; `disputed` |
| 13 | Razorpay | 3-month | Rows 9, 11, 12 again for the 3-month pass | Same, with 90 days |
| 14 | both | any | Send a webhook with a wrong secret (edit the secret in the Dashboard briefly) | 400, nothing changes; restore the secret |

Record which event names the sandbox actually delivered for each row; docs/46 section 4 lists them as read from
the code only.

## 7. GCP `asia-south1` (Mumbai) equivalents

Cloud Run (port 8000, min instances 2, concurrency 80, `--no-cpu-throttling` for the retention task, health check
`/healthz`) + Cloud SQL for PostgreSQL 16 (private IP, `ssl_mode=ENCRYPTED_ONLY`, PITR on) + Secret Manager (mounted as
env) + a Cloud Run job for `python -m prepzy_check.migrate up`. Cloud Run has no SES: use any SMTP relay with
`PREPZY_SMTP_*` (port 587, STARTTLS). Cloud Run's front end sets `X-Forwarded-For`; set `PREPZY_TRUSTED_PROXIES` to
what your load balancer documents, and test with `/readyz` plus a request from two networks. Not verified here.

## 8. Local rehearsal

The compose stack runs five services: `db` (PostgreSQL 16), `mail` (Mailpit), `migrate` (runs once), `app`
and `scheduler`.

```
python scripts/make_local_env.py        # .env with fresh secrets (refuses to overwrite)
docker compose up --build               # app :8000, mail inbox :8025, Postgres :5432 (loopback only)
python -m prepzy_check.config check     # prints every problem the production start-up check would raise
docker compose exec app python -m prepzy_check.cms_admin create-admin --email you@example.com   # then open /cms
```
`PREPZY_LOCAL_STACK=1` (set by the generated `.env`) relaxes only: an `http://localhost` public URL, Postgres and
SMTP without TLS. Weak secrets are still refused. Never set it in a real environment.

## 9. CI/CD

The workflows are described in full in docs/51; this is the pointer for a deployer.

| Workflow | Trigger | What it does |
|---|---|---|
| `.github/workflows/ci.yml` | pull request, push to `main` | Lint, secret scan, dependency audit, tests on SQLite (three Python versions) and PostgreSQL 16 with migration replay and schema parity, browser tests, content audit, the release gate (enforced on `main`), image build and compose smoke |
| `.github/workflows/nightly.yml` | 20:30 UTC | The whole CI with the gate enforced, quarantined tests, an issue on failure |
| `.github/workflows/deploy.yml` | tag `v*` | CI on the tag; build once and push to GHCR by tag and digest with SBOM and a keyless cosign signature; then `deploy-ecs.yml` for `staging`, and for `production` after a required reviewer approves |
| `.github/workflows/deploy-ecs.yml` | called by `deploy.yml` | Assumes the environment's AWS role by OIDC (no stored keys); registers a task definition revision with the image digest; runs `python -m prepzy_check.migrate up` as a one-off task and requires exit 0; updates the service and waits until it is stable on the new revision; runs `scripts/smoke.sh`; returns the service to the previous revision if the smoke test fails |

To switch the pipeline on: create the repository variables, environments and the two IAM roles listed in
docs/51 section 6, and protect `main` as in docs/51 section 7. Until the variables exist the deploy jobs are
skipped and the workflow is green. The pipeline updates the **app** service only: after a release that changes
the scheduler or its jobs, update the scheduler service to the new task definition revision yourself. The ECS
service's container must be named `app` (or set `STAGING_ECS_CONTAINER` / `PRODUCTION_ECS_CONTAINER`), and the
service should run with `PREPZY_AUTO_MIGRATE=0` so that only the release step changes the schema. Local
equivalents: `scripts/regression.sh smoke|core|full|release`.

## 10. Environment variable reference

Generated from the registry `VARS` in `src/prepzy_check/config.py` (83 variables); `tests/test_config.py` fails
when the code reads a variable that is not in the registry, or when `.env.example` differs from it. Regenerate
the commented template with `python -m prepzy_check.config example`, list the registry with
`python -m prepzy_check.config list`, and validate an environment with `python -m prepzy_check.config check`.
"Required" means the production start-up check refuses to start without it. "Secret" values belong in Secrets
Manager or SSM, never in the image, git or a plain `environment` block.


### Core

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `PREPZY_ENV` |  |  | development | Set to `production` to turn on the strict start-up check, HSTS, JSON logs, email-verified sign-up and to forbid development shortcuts (dev mail log, random secrets). |
| `PREPZY_AUTH_SECRET` | yes | yes | (unset) | HMAC key for access tokens, password-reset and guardian links and the erasure pseudonyms. 32+ random characters. Rotating it signs every student out. |
| `PROFILE_SECRET` | yes | yes | (unset) | Key for the skill-profile store (profile keys are HMACs of the student id). 32+ random characters, different from PREPZY_AUTH_SECRET. Losing it orphans stored profiles. |
| `PREPZY_PROFILE_STORE` |  |  | auto | `db` keeps skill profiles in the database (backed up with it; the right choice on containers) or `file` keeps JSON files under PROFILE_DIR. Default: db on Postgres, file on SQLite. |
| `PROFILE_DIR` |  |  | .data/profiles | Folder for skill-profile files when PREPZY_PROFILE_STORE=file. |
| `CARTRIDGES_DIR` |  |  | <repo>/cartridges | Folder of exam cartridges (question banks). |
| `PREPZY_RELEASE_RECORD` |  |  | release_record.json | Path of release_record.json served at /v1/release. |
| `PREPZY_CMS_TOTP_ISSUER` |  |  | Prepzy CMS | Issuer name staff authenticator apps show for the CMS second factor (docs/48). |
| `PREPZY_ENGLISH_CALIBRATION_FILE` |  |  | (unset) | Calibration registry JSON that unlocks AI English scoring. Without it the scorer abstains. |
| `PREPZY_REVIEWER` |  |  | (unset) | Reviewer name recorded by the content-review command line tool only. |
| `ISOLATION_IDLE_WORKERS` |  |  | 4 | Idle sandbox workers kept for the maths engine (0-16). |
| `DOUBT_SOLVER_URL` |  |  | (unset) | Optional external tutor URL placed in handoff payloads. |
| `PREPZY_LOCAL_STACK` |  |  | 0 | Local docker compose only: `1` relaxes the production checks that cannot hold on a laptop (http://localhost public URL, Postgres without TLS, plaintext SMTP to the mail catcher). Secrets are still enforced. Never set in a deployment. |

### Addresses and sign-up

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `PREPZY_PUBLIC_URL` | yes |  | http://localhost:8000 | Origin of the app (https://app.example.com). Used in e-mailed links, payment redirects and SSO callbacks. https and not localhost in production. |
| `PREPZY_SITE_URL` |  |  | https://global.prepzy.ai | Origin of the marketing site for canonical URLs, sitemap and llms.txt. |
| `PREPZY_SIGNUP_MODE` |  |  | verify in production, instant otherwise | `verify` (e-mail link before the account exists; the production default) or `instant`. |

### Database

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `DATABASE_URL` | yes | yes | (unset) | postgresql://user:password@host:5432/dbname?sslmode=require. Unset: SQLite at PREPZY_DB. Contains a password: store it as a secret. |
| `PREPZY_DB` |  |  | .data/prepzy.db | SQLite file path when DATABASE_URL is unset (`:memory:` in tests). |
| `PREPZY_AUTO_MIGRATE` |  |  | 1 | `1` applies pending migrations at start; `0` only verifies and refuses to start while any are pending (use with `python -m prepzy_check.migrate up` as a release step). |
| `PREPZY_PG_SERIALIZE_TX` |  |  | 1 | `1` serialises write transactions across app instances with an advisory lock (SQLite semantics). Turn off only after auditing hot paths. |
| `PREPZY_PG_STATEMENT_TIMEOUT_MS` |  |  | 30000 | Postgres statement timeout in milliseconds. |
| `PREPZY_PG_CONNECT_TIMEOUT` |  |  | 5 | Postgres connect timeout in seconds. |
| `PREPZY_ALLOW_SQLITE_IN_PRODUCTION` |  |  | 0 | Escape hatch: `1` lets a single-node production run on SQLite. Not for containers with ephemeral disks. |
| `PREPZY_TEST_POSTGRES_URL` | tests only |  | (unset) | Test runs only: when set, every ephemeral test store is a throw-away schema on this Postgres server. |

### Mail

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `PREPZY_SMTP_HOST` | yes |  | (unset) | SMTP server. For Amazon SES in Mumbai: email-smtp.ap-south-1.amazonaws.com. Unset in production = no mail (start-up refuses). |
| `PREPZY_SMTP_PORT` |  |  | 587 | 587 (STARTTLS, default) or 465 with PREPZY_SMTP_SSL=1. |
| `PREPZY_SMTP_USER` |  |  | (unset) | SMTP username (SES: the SMTP credential's user name, not the IAM key id). |
| `PREPZY_SMTP_PASSWORD` |  | yes | (unset) | SMTP password. |
| `PREPZY_SMTP_TLS` |  |  | starttls | `starttls` (default, port 587), `ssl` (implicit TLS, port 465) or `none` (local mail catcher only; refused in production). Certificates are always verified. |
| `PREPZY_SMTP_SSL` |  |  | 0 | Older switch: `1` = implicit TLS. Prefer PREPZY_SMTP_TLS=ssl. |
| `PREPZY_SMTP_TIMEOUT` |  |  | 15 | Seconds for connect and each SMTP command. |
| `PREPZY_SMTP_RETRIES` |  |  | 3 | Delivery attempts for transient failures (exponential back-off). |
| `PREPZY_MAIL_FROM` | yes |  | Prepzy <no-reply@localhost> | From header; must be a verified sender/domain at your mail provider. |
| `PREPZY_SES_CONFIGURATION_SET` |  |  | (unset) | Optional Amazon SES configuration set name (bounce and complaint tracking); sent as X-SES-CONFIGURATION-SET. |

### Edge

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `PREPZY_TRUSTED_PROXIES` | yes |  | none | Comma-separated IPs/CIDRs of the load balancer(s) allowed to set X-Forwarded-For (e.g. 10.0.0.0/16). `none` = trust nobody. Must be set in production, otherwise every student shares the proxy's address in per-IP rate limits. |
| `PREPZY_HSTS_MAX_AGE` |  |  | 31536000 | Strict-Transport-Security max-age seconds (production only). |
| `PREPZY_HSTS_PRELOAD` |  |  | 0 | `1` adds `preload` to HSTS. Only after you have read the preload-list requirements: it is hard to undo. |
| `PREPZY_CSP_REPORT_ONLY` |  |  | 0 | `1` sends the app's Content-Security-Policy as report-only (use for a first rollout if you add third-party scripts). |

### Observability and operator access

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `PREPZY_LOG_FORMAT` |  |  | json in production, text otherwise | `json` (one object per line) or `text`. |
| `PREPZY_LOG_LEVEL` |  |  | INFO | Python log level. |
| `PREPZY_METRICS_TOKEN` |  | yes | (unset) | Bearer token for GET /metrics. Unset = /metrics answers 404. 24+ characters. |
| `PREPZY_ADMIN_TOKEN` |  | yes | (unset) | Header X-Admin-Token for the operator routes (/v1/admin/reports*, /v1/admin/north-star, /v1/admin/ai-cost). Unset = those routes answer 404. 24+ characters. |
| `PREPZY_REPORT_PULL_THRESHOLD` |  |  | 3 | Distinct students reporting an answer problem before a question is pulled from practice automatically. |
| `PREPZY_ANALYTICS_SECRET` |  | yes | (unset) | Key for the pseudonymous product-analytics ids (HMAC of the student id). Unset = derived from PREPZY_AUTH_SECRET. 16+ characters. Changing it unlinks older events, including from erasure (they then expire after 13 months). |

### Payments

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `RAZORPAY_KEY_ID` |  |  | (unset) | Razorpay key id (INR payments). With the secrets below, or none. |
| `RAZORPAY_KEY_SECRET` |  | yes | (unset) | Razorpay key secret. |
| `RAZORPAY_WEBHOOK_SECRET` |  | yes | (unset) | Razorpay webhook signing secret. |
| `STRIPE_SECRET_KEY` |  | yes | (unset) | Stripe secret key (USD payments). |
| `STRIPE_WEBHOOK_SECRET` |  | yes | (unset) | Stripe webhook signing secret. |

### Sign-in providers

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `PREPZY_GOOGLE_CLIENT_ID` |  |  | (unset) | Google OAuth client id (needs the `cryptography` package). |
| `PREPZY_GOOGLE_CLIENT_SECRET` |  | yes | (unset) | Google OAuth client secret. |
| `PREPZY_APPLE_CLIENT_ID` |  |  | (unset) | Sign in with Apple services id. |
| `PREPZY_APPLE_TEAM_ID` |  |  | (unset) | Apple developer team id. |
| `PREPZY_APPLE_KEY_ID` |  |  | (unset) | Apple Sign in key id. |
| `PREPZY_APPLE_PRIVATE_KEY` |  | yes | (unset) | Apple Sign in private key (PEM). |

### Models

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `PREPZY_LLM` |  |  | (unset) | `anthropic` or `openai` turns on photo reading, LLM extraction, the tutor and AI English scoring. Unset: the app runs keyless. |
| `PREPZY_LLM_MODEL` |  |  | (unset) | Exact, dated model id for PREPZY_LLM, e.g. claude-sonnet-4-5-20250929 or gpt-4o-2024-08-06. Production refuses a floating alias: the id must end in a release date (-YYYYMMDD or -YYYY-MM-DD), must not contain `latest`, and must have a price (built-in table or PREPZY_LLM_PRICES). |
| `PREPZY_LLM_PRICES` |  |  | built-in table (ai_cost.py) | JSON prices in USD per million tokens, added to or overriding the built-in table, e.g. {"claude-sonnet-4-5-20250929": [3, 15]} ([input, output]). Calls to a model with no price are refused in production (cost is never assumed to be 0). |
| `ANTHROPIC_API_KEY` |  | yes | (unset) | API key when PREPZY_LLM=anthropic, or when the CMS routes any AI feature to anthropic (v0.19, docs/48 section 9). Keys stay here; the CMS only shows whether one is set. |
| `OPENAI_API_KEY` |  | yes | (unset) | API key when PREPZY_LLM=openai, or when the CMS routes any AI feature to openai (also read by the legacy tutor service). |
| `PREPZY_AI_CATALOG` |  |  | built-in catalog (ai_routing.py) | JSON that adds to or overrides the model catalog the CMS may choose from (ai_routing.py), e.g. {"gpt-4.1-nano-2025-04-14": {"provider": "openai", "capabilities": ["chat"]}}. Capabilities: chat, vision, tts, stt. A chosen model must also be pinned and priced. PREPZY_LLM / PREPZY_LLM_MODEL stay the master switch and the fallback for features the CMS has not configured. |
| `PREPZY_MATHPIX_APP_ID` |  |  | (unset) | Mathpix app id: makes Mathpix the handwriting reader. |
| `PREPZY_MATHPIX_APP_KEY` |  | yes | (unset) | Mathpix app key. |

### AI cost control

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `PREPZY_AI_TOKENS_DAILY_FREE` |  |  | 40000 | Model tokens (input + output) a free-plan student may use per UTC day across all AI features. Over budget, features answer with their code-built text. |
| `PREPZY_AI_TOKENS_MONTHLY_FREE` |  |  | 300000 | Model tokens a free-plan student may use per UTC calendar month. |
| `PREPZY_AI_TOKENS_DAILY_PAID` |  |  | 300000 | Model tokens a paid-plan student may use per UTC day. |
| `PREPZY_AI_TOKENS_MONTHLY_PAID` |  |  | 3000000 | Model tokens a paid-plan student may use per UTC calendar month. |
| `PREPZY_AI_DAILY_CAP_USD` |  |  | 25 | Global model spend cap per UTC day in USD. At the cap every AI feature falls back to code-built answers until the day ends (fail closed). 0 turns AI calls off. |
| `PREPZY_AI_MONTHLY_CAP_USD` |  |  | 500 | Global model spend cap per UTC calendar month in USD. |
| `PREPZY_AI_ALERT_PCT` |  |  | 80 | Percent of a spend cap at which one alert is sent per period (and one more at 100%). |
| `PREPZY_ALERT_EMAIL` |  |  | (unset) | Operator address for spend alerts (sent with the app's mail settings). Unset: alerts are only logged. |

### App stores

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `PREPZY_ANDROID_PACKAGE` |  |  | (unset) | Android package id (Trusted Web Activity). Serves /.well-known/assetlinks.json only with the fingerprint below. |
| `PREPZY_ANDROID_SHA256` |  |  | (unset) | Comma-separated signing-certificate SHA-256 fingerprints (Play app-signing key, not the upload key). |
| `PREPZY_IOS_APP_ID` |  |  | (unset) | TEAMID.bundle.id for apple-app-site-association. |

### White-label API

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `TENANTS_FILE` |  |  | (unset) | JSON file of white-label tenants and API keys (whitelabel/ service). Contains secrets: mount it from the secret store. |

### Legacy tutor service (not started by the image)

| Variable | Required | Secret | Default | Purpose |
|---|---|---|---|---|
| `DOUBT_SOLVER_CHECKPOINT_DB` |  |  | (unset) | SQLite path for the legacy doubt_solver_app checkpoint store (not started by the container). |
| `GROQ_API_KEY` |  | yes | (unset) | Legacy doubt_solver_app only (not started by the container). |
| `PINECONE_API_KEY` |  | yes | (unset) | Legacy doubt_solver_app only. |
| `PINECONE_INDEX` |  |  | (unset) | Legacy doubt_solver_app only. |
| `PINECONE_CACHE_INDEX` |  |  | (unset) | Legacy doubt_solver_app only. |
| `PINECONE_NEET` |  |  | (unset) | Legacy doubt_solver_app only. |
| `TYPESAFE_API_KEY` |  | yes | (unset) | Legacy doubt_solver_app only (optional). |
| `TYPESAFE_JEV_MODEL` |  |  | jev-latest | Legacy doubt_solver_app only. |
