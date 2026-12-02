# Environment variables (pilot, 2 Dec 2026)

Generated from the code's own registry (`src/prepzy_check/config.py`, `VARS`); regenerate with the snippet in this
file's history or check the live list with `python -m prepzy_check.config list`. **Names, purposes and example formats
only: never put a real value in this file, in git, in chat or in email.** Values live only in the server's `.env`
(chmod 600). `python -m prepzy_check.config check` validates them (clean = "ready for production", exit code 0).

Pilot settings that differ from the defaults are in `docs/PILOT_PACK_2026-12-01.md` section 6 and
`docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md` section 3 (for example `PREPZY_SITE_CHAT_ENABLED=0`, the AI caps, and
`PREPZY_TRANSCRIPTION_V2` set to 1 only after `scripts/pilot_enable.py --apply`).

## Core

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_ENV` | optional |  | development | production | Set to `production` to turn on the strict start-up check, HSTS, JSON logs, email-verified sign-up and to forbid development shortcuts (dev mail log, random secrets). |
| `PREPZY_CMS_DEV_LOGIN` | optional |  | 0 |  | Set to `1` on a development or test server to show one-click staff sign-in buttons (admin, approver, reviewer, writer) on /cms, with no password or second factor. Start-up refuses it when PREPZY_ENV=production, and the route answers 404 there. |
| `PREPZY_LIMITS_PROFILE` | optional |  | auto | standard | Usage limits profile: `standard` (the published daily limits), `local` (generous limits for a developer machine or a demo) or `auto`: local for requests from this machine while PREPZY_ENV is not production, standard otherwise. An admin can override single limits in the CMS (Usage limits). |
| `PREPZY_AUTH_SECRET` | required in production | yes |  | (secret: set on the server) | HMAC key for access tokens, password-reset and guardian links and the erasure pseudonyms. 32+ random characters. Rotating it signs every student out. |
| `PROFILE_SECRET` | required in production | yes |  | (secret: set on the server) | Key for the skill-profile store (profile keys are HMACs of the student id). 32+ random characters, different from PREPZY_AUTH_SECRET. Losing it orphans stored profiles. |
| `PREPZY_PROFILE_STORE` | optional |  | auto |  | `db` keeps skill profiles in the database (backed up with it; the right choice on containers) or `file` keeps JSON files under PROFILE_DIR. Default: db on Postgres, file on SQLite. |
| `PROFILE_DIR` | optional |  | .data/profiles |  | Folder for skill-profile files when PREPZY_PROFILE_STORE=file. |
| `CARTRIDGES_DIR` | optional |  | <repo>/cartridges |  | Folder of exam cartridges (question banks). |
| `PREPZY_RELEASE_RECORD` | optional |  | release_record.json |  | Path of release_record.json served at /v1/release. |
| `PREPZY_CMS_TOTP_ISSUER` | optional |  | Prepzy CMS |  | Issuer name staff authenticator apps show for the CMS second factor (docs/48). |
| `PREPZY_ENGLISH_CALIBRATION_FILE` | optional |  |  |  | Calibration registry JSON that unlocks AI English scoring. Without it the scorer abstains. |
| `PREPZY_REVIEWER` | optional |  |  |  | Reviewer name recorded by the content-review command line tool only. |
| `ISOLATION_IDLE_WORKERS` | optional |  | 4 |  | Idle sandbox workers kept for the maths engine (0-16). |
| `DOUBT_SOLVER_URL` | optional |  |  |  | Optional external tutor URL placed in handoff payloads. |
| `PREPZY_LOCAL_STACK` | optional |  | 0 |  | Local docker compose only: `1` relaxes the production checks that cannot hold on a laptop (http://localhost public URL, Postgres without TLS, plaintext SMTP to the mail catcher). Secrets are still enforced. Never set in a deployment. |

## Question bank

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_BANK_SOURCE` | optional |  | files |  | Where the app reads questions from: `files` (default; the cartridge files, the source of truth) or `db` (the bank tables in a database, docs/QUESTION_BANK_DATABASE.md). Either way every item still passes the serve gate. |
| `PREPZY_BANK_DB_URL` | optional | yes |  | (secret: set on the server) | Database holding the bank tables when PREPZY_BANK_SOURCE=db: postgresql://, mysql:// or sqlite:///path. May be the same server as DATABASE_URL. Contains a password: mount it from the secret store. |
| `PREPZY_BANK_EXPECTED_HASH` | optional |  |  |  | bank_hash from the manifest.json of the export this release expects. In db mode start-up refuses when the database holds a different bank. Default: bank_export/manifest.json next to the code, if present. |
| `PREPZY_BANK_ALLOW_MISMATCH` | optional |  | 0 |  | Set to `1` to start in db mode although the database bank hash differs from the expected one (a deliberate, logged override). |

## Addresses

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_PUBLIC_URL` | required in production |  | http://localhost:8000 | https://app.global.prepzy.ai | Origin of the app (https://app.example.com). Used in e-mailed links, payment redirects and SSO callbacks. https and not localhost in production. |
| `PREPZY_SITE_URL` | optional |  | https://global.prepzy.ai | https://global.prepzy.ai | Origin of the marketing site for canonical URLs, sitemap and llms.txt. |
| `PREPZY_SIGNUP_MODE` | optional |  | verify in production, instant otherwise |  | `verify` (e-mail link before the account exists; the production default) or `instant`. |

## Database

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `DATABASE_URL` | required in production | yes |  | (secret: set on the server) | postgresql://user:password@host:5432/dbname?sslmode=require. Unset: SQLite at PREPZY_DB. Contains a password: store it as a secret. |
| `PREPZY_DB` | optional |  | .data/prepzy.db |  | SQLite file path when DATABASE_URL is unset (`:memory:` in tests). |
| `PREPZY_AUTO_MIGRATE` | optional |  | 1 |  | `1` applies pending migrations at start; `0` only verifies and refuses to start while any are pending (use with `python -m prepzy_check.migrate up` as a release step). |
| `PREPZY_PG_SERIALIZE_TX` | optional |  | 1 |  | `1` serialises write transactions across app instances with an advisory lock (SQLite semantics). Turn off only after auditing hot paths. |
| `PREPZY_PG_STATEMENT_TIMEOUT_MS` | optional |  | 30000 |  | Postgres statement timeout in milliseconds. |
| `PREPZY_PG_CONNECT_TIMEOUT` | optional |  | 5 |  | Postgres connect timeout in seconds. |
| `PREPZY_ALLOW_SQLITE_IN_PRODUCTION` | optional |  | 0 |  | Escape hatch: `1` lets a single-node production run on SQLite. Not for containers with ephemeral disks. |
| `PREPZY_TEST_POSTGRES_URL` | tests only |  |  |  | Test runs only: when set, every ephemeral test store is a throw-away schema on this Postgres server. |

## Mail

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_SMTP_HOST` | required in production |  |  | email-smtp.ap-south-1.amazonaws.com | SMTP server. For Amazon SES in Mumbai: email-smtp.ap-south-1.amazonaws.com. Unset in production = no mail (start-up refuses). |
| `PREPZY_SMTP_PORT` | optional |  | 587 |  | 587 (STARTTLS, default) or 465 with PREPZY_SMTP_SSL=1. DigitalOcean blocks outbound 25, 465 and 587: use the provider's alternate port there (2587 for SES). |
| `PREPZY_SMTP_USER` | optional |  |  |  | SMTP username (SES: the SMTP credential's user name, not the IAM key id). |
| `PREPZY_SMTP_PASSWORD` | optional | yes |  | (secret: set on the server) | SMTP password. |
| `PREPZY_SMTP_TLS` | optional |  | starttls |  | `starttls` (default, port 587), `ssl` (implicit TLS, port 465) or `none` (local mail catcher only; refused in production). Certificates are always verified. |
| `PREPZY_SMTP_SSL` | optional |  | 0 |  | Older switch: `1` = implicit TLS. Prefer PREPZY_SMTP_TLS=ssl. |
| `PREPZY_SMTP_TIMEOUT` | optional |  | 15 |  | Seconds for connect and each SMTP command. |
| `PREPZY_SMTP_RETRIES` | optional |  | 3 |  | Delivery attempts for transient failures (exponential back-off). |
| `PREPZY_MAIL_FROM` | required in production |  | Prepzy <no-reply@localhost> | Prepzy <no-reply@prepzy.ai> | From header; must be a verified sender/domain at your mail provider. |
| `PREPZY_DEMO_REQUEST_EMAIL` | optional |  |  | owner@prepzy.ai | Owner address that receives each "Request a demo" form from the home page (demo_requests.py; sent with the app's mail settings). Unset: PREPZY_ALERT_EMAIL; neither set: the request is stored for the CMS and only logged. |
| `PREPZY_REVIEW_REMINDER_EMAIL` | optional |  | 1 |  | The daily reviews-due email (review_reminders.py, release B4): on unless set to `0`. One email per student per UTC day, default on for adults only. |
| `PREPZY_SES_CONFIGURATION_SET` | optional |  |  |  | Optional Amazon SES configuration set name (bounce and complaint tracking); sent as X-SES-CONFIGURATION-SET. |

## WhatsApp verification

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `AISENSY_API_KEY` | optional | yes |  | (secret: set on the server) | AiSensy API Campaign key (AiSensy dashboard, Manage, API Key). Sends the one-time WhatsApp verification code (docs/WHATSAPP_VERIFICATION.md). Never log or commit it; regenerate it in AiSensy if it leaks. Unset = the verify step answers 'could not send' (fails closed). Example shape only; there is no default: a real key is a long random string. |
| `AISENSY_CAMPAIGN_NAME` | optional |  |  |  | Name of the Live AiSensy API campaign that is linked to your APPROVED authentication template (it must match exactly), for example `prepzy_phone_otp`. |
| `AISENSY_URL` | optional |  | https://backend.aisensy.com/campaign/t1/api/v2 |  | AiSensy campaign API endpoint; https only. |
| `AISENSY_COPY_CODE_BUTTON` | optional |  | 1 |  | `1` also sends the code in the template's Copy code button parameter (WhatsApp authentication templates need it); `0` sends the body parameter only. Match the 'Test Campaign' script in your AiSensy dashboard. |
| `PREPZY_REQUIRE_PHONE_VERIFY` | optional |  | 0 |  | `1` makes a verified WhatsApp number a condition of the AI features (photo checking, the tutor, Ask Prepzy AI replies); practice and mocks stay open. Needs the AiSensy settings above. Default off: verification is optional. |

## Edge

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_TRUSTED_PROXIES` | required in production |  | none | 172.16.0.0/12 | Comma-separated IPs/CIDRs of the load balancer(s) allowed to set X-Forwarded-For (e.g. 10.0.0.0/16). `none` = trust nobody. Must be set in production, otherwise every student shares the proxy's address in per-IP rate limits. With Caddy on the same Droplet as the app containers (docs/HOSTING_DIGITALOCEAN.md) this is the Docker bridge range, usually 172.16.0.0/12; test it from two networks. |
| `PREPZY_HSTS_MAX_AGE` | optional |  | 31536000 |  | Strict-Transport-Security max-age seconds (production only). |
| `PREPZY_HSTS_PRELOAD` | optional |  | 0 |  | `1` adds `preload` to HSTS. Only after you have read the preload-list requirements: it is hard to undo. |
| `PREPZY_CSP_REPORT_ONLY` | optional |  | 0 |  | `1` sends the app's Content-Security-Policy as report-only (use for a first rollout if you add third-party scripts). |

## Observability

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_LOG_FORMAT` | optional |  | json in production, text otherwise |  | `json` (one object per line) or `text`. |
| `PREPZY_LOG_LEVEL` | optional |  | INFO |  | Python log level. |
| `PREPZY_METRICS_TOKEN` | optional | yes |  | (secret: set on the server) | Bearer token for GET /metrics. Unset = /metrics answers 404. 24+ characters. |
| `PREPZY_ADMIN_TOKEN` | optional | yes |  | (secret: set on the server) | Header X-Admin-Token for the operator routes (/v1/admin/reports*, /v1/admin/north-star, /v1/admin/ai-cost). Unset = those routes answer 404. 24+ characters. |
| `PREPZY_REPORT_PULL_THRESHOLD` | optional |  | 3 |  | Distinct students reporting an answer problem before a question is pulled from practice automatically. |
| `PREPZY_ANALYTICS_SECRET` | optional | yes |  | (secret: set on the server) | Key for the pseudonymous product-analytics ids (HMAC of the student id). Unset = derived from PREPZY_AUTH_SECRET. 16+ characters. Changing it unlinks older events, including from erasure (they then expire after 13 months). |
| `PREPZY_SITE_CHAT_SALT` | optional | yes |  | (secret: set on the server) | Key for the pseudonymous marketing-chat rate-limit ids. Unset = derived from PREPZY_AUTH_SECRET. 16+ characters. Holds no student data. |

## Payments

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `RAZORPAY_KEY_ID` | optional |  |  |  | Razorpay key id (INR payments). With the secrets below, or none. |
| `RAZORPAY_KEY_SECRET` | optional | yes |  | (secret: set on the server) | Razorpay key secret. |
| `RAZORPAY_WEBHOOK_SECRET` | optional | yes |  | (secret: set on the server) | Razorpay webhook signing secret. |
| `STRIPE_SECRET_KEY` | optional | yes |  | (secret: set on the server) | Stripe secret key (USD payments). |
| `STRIPE_WEBHOOK_SECRET` | optional | yes |  | (secret: set on the server) | Stripe webhook signing secret. |

## Sign-in

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_GOOGLE_CLIENT_ID` | optional |  |  |  | Google OAuth client id (needs the `cryptography` package). |
| `PREPZY_GOOGLE_CLIENT_SECRET` | optional | yes |  | (secret: set on the server) | Google OAuth client secret. |
| `PREPZY_APPLE_CLIENT_ID` | optional |  |  |  | Sign in with Apple services id. |
| `PREPZY_APPLE_TEAM_ID` | optional |  |  |  | Apple developer team id. |
| `PREPZY_APPLE_KEY_ID` | optional |  |  |  | Apple Sign in key id. |
| `PREPZY_APPLE_PRIVATE_KEY` | optional | yes |  | (secret: set on the server) | Apple Sign in private key (PEM). |

## Models

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_LLM` | optional |  |  | openai | `anthropic` or `openai` turns on photo reading, LLM extraction, the tutor and AI English scoring. Unset: the app runs keyless. |
| `PREPZY_LLM_MODEL` | optional |  |  | gpt-6-luna | Exact, dated model id for PREPZY_LLM, e.g. claude-sonnet-4-5-20250929 or gpt-4o-2024-08-06. Production refuses a floating alias: the id must end in a release date (-YYYYMMDD or -YYYY-MM-DD), must not contain `latest`, and must have a price (built-in table or PREPZY_LLM_PRICES). |
| `PREPZY_LLM_PRICES` | optional |  | built-in table (ai_cost.py) |  | JSON prices in USD per million tokens, added to or overriding the built-in table, e.g. {"claude-sonnet-4-5-20250929": [3, 15]} ([input, output]). Calls to a model with no price are refused in production (cost is never assumed to be 0). |
| `ANTHROPIC_API_KEY` | optional | yes |  | (secret: set on the server) | API key when PREPZY_LLM=anthropic, or when the CMS routes any AI feature to anthropic (v0.19, docs/48 section 9). Keys stay here; the CMS only shows whether one is set. |
| `OPENAI_API_KEY` | optional | yes |  | (secret: set on the server) | API key when PREPZY_LLM=openai, or when the CMS routes any AI feature to openai (also read by the legacy tutor service). |
| `PREPZY_AI_CATALOG` | optional |  | built-in catalog (ai_routing.py) |  | JSON that adds to or overrides the model catalog the CMS may choose from (ai_routing.py), e.g. {"gpt-4.1-nano-2025-04-14": {"provider": "openai", "capabilities": ["chat"]}}. Capabilities: chat, vision, tts, stt. A chosen model must also be pinned and priced. PREPZY_LLM / PREPZY_LLM_MODEL stay the master switch and the fallback for features the CMS has not configured. |
| `PREPZY_LLM_REASONING_EFFORT` | optional |  |  | low | OpenAI reasoning effort sent with every call: `none`, `minimal`, `low`, `medium`, `high`, `xhigh` or `max` (what the model supports). Unset: the model's default. Example: PREPZY_LLM_MODEL=gpt-6-luna with `low`. |
| `PREPZY_REVIEW_CONFIRM_EFFORT` | optional |  | high |  | Reasoning effort of the confirmation pass the automatic content review (`tools auto-review`, docs/58) needs before a model-translated item counts as verified by code. With the same provider and model this is a diversity check, not an independent reader. |
| `PREPZY_REVIEW_CONFIRM_PROVIDER` | optional |  |  |  | Optional: a different provider for the confirmation pass (same values as PREPZY_LLM). Unset: the PREPZY_LLM provider. |
| `PREPZY_REVIEW_CONFIRM_MODEL` | optional |  |  |  | Optional: a different pinned model for the confirmation pass. When provider or model differs, approvals record the confirmation as independent. |
| `PREPZY_MATHPIX_APP_ID` | optional |  |  |  | Mathpix app id: makes Mathpix the handwriting reader. |
| `PREPZY_MATHPIX_APP_KEY` | optional | yes |  | (secret: set on the server) | Mathpix app key. |
| `PREPZY_UNPINNED_MODEL_ALLOW` | optional |  |  | gpt-6-luna | Comma list of model ids exempt from the dated-snapshot rule because the operator accepts that the vendor may change them (for example `gpt-6-luna`). Empty: every id must be dated. Still priced, metered and capped. |
| `PREPZY_DRAFTER_MODEL` | optional |  | gpt-6-luna |  | Content generation only (scripts, never the student app): the model that drafts question families in `python -m prepzy_check.family_gen`. Default gpt-6-luna. |
| `PREPZY_CONFIRMER_MODEL` | optional |  |  |  | Content generation only: the model that independently confirms each drafted family before code admits it (family_gen). |
| `PREPZY_SITE_CHAT_ENABLED` | optional |  | 0 | 0 | `1` shows the website chat as live at start (the CMS Site chat setting overrides it later). Its own daily message and spend caps apply. |

## AI cost

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_AI_TOKENS_DAILY_FREE` | optional |  | 40000 |  | Model tokens (input + output) a free-plan student may use per UTC day across all AI features. Over budget, features answer with their code-built text. |
| `PREPZY_AI_TOKENS_MONTHLY_FREE` | optional |  | 300000 |  | Model tokens a free-plan student may use per UTC calendar month. |
| `PREPZY_AI_TOKENS_DAILY_PAID` | optional |  | 300000 |  | Model tokens a paid-plan student may use per UTC day. |
| `PREPZY_AI_TOKENS_MONTHLY_PAID` | optional |  | 3000000 |  | Model tokens a paid-plan student may use per UTC calendar month. |
| `PREPZY_AI_DAILY_CAP_USD` | optional |  | 25 |  | Global model spend cap per UTC day in USD. At the cap every AI feature falls back to code-built answers until the day ends (fail closed). 0 turns AI calls off. |
| `PREPZY_AI_MONTHLY_CAP_USD` | optional |  | 500 |  | Global model spend cap per UTC calendar month in USD. |
| `PREPZY_AI_ALERT_PCT` | optional |  | 80 |  | Percent of a spend cap at which one alert is sent per period (and one more at 100%). |
| `PREPZY_ALERT_EMAIL` | optional |  |  | ops@prepzy.ai | Operator address for spend alerts (sent with the app's mail settings). Unset: alerts are only logged. |

## Exams

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_COMING_SOON` | optional |  |  |  | Exams and sections shown as coming soon and refused by the server (catalog.py). Unset: everything except SAT Math, GRE Quant and GMAT Quant. A comma list of cartridge ids replaces the list; `none` opens everything (staging, tests). |

## Accounts

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_REQUIRE_TERMS` | optional |  | 1 |  | Sign-up must carry the Terms of Service and Privacy Notice acceptance (recorded per version in legal_acceptance). Leave on; `0` exists only for old tests. |

## Content

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_PLAIN_EXPLANATIONS` | optional |  | 1 |  | `0` shows the verified original solutions and wrong-option notes instead of the approved plain-language rewrites (cartridges/*/review/explanations_plain.jsonl, D37). Display only: checks always use the originals. |

## Transcription

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_TRANSCRIPTION_V2` | optional |  | 0 | 0 | Set to `1` to turn on /v1/transcriptions (photos and PDFs read line by line, originals kept, every uncertain line confirmed by the student before checking). Off by default. In production set the transcription_v2 flag in the CMS FIRST (5% stage), then this switch: an unconfigured flag serves nobody in production (docs/65a section 2). |
| `PREPZY_TRANSCRIPTION_ACCEPT` | optional |  | 0.85 |  | Lower of the two readers' scores needed before a line both readers read the same way is accepted without asking. A single reader never auto-accepts (v0.22.1). The scores are uncalibrated: set this from the pilot benchmark (docs/54 section 6). |
| `PREPZY_TRANSCRIPTION_QUESTION_CONTEXT` | optional |  | 0 |  | Set to `1` to send the question text to the reader as context. Off by default, because context can pull a reading toward the expected answer. |
| `PREPZY_TRANSCRIPTION_READERS` | optional |  | consensus |  | `consensus` (default): when Mathpix and a vision model are both configured, both read every page and a line is accepted without asking only if they agree. `single`: the one configured photo reader. |
| `PREPZY_TRANSCRIPTION_RETENTION_DAYS` | optional |  | 30 |  | Days a transcription submission (original photos and PDFs, page views, readings, versions) is kept before it is deleted. |

## App stores

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `PREPZY_ANDROID_PACKAGE` | optional |  |  |  | Android package id (Trusted Web Activity). Serves /.well-known/assetlinks.json only with the fingerprint below. |
| `PREPZY_ANDROID_SHA256` | optional |  |  |  | Comma-separated signing-certificate SHA-256 fingerprints (Play app-signing key, not the upload key). |
| `PREPZY_IOS_APP_ID` | optional |  |  |  | TEAMID.bundle.id for apple-app-site-association. |

## White-label

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `TENANTS_FILE` | optional |  |  |  | JSON file of white-label tenants and API keys (whitelabel/ service). Contains secrets: mount it from the secret store. |

## Legacy tutor

| Name | Required? | Secret | Default | Example format | Purpose |
|---|---|---|---|---|---|
| `DOUBT_SOLVER_CHECKPOINT_DB` | optional |  |  |  | SQLite path for the legacy doubt_solver_app checkpoint store (not started by the container). |
| `GROQ_API_KEY` | optional | yes |  | (secret: set on the server) | Legacy doubt_solver_app only (not started by the container). |
| `PINECONE_API_KEY` | optional | yes |  | (secret: set on the server) | Legacy doubt_solver_app only. |
| `PINECONE_INDEX` | optional |  |  |  | Legacy doubt_solver_app only. |
| `PINECONE_CACHE_INDEX` | optional |  |  |  | Legacy doubt_solver_app only. |
| `PINECONE_NEET` | optional |  |  |  | Legacy doubt_solver_app only. |
| `TYPESAFE_API_KEY` | optional | yes |  | (secret: set on the server) | Legacy doubt_solver_app only (optional). |
| `TYPESAFE_JEV_MODEL` | optional |  | jev-latest |  | Legacy doubt_solver_app only. |
