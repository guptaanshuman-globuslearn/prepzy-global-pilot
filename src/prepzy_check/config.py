"""Every environment variable the service reads, in one registry, plus the production start-up check.

    PYTHONPATH=src python -m prepzy_check.config check      # validate the current environment (exit 1 if not ready)
    PYTHONPATH=src python -m prepzy_check.config example    # print .env.example (it is generated from VARS)
    PYTHONPATH=src python -m prepzy_check.config list       # name, requirement, default, secret?

`VARS` is the single list. tests/test_config.py fails when source code reads a variable that is missing
here, and when `.env.example` differs from what `render_env_example()` prints, so the documentation cannot
drift from the code.

With PREPZY_ENV=production the app refuses to start (`enforce_production`, called by the entry point
`prepzy_check.api:app`) unless secrets are real, the database is Postgres over TLS, the public URL is https,
mail is configured and the trusted-proxy setting has been chosen deliberately. Library use of `create_app`
in tests and notebooks is not affected (it keeps its own minimal secret check).
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

# requirement levels
REQUIRED_PROD = "required in production"
OPTIONAL = "optional"
TESTS = "tests only"


@dataclass(frozen=True)
class Var:
    name: str
    group: str
    purpose: str
    need: str = OPTIONAL
    default: str = ""
    secret: bool = False
    example: str = ""            # what .env.example shows (never a real secret)


VARS: tuple[Var, ...] = (
    # ------------------------------------------------------------------ core
    Var("PREPZY_ENV", "Core", "Set to `production` to turn on the strict start-up check, HSTS, JSON logs, "
        "email-verified sign-up and to forbid development shortcuts (dev mail log, random secrets).",
        default="development", example="production"),
    Var("PREPZY_CMS_DEV_LOGIN", "Core", "Set to `1` on a development or test server to show one-click staff "
        "sign-in buttons (admin, approver, reviewer, writer) on /cms, with no password or second factor. "
        "Start-up refuses it when PREPZY_ENV=production, and the route answers 404 there.", default="0"),
    Var("PREPZY_LIMITS_PROFILE", "Core", "Usage limits profile: `standard` (the published daily limits), `local` "
        "(generous limits for a developer machine or a demo) or `auto`: local for requests from this machine "
        "while PREPZY_ENV is not production, standard otherwise. An admin can override single limits in the "
        "CMS (Usage limits).", default="auto", example="standard"),
    Var("PREPZY_AUTH_SECRET", "Core", "HMAC key for access tokens, password-reset and guardian links and the "
        "erasure pseudonyms. 32+ random characters. Rotating it signs every student out.",
        REQUIRED_PROD, secret=True, example="CHANGE_ME_generate_with_openssl_rand_hex_32"),
    Var("PROFILE_SECRET", "Core", "Key for the skill-profile store (profile keys are HMACs of the student id). "
        "32+ random characters, different from PREPZY_AUTH_SECRET. Losing it orphans stored profiles.",
        REQUIRED_PROD, secret=True, example="CHANGE_ME_generate_a_different_one"),
    Var("PREPZY_PROFILE_STORE", "Core", "`db` keeps skill profiles in the database (backed up with it; the right "
        "choice on containers) or `file` keeps JSON files under PROFILE_DIR. Default: db on Postgres, file on SQLite.",
        default="auto"),
    Var("PROFILE_DIR", "Core", "Folder for skill-profile files when PREPZY_PROFILE_STORE=file.",
        default=".data/profiles"),
    Var("CARTRIDGES_DIR", "Core", "Folder of exam cartridges (question banks).", default="<repo>/cartridges"),
    Var("PREPZY_BANK_SOURCE", "Question bank", "Where the app reads questions from: `files` (default; the "
        "cartridge files, the source of truth) or `db` (the bank tables in a database, docs/QUESTION_BANK_DATABASE.md). "
        "Either way every item still passes the serve gate.", default="files"),
    Var("PREPZY_BANK_DB_URL", "Question bank", "Database holding the bank tables when PREPZY_BANK_SOURCE=db: "
        "postgresql://, mysql:// or sqlite:///path. May be the same server as DATABASE_URL. Contains a password: "
        "mount it from the secret store.", secret=True),
    Var("PREPZY_BANK_EXPECTED_HASH", "Question bank", "bank_hash from the manifest.json of the export this release "
        "expects. In db mode start-up refuses when the database holds a different bank. Default: bank_export/manifest.json "
        "next to the code, if present."),
    Var("PREPZY_BANK_ALLOW_MISMATCH", "Question bank", "Set to `1` to start in db mode although the database bank "
        "hash differs from the expected one (a deliberate, logged override).", default="0"),
    Var("PREPZY_RELEASE_RECORD", "Core", "Path of release_record.json served at /v1/release.",
        default="release_record.json"),
    Var("PREPZY_CMS_TOTP_ISSUER", "Core", "Issuer name staff authenticator apps show for the CMS "
        "second factor (docs/48).", default="Prepzy CMS"),
    Var("PREPZY_ENGLISH_CALIBRATION_FILE", "Core", "Calibration registry JSON that unlocks AI English scoring. "
        "Without it the scorer abstains."),
    Var("PREPZY_REVIEWER", "Core", "Reviewer name recorded by the content-review command line tool only."),
    Var("ISOLATION_IDLE_WORKERS", "Core", "Idle sandbox workers kept for the maths engine (0-16).", default="4"),
    Var("DOUBT_SOLVER_URL", "Core", "Optional external tutor URL placed in handoff payloads."),
    # ------------------------------------------------------------------ addresses
    Var("PREPZY_PUBLIC_URL", "Addresses", "Origin of the app (https://app.example.com). Used in e-mailed links, "
        "payment redirects and SSO callbacks. https and not localhost in production.",
        REQUIRED_PROD, default="http://localhost:8000", example="https://app.global.prepzy.ai"),
    Var("PREPZY_SITE_URL", "Addresses", "Origin of the marketing site for canonical URLs, sitemap and llms.txt.",
        default="https://global.prepzy.ai", example="https://global.prepzy.ai"),
    Var("PREPZY_SIGNUP_MODE", "Addresses", "`verify` (e-mail link before the account exists; the production "
        "default) or `instant`.", default="verify in production, instant otherwise"),
    # ------------------------------------------------------------------ database
    Var("DATABASE_URL", "Database", "postgresql://user:password@host:5432/dbname?sslmode=require. "
        "Unset: SQLite at PREPZY_DB. Contains a password: store it as a secret.",
        REQUIRED_PROD, secret=True, example="postgresql://prepzy_app:CHANGE_ME@your-managed-db-host:25060/prepzy?sslmode=require"),
    Var("PREPZY_DB", "Database", "SQLite file path when DATABASE_URL is unset (`:memory:` in tests).",
        default=".data/prepzy.db"),
    Var("PREPZY_AUTO_MIGRATE", "Database", "`1` applies pending migrations at start; `0` only verifies and "
        "refuses to start while any are pending (use with `python -m prepzy_check.migrate up` as a release step).",
        default="1"),
    Var("PREPZY_PG_SERIALIZE_TX", "Database", "`1` serialises write transactions across app instances with an "
        "advisory lock (SQLite semantics). Turn off only after auditing hot paths.", default="1"),
    Var("PREPZY_PG_STATEMENT_TIMEOUT_MS", "Database", "Postgres statement timeout in milliseconds.",
        default="30000"),
    Var("PREPZY_PG_CONNECT_TIMEOUT", "Database", "Postgres connect timeout in seconds.", default="5"),
    Var("PREPZY_ALLOW_SQLITE_IN_PRODUCTION", "Database", "Escape hatch: `1` lets a single-node production run "
        "on SQLite. Not for containers with ephemeral disks.", default="0"),
    Var("PREPZY_LOCAL_STACK", "Core", "Local docker compose only: `1` relaxes the production checks that cannot "
        "hold on a laptop (http://localhost public URL, Postgres without TLS, plaintext SMTP to the mail catcher). "
        "Secrets are still enforced. Never set in a deployment.", default="0"),
    Var("PREPZY_TEST_POSTGRES_URL", "Database", "Test runs only: when set, every ephemeral test store is a "
        "throw-away schema on this Postgres server.", TESTS, example=""),
    # ------------------------------------------------------------------ mail
    Var("PREPZY_SMTP_HOST", "Mail", "SMTP server. For Amazon SES in Mumbai: "
        "email-smtp.ap-south-1.amazonaws.com. Unset in production = no mail (start-up refuses).",
        REQUIRED_PROD, example="email-smtp.ap-south-1.amazonaws.com"),
    Var("PREPZY_SMTP_PORT", "Mail", "587 (STARTTLS, default) or 465 with PREPZY_SMTP_SSL=1. "
        "DigitalOcean blocks outbound 25, 465 and 587: use the provider's alternate port there (2587 for SES).",
        default="587"),
    Var("PREPZY_SMTP_USER", "Mail", "SMTP username (SES: the SMTP credential's user name, not the IAM key id)."),
    Var("PREPZY_SMTP_PASSWORD", "Mail", "SMTP password.", secret=True),
    Var("PREPZY_SMTP_TLS", "Mail", "`starttls` (default, port 587), `ssl` (implicit TLS, port 465) or `none` "
        "(local mail catcher only; refused in production). Certificates are always verified.", default="starttls"),
    Var("PREPZY_SMTP_SSL", "Mail", "Older switch: `1` = implicit TLS. Prefer PREPZY_SMTP_TLS=ssl.", default="0"),
    Var("PREPZY_SMTP_TIMEOUT", "Mail", "Seconds for connect and each SMTP command.", default="15"),
    Var("PREPZY_SMTP_RETRIES", "Mail", "Delivery attempts for transient failures (exponential back-off).",
        default="3"),
    Var("PREPZY_MAIL_FROM", "Mail", "From header; must be a verified sender/domain at your mail provider.",
        REQUIRED_PROD, default="Prepzy <no-reply@localhost>", example="Prepzy <no-reply@prepzy.ai>"),
    Var("PREPZY_DEMO_REQUEST_EMAIL", "Mail", "Owner address that receives each \"Request a demo\" form from the "
        "home page (demo_requests.py; sent with the app's mail settings). Unset: PREPZY_ALERT_EMAIL; neither set: the "
        "request is stored for the CMS and only logged.", example="owner@prepzy.ai"),
    Var("PREPZY_REVIEW_REMINDER_EMAIL", "Mail", "The daily reviews-due email (review_reminders.py, release B4): "
        "on unless set to `0`. One email per student per UTC day, default on for adults only.", default="1"),
    Var("PREPZY_SES_CONFIGURATION_SET", "Mail", "Optional Amazon SES configuration set name (bounce and "
        "complaint tracking); sent as X-SES-CONFIGURATION-SET."),
    # ------------------------------------------------------------------ WhatsApp phone verification
    Var("AISENSY_API_KEY", "WhatsApp verification", "AiSensy API Campaign key (AiSensy dashboard, Manage, API "
        "Key). Sends the one-time WhatsApp verification code (docs/WHATSAPP_VERIFICATION.md). Never log or "
        "commit it; regenerate it in AiSensy if it leaks. Unset = the verify step answers 'could not send' "
        "(fails closed). Example shape only; there is no default: a real key is a long random string.", secret=True),
    Var("AISENSY_CAMPAIGN_NAME", "WhatsApp verification", "Name of the Live AiSensy API campaign that is linked "
        "to your APPROVED authentication template (it must match exactly), for example `prepzy_phone_otp`."),
    Var("AISENSY_URL", "WhatsApp verification", "AiSensy campaign API endpoint; https only.",
        default="https://backend.aisensy.com/campaign/t1/api/v2"),
    Var("AISENSY_COPY_CODE_BUTTON", "WhatsApp verification", "`1` also sends the code in the template's Copy "
        "code button parameter (WhatsApp authentication templates need it); `0` sends the body parameter only. "
        "Match the 'Test Campaign' script in your AiSensy dashboard.", default="1"),
    Var("PREPZY_REQUIRE_PHONE_VERIFY", "WhatsApp verification", "`1` makes a verified WhatsApp number a condition of "
        "the AI features (photo checking, the tutor, Ask Prepzy AI replies); practice and mocks stay open. "
        "Needs the AiSensy settings above. Default off: verification is optional.", default="0"),
    # ------------------------------------------------------------------ edge and observability
    Var("PREPZY_TRUSTED_PROXIES", "Edge", "Comma-separated IPs/CIDRs of the load balancer(s) allowed to set "
        "X-Forwarded-For (e.g. 10.0.0.0/16). `none` = trust nobody. Must be set in production, otherwise every "
        "student shares the proxy's address in per-IP rate limits. With Caddy on the same Droplet as the app "
        "containers (docs/HOSTING_DIGITALOCEAN.md) this is "
        "the Docker bridge range, usually 172.16.0.0/12; test it from two networks.", REQUIRED_PROD, default="none",
        example="172.16.0.0/12"),
    Var("PREPZY_HSTS_MAX_AGE", "Edge", "Strict-Transport-Security max-age seconds (production only).",
        default="31536000"),
    Var("PREPZY_HSTS_PRELOAD", "Edge", "`1` adds `preload` to HSTS. Only after you have read the preload-list "
        "requirements: it is hard to undo.", default="0"),
    Var("PREPZY_CSP_REPORT_ONLY", "Edge", "`1` sends the app's Content-Security-Policy as report-only "
        "(use for a first rollout if you add third-party scripts).", default="0"),
    Var("PREPZY_LOG_FORMAT", "Observability", "`json` (one object per line) or `text`.",
        default="json in production, text otherwise"),
    Var("PREPZY_LOG_LEVEL", "Observability", "Python log level.", default="INFO"),
    Var("PREPZY_METRICS_TOKEN", "Observability", "Bearer token for GET /metrics. Unset = /metrics answers 404. "
        "24+ characters.", secret=True, example="CHANGE_ME_generate_with_openssl_rand_hex_24"),
    Var("PREPZY_ADMIN_TOKEN", "Observability", "Header X-Admin-Token for the operator routes (/v1/admin/reports*, "
        "/v1/admin/north-star, /v1/admin/ai-cost). Unset = those routes answer 404. 24+ characters.", secret=True,
        example="CHANGE_ME_generate_with_openssl_rand_hex_24"),
    Var("PREPZY_REPORT_PULL_THRESHOLD", "Observability", "Distinct students reporting an answer problem before a "
        "question is pulled from practice automatically.", default="3"),
    Var("PREPZY_ANALYTICS_SECRET", "Observability", "Key for the pseudonymous product-analytics ids (HMAC of the "
        "student id). Unset = derived from PREPZY_AUTH_SECRET. 16+ characters. Changing it unlinks older events, "
        "including from erasure (they then expire after 13 months).", secret=True),
    Var("PREPZY_SITE_CHAT_SALT", "Observability", "Key for the pseudonymous marketing-chat rate-limit ids. Unset = "
        "derived from PREPZY_AUTH_SECRET. 16+ characters. Holds no student data.", secret=True),
    # ------------------------------------------------------------------ payments
    Var("RAZORPAY_KEY_ID", "Payments", "Razorpay key id (INR payments). With the secrets below, or none."),
    Var("RAZORPAY_KEY_SECRET", "Payments", "Razorpay key secret.", secret=True),
    Var("RAZORPAY_WEBHOOK_SECRET", "Payments", "Razorpay webhook signing secret.", secret=True),
    Var("STRIPE_SECRET_KEY", "Payments", "Stripe secret key (USD payments).", secret=True),
    Var("STRIPE_WEBHOOK_SECRET", "Payments", "Stripe webhook signing secret.", secret=True),
    # ------------------------------------------------------------------ sign-in providers
    Var("PREPZY_GOOGLE_CLIENT_ID", "Sign-in", "Google OAuth client id (needs the `cryptography` package)."),
    Var("PREPZY_GOOGLE_CLIENT_SECRET", "Sign-in", "Google OAuth client secret.", secret=True),
    Var("PREPZY_APPLE_CLIENT_ID", "Sign-in", "Sign in with Apple services id."),
    Var("PREPZY_APPLE_TEAM_ID", "Sign-in", "Apple developer team id."),
    Var("PREPZY_APPLE_KEY_ID", "Sign-in", "Apple Sign in key id."),
    Var("PREPZY_APPLE_PRIVATE_KEY", "Sign-in", "Apple Sign in private key (PEM).", secret=True),
    # ------------------------------------------------------------------ models
    Var("PREPZY_LLM", "Models", "`anthropic` or `openai` turns on photo reading, LLM extraction, the tutor and "
        "AI English scoring. Unset: the app runs keyless.", example="openai"),
    Var("PREPZY_LLM_MODEL", "Models", "Exact, dated model id for PREPZY_LLM, e.g. claude-sonnet-4-5-20250929 or "
        "gpt-4o-2024-08-06. Production refuses a floating alias: the id must end in a release date (-YYYYMMDD or "
        "-YYYY-MM-DD), must not contain `latest`, and must have a price (built-in table or PREPZY_LLM_PRICES).",
        example="gpt-6-luna"),
    Var("PREPZY_LLM_PRICES", "Models", "JSON prices in USD per million tokens, added to or overriding the built-in "
        "table, e.g. {\"claude-sonnet-4-5-20250929\": [3, 15]} ([input, output]). Calls to a model with no price are "
        "refused in production (cost is never assumed to be 0).", default="built-in table (ai_cost.py)"),
    Var("ANTHROPIC_API_KEY", "Models", "API key when PREPZY_LLM=anthropic, or when the CMS routes any AI feature "
        "to anthropic (v0.19, docs/48 section 9). Keys stay here; the CMS only shows whether one is set.",
        secret=True),
    Var("OPENAI_API_KEY", "Models", "API key when PREPZY_LLM=openai, or when the CMS routes any AI feature to openai "
        "(also read by the legacy tutor service).", secret=True, example="CHANGE_ME_set_in_the_secret_store"),
    Var("PREPZY_AI_CATALOG", "Models", "JSON that adds to or overrides the model catalog the CMS may choose from "
        "(ai_routing.py), e.g. {\"gpt-4.1-nano-2025-04-14\": {\"provider\": \"openai\", \"capabilities\": "
        "[\"chat\"]}}. Capabilities: chat, vision, tts, stt. A chosen model must also be pinned and priced. "
        "PREPZY_LLM / PREPZY_LLM_MODEL stay the master switch and the fallback for features the CMS has not "
        "configured.", default="built-in catalog (ai_routing.py)"),
    # ------------------------------------------------------------------ AI cost control (ai_cost.py)
    Var("PREPZY_AI_TOKENS_DAILY_FREE", "AI cost", "Model tokens (input + output) a free-plan student may use per "
        "UTC day across all AI features. Over budget, features answer with their code-built text.", default="40000"),
    Var("PREPZY_AI_TOKENS_MONTHLY_FREE", "AI cost", "Model tokens a free-plan student may use per UTC calendar "
        "month.", default="300000"),
    Var("PREPZY_AI_TOKENS_DAILY_PAID", "AI cost", "Model tokens a paid-plan student may use per UTC day.",
        default="300000"),
    Var("PREPZY_AI_TOKENS_MONTHLY_PAID", "AI cost", "Model tokens a paid-plan student may use per UTC calendar "
        "month.", default="3000000"),
    Var("PREPZY_AI_DAILY_CAP_USD", "AI cost", "Global model spend cap per UTC day in USD. At the cap every AI "
        "feature falls back to code-built answers until the day ends (fail closed). 0 turns AI calls off.",
        default="25"),
    Var("PREPZY_AI_MONTHLY_CAP_USD", "AI cost", "Global model spend cap per UTC calendar month in USD.",
        default="500"),
    Var("PREPZY_AI_ALERT_PCT", "AI cost", "Percent of a spend cap at which one alert is sent per period (and one "
        "more at 100%).", default="80"),
    Var("PREPZY_ALERT_EMAIL", "AI cost", "Operator address for spend alerts (sent with the app's mail settings). "
        "Unset: alerts are only logged.", example="ops@prepzy.ai"),
    Var("PREPZY_LLM_REASONING_EFFORT", "Models", "OpenAI reasoning effort sent with every call: `none`, `minimal`, "
        "`low`, `medium`, `high`, `xhigh` or `max` (what the model supports). Unset: the model's default. "
        "Example: PREPZY_LLM_MODEL=gpt-6-luna with `low`.", example="low"),
    Var("PREPZY_REVIEW_CONFIRM_EFFORT", "Models", "Reasoning effort of the confirmation pass the automatic "
        "content review (`tools auto-review`, docs/58) needs before a model-translated item counts as verified by "
        "code. With the same provider and model this is a diversity check, not an independent reader.",
        default="high"),
    Var("PREPZY_COMING_SOON", "Exams", "Exams and sections shown as coming soon and refused by the server "
        "(catalog.py). Unset: everything except SAT Math, GRE Quant and GMAT Quant. A comma "
        "list of cartridge ids replaces the list; `none` opens everything (staging, tests)."),
    Var("PREPZY_REVIEW_CONFIRM_PROVIDER", "Models", "Optional: a different provider for the confirmation pass "
        "(same values as PREPZY_LLM). Unset: the PREPZY_LLM provider."),
    Var("PREPZY_REVIEW_CONFIRM_MODEL", "Models", "Optional: a different pinned model for the confirmation pass. "
        "When provider or model differs, approvals record the confirmation as independent."),
    Var("PREPZY_MATHPIX_APP_ID", "Models", "Mathpix app id: makes Mathpix the handwriting reader."),
    Var("PREPZY_MATHPIX_APP_KEY", "Models", "Mathpix app key.", secret=True),
    Var("PREPZY_REQUIRE_TERMS", "Accounts", "Sign-up must carry the Terms of Service and Privacy Notice "
        "acceptance (recorded per version in legal_acceptance). Leave on; `0` exists only for old tests.",
        default="1"),
    # ------------------------------------------------------------------ v0.22 maths transcription (docs/54)
    Var("PREPZY_UNPINNED_MODEL_ALLOW", "Models", "Comma list of model ids exempt from the dated-snapshot rule because the "
        "operator accepts that the vendor may change them (for example `gpt-6-luna`). Empty: every id must be dated. "
        "Still priced, metered and capped.", example="gpt-6-luna"),
    Var("PREPZY_PLAIN_EXPLANATIONS", "Content", "`0` shows the verified original solutions and wrong-option notes "
        "instead of the approved plain-language rewrites (cartridges/*/review/explanations_plain.jsonl, D37). "
        "Display only: checks always use the originals.", default="1"),
    Var("PREPZY_DRAFTER_MODEL", "Models", "Content generation only (scripts, never the student app): the model that "
        "drafts question families in `python -m prepzy_check.family_gen`. Default gpt-6-luna.", default="gpt-6-luna"),
    Var("PREPZY_CONFIRMER_MODEL", "Models", "Content generation only: the model that independently confirms each "
        "drafted family before code admits it (family_gen).", default=""),
    Var("PREPZY_SITE_CHAT_ENABLED", "Models", "`1` shows the website chat as live at start (the CMS Site chat setting "
        "overrides it later). Its own daily message and spend caps apply.", default="0", example="0"),
    Var("PREPZY_TRANSCRIPTION_V2", "Transcription", "Set to `1` to turn on /v1/transcriptions (photos and PDFs "
        "read line by line, originals kept, every uncertain line confirmed by the student before checking). "
        "Off by default. In production set the transcription_v2 flag in the CMS FIRST (5% stage), then this "
        "switch: an unconfigured flag serves nobody in production (docs/65a section 2).", default="0", example="0"),
    Var("PREPZY_TRANSCRIPTION_ACCEPT", "Transcription", "Lower of the two readers' scores needed before a line "
        "both readers read the same way is accepted without asking. A single reader never auto-accepts "
        "(v0.22.1). The scores are uncalibrated: set this from the pilot benchmark (docs/54 section 6).",
        default="0.85"),
    Var("PREPZY_TRANSCRIPTION_QUESTION_CONTEXT", "Transcription", "Set to `1` to send the question text to the "
        "reader as context. Off by default, because context can pull a reading toward the expected answer.",
        default="0"),
    Var("PREPZY_TRANSCRIPTION_READERS", "Transcription", "`consensus` (default): when Mathpix and a vision model "
        "are both configured, both read every page and a line is accepted without asking only if they agree. "
        "`single`: the one configured photo reader.", default="consensus"),
    Var("PREPZY_TRANSCRIPTION_RETENTION_DAYS", "Transcription", "Days a transcription submission (original "
        "photos and PDFs, page views, readings, versions) is kept before it is deleted.", default="30"),
    # ------------------------------------------------------------------ app stores
    Var("PREPZY_ANDROID_PACKAGE", "App stores", "Android package id (Trusted Web Activity). Serves "
        "/.well-known/assetlinks.json only with the fingerprint below."),
    Var("PREPZY_ANDROID_SHA256", "App stores", "Comma-separated signing-certificate SHA-256 fingerprints "
        "(Play app-signing key, not the upload key)."),
    Var("PREPZY_IOS_APP_ID", "App stores", "TEAMID.bundle.id for apple-app-site-association."),
    # ------------------------------------------------------------------ white-label API (whitelabel/)
    Var("TENANTS_FILE", "White-label", "JSON file of white-label tenants and API keys (whitelabel/ service). "
        "Contains secrets: mount it from the secret store."),
    Var("DOUBT_SOLVER_CHECKPOINT_DB", "Legacy tutor", "SQLite path for the legacy doubt_solver_app "
        "checkpoint store (not started by the container)."),
    Var("GROQ_API_KEY", "Legacy tutor", "Legacy doubt_solver_app only (not started by the container).",
        secret=True),
    Var("PINECONE_API_KEY", "Legacy tutor", "Legacy doubt_solver_app only.", secret=True),
    Var("PINECONE_INDEX", "Legacy tutor", "Legacy doubt_solver_app only."),
    Var("PINECONE_CACHE_INDEX", "Legacy tutor", "Legacy doubt_solver_app only."),
    Var("PINECONE_NEET", "Legacy tutor", "Legacy doubt_solver_app only."),
    Var("TYPESAFE_API_KEY", "Legacy tutor", "Legacy doubt_solver_app only (optional).", secret=True),
    Var("TYPESAFE_JEV_MODEL", "Legacy tutor", "Legacy doubt_solver_app only.", default="jev-latest"),
)

BY_NAME = {v.name: v for v in VARS}


class ConfigError(RuntimeError):
    pass


# ------------------------------------------------------------------------------------ the checks
# Words that mark a value as a template. Deliberately not digit runs such as 0000 or 1234: a genuine
# `openssl rand -hex 32` contains those about once in 500 secrets and must never be rejected for it.
PLACEHOLDER = re.compile(r"change[-_ ]?me|changeme|replace[-_ ]?me|example|secret|password|please|dev[-_ ]?only|"
                         r"not[-_ ]?a[-_ ]?secret|todo|your[-_ ]?(key|token|secret)", re.I)


def weak_secret(value: str, minimum: int = 32) -> str | None:
    """Why `value` is not an acceptable secret, or None."""
    if len(value) < minimum:
        return f"shorter than {minimum} characters"
    if PLACEHOLDER.search(value):
        return "looks like a placeholder (contains change-me/secret/password/example/...)"
    if len(set(value)) < 8:
        return "has fewer than 8 distinct characters"
    return None


def _truthy(v: str | None) -> bool:
    return (v or "").strip().lower() in {"1", "true", "yes", "on"}


def check(env=None) -> tuple[list[str], list[str]]:
    """(errors, warnings) for `env` as a production deployment. Errors must block start-up."""
    env = env if env is not None else os.environ
    get = lambda k: (env.get(k) or "").strip()      # noqa: E731
    errors: list[str] = []
    warnings: list[str] = []

    if _truthy(get("PREPZY_CMS_DEV_LOGIN")):
        errors.append("PREPZY_CMS_DEV_LOGIN must be off in production: it signs staff in without a password "
                      "or second factor")
    local = _truthy(get("PREPZY_LOCAL_STACK"))
    if local:
        warnings.append("PREPZY_LOCAL_STACK=1: https, database TLS and SMTP TLS checks are relaxed. "
                        "This is for docker compose on a laptop, never for a deployment")

    def need(name: str, why: str) -> None:
        errors.append(f"{name}: {why}")

    # secrets
    for name in ("PREPZY_AUTH_SECRET", "PROFILE_SECRET"):
        v = get(name)
        if not v:
            need(name, "not set")
        elif (reason := weak_secret(v)):
            need(name, reason)
    if get("PREPZY_AUTH_SECRET") and get("PREPZY_AUTH_SECRET") == get("PROFILE_SECRET"):
        need("PROFILE_SECRET", "must differ from PREPZY_AUTH_SECRET")

    # question bank source
    src = (get("PREPZY_BANK_SOURCE") or "files").lower()
    if src not in ("files", "db"):
        need("PREPZY_BANK_SOURCE", "must be `files` or `db`")
    elif src == "db":
        if not get("PREPZY_BANK_DB_URL"):
            need("PREPZY_BANK_DB_URL", "not set but PREPZY_BANK_SOURCE=db")
        if _truthy(get("PREPZY_BANK_ALLOW_MISMATCH")):
            warnings.append("PREPZY_BANK_ALLOW_MISMATCH=1: the app starts even if the database bank differs from the expected one")

    # database
    url = get("DATABASE_URL")
    if not url:
        if not _truthy(get("PREPZY_ALLOW_SQLITE_IN_PRODUCTION")):
            need("DATABASE_URL", "not set; production needs PostgreSQL (a SQLite file on a container disk is "
                 "lost at redeploy). Single-node escape hatch: PREPZY_ALLOW_SQLITE_IN_PRODUCTION=1")
    elif not url.startswith(("postgresql://", "postgres://")):
        if not (url.startswith("sqlite:///") and _truthy(get("PREPZY_ALLOW_SQLITE_IN_PRODUCTION"))):
            need("DATABASE_URL", "must start with postgresql://")
    else:
        parts = urlsplit(url)
        ssl = (parse_qs(parts.query).get("sslmode") or [""])[0]
        if ssl not in {"require", "verify-ca", "verify-full"} and not local:
            need("DATABASE_URL", "add ?sslmode=require (or verify-full with the RDS CA bundle)")
        if not parts.password:
            warnings.append("DATABASE_URL: no password in the URL (fine with IAM or trust auth, otherwise a mistake)")
    if get("PREPZY_AUTO_MIGRATE") == "0":
        warnings.append("PREPZY_AUTO_MIGRATE=0: run `python -m prepzy_check.migrate up` before each release")

    # addresses
    public = get("PREPZY_PUBLIC_URL")
    host = urlsplit(public).hostname or ""
    if (not public.startswith("https://") or host in {"localhost", "127.0.0.1", ""}) and not (
            local and public.startswith("http://")):
        need("PREPZY_PUBLIC_URL", "must be the public https origin (e-mailed links and payment redirects use it)")
    site = get("PREPZY_SITE_URL")
    if site and not site.startswith("https://"):
        need("PREPZY_SITE_URL", "must be https when set")

    # mail
    if not get("PREPZY_SMTP_HOST"):
        need("PREPZY_SMTP_HOST", "not set: verified sign-up, password reset and guardian consent all send mail")
    sender = get("PREPZY_MAIL_FROM")
    if not sender or ("localhost" in sender and not local):
        need("PREPZY_MAIL_FROM", "set a verified sender such as 'Prepzy <no-reply@your-domain>'")
    tls = (get("PREPZY_SMTP_TLS") or ("ssl" if _truthy(get("PREPZY_SMTP_SSL")) else "starttls")).lower()
    if tls not in {"starttls", "ssl", "none"}:
        need("PREPZY_SMTP_TLS", "must be starttls, ssl or none")
    elif tls == "none" and not local:
        need("PREPZY_SMTP_TLS", "`none` sends credentials and links in the clear; use starttls (587) or ssl (465)")
    if get("PREPZY_SMTP_HOST") and not get("PREPZY_SMTP_USER"):
        warnings.append("PREPZY_SMTP_USER not set: fine only for a relay that authenticates by network")
    if get("PREPZY_SMTP_PORT") not in {"", "587", "465", "2587", "25"}:
        warnings.append("PREPZY_SMTP_PORT is unusual")
    if get("PREPZY_SMTP_PORT") == "25":
        warnings.append("PREPZY_SMTP_PORT=25 is often blocked by cloud providers; use 587")

    # edge
    if "PREPZY_TRUSTED_PROXIES" not in env or not get("PREPZY_TRUSTED_PROXIES"):
        need("PREPZY_TRUSTED_PROXIES", "decide explicitly: the load balancer's CIDR, or `none`. Behind a proxy "
             "an unset value makes all students share one IP in the rate limits")
    else:
        from prepzy_check.security import parse_proxies
        try:
            parse_proxies(get("PREPZY_TRUSTED_PROXIES"))
        except ValueError as exc:
            need("PREPZY_TRUSTED_PROXIES", str(exc))

    # observability
    token = get("PREPZY_METRICS_TOKEN")
    if not token:
        warnings.append("PREPZY_METRICS_TOKEN not set: /metrics is disabled (404)")
    elif len(token) < 24 or (token == get("PREPZY_AUTH_SECRET")):
        need("PREPZY_METRICS_TOKEN", "24+ characters and not the same as another secret")

    # optional integrations must be complete or absent
    def group(names: tuple[str, ...], label: str) -> None:
        present = [n for n in names if get(n)]
        if present and len(present) != len(names):
            need(label, "incomplete: also set " + ", ".join(n for n in names if not get(n)))

    group(("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET"), "Razorpay")
    group(("STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET"), "Stripe")
    group(("PREPZY_GOOGLE_CLIENT_ID", "PREPZY_GOOGLE_CLIENT_SECRET"), "Google sign-in")
    apple = ("PREPZY_APPLE_CLIENT_ID", "PREPZY_APPLE_TEAM_ID", "PREPZY_APPLE_KEY_ID", "PREPZY_APPLE_PRIVATE_KEY")
    group(apple, "Apple sign-in")
    group(("PREPZY_MATHPIX_APP_ID", "PREPZY_MATHPIX_APP_KEY"), "Mathpix")
    group(("AISENSY_API_KEY", "AISENSY_CAMPAIGN_NAME"), "AiSensy WhatsApp verification")
    if get("AISENSY_API_KEY") and PLACEHOLDER.search(get("AISENSY_API_KEY")):
        need("AISENSY_API_KEY", "looks like a placeholder; paste the key from the AiSensy dashboard")
    if get("AISENSY_URL") and not get("AISENSY_URL").lower().startswith("https://"):
        need("AISENSY_URL", "must start with https:// (the API key is sent in the request)")
    if _truthy(get("PREPZY_REQUIRE_PHONE_VERIFY")) and not (get("AISENSY_API_KEY") and get("AISENSY_CAMPAIGN_NAME")):
        need("PREPZY_REQUIRE_PHONE_VERIFY", "set AISENSY_API_KEY and AISENSY_CAMPAIGN_NAME too, or no student "
             "could ever verify and the AI features would stay off for everyone")
    llm = get("PREPZY_LLM").lower()
    if llm:
        if llm not in {"anthropic", "openai"}:
            need("PREPZY_LLM", "must be anthropic or openai")
        else:
            if not get("PREPZY_LLM_MODEL"):
                need("PREPZY_LLM_MODEL", "pin a model name when PREPZY_LLM is set")
            key = "ANTHROPIC_API_KEY" if llm == "anthropic" else "OPENAI_API_KEY"
            if not get(key):
                need(key, f"required when PREPZY_LLM={llm}")
    # AI cost control: pinned and priced model, valid budgets, caps and alert threshold (ai_cost.py)
    from prepzy_check import ai_cost
    cost_errors, cost_warnings = ai_cost.config_problems(env)
    errors.extend(cost_errors)
    from prepzy_check import ai_routing                 # v0.19 CMS model catalog extension
    errors.extend(ai_routing.config_problems(env))
    warnings.extend(cost_warnings)
    if not (get("RAZORPAY_KEY_ID") or get("STRIPE_SECRET_KEY")):
        warnings.append("no payment provider configured: paid passes cannot be sold")
    if get("PREPZY_SIGNUP_MODE") == "instant":
        warnings.append("PREPZY_SIGNUP_MODE=instant: accounts are created without e-mail verification")
    return errors, warnings


def enforce_production(env=None) -> None:
    """Raise ConfigError listing every problem when PREPZY_ENV=production; no-op otherwise."""
    env = env if env is not None else os.environ
    if (env.get("PREPZY_ENV") or "") != "production":
        return
    errors, _ = check(env)
    if errors:
        raise ConfigError("refusing to start in production mode:\n  - " + "\n  - ".join(errors) +
                          "\nSee .env.example and docs/42_DEPLOY_V016.md (python -m prepzy_check.config check).")


# ----------------------------------------------------------------------------- .env.example
def render_env_example() -> str:
    lines = [
        "# Prepzy Global: environment variables. Generated by `python -m prepzy_check.config example`;",
        "# do not edit by hand (tests/test_config.py compares this file with the generator).",
        "# Copy to .env for local use (docker compose reads it). Never commit a real .env.",
        "#",
        "# Legend:  [required in production] must be set when PREPZY_ENV=production, or start-up refuses.",
        "#          [secret] keep in AWS SSM Parameter Store / Secrets Manager, never in git or images.",
        "#          Empty values below are optional and unset.",
    ]
    group = None
    for v in VARS:
        if v.group != group:
            group = v.group
            lines += ["", "# " + "=" * 74, f"# {group}", "# " + "=" * 74]
        tags = [t for t, on in (("required in production", v.need == REQUIRED_PROD),
                                ("secret", v.secret), ("tests only", v.need == TESTS)) if on]
        head = f"# {v.name}" + (f"  [{', '.join(tags)}]" if tags else "")
        lines += ["", head]
        lines += ["# " + chunk for chunk in _wrap(v.purpose, 100)]
        lines.append("# default: " + (v.default or "(unset)"))
        shown = v.example
        lines.append(f"{v.name}={shown}" if shown or v.need == REQUIRED_PROD else f"# {v.name}=")
    return "\n".join(lines) + "\n"


def _wrap(text: str, width: int) -> list[str]:
    out, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > width:
            out.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return out + ([cur] if cur else [])


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    cmd = args[0] if args else "check"
    if cmd == "example":
        sys.stdout.write(render_env_example())
        return 0
    if cmd == "list":
        for v in VARS:
            print(f"{v.name:34} {v.need:24} {'secret' if v.secret else '':6} default={v.default or '-'}")
        return 0
    if cmd == "check":
        errors, warnings = check()
        for w in warnings:
            print("warning:", w)
        for e in errors:
            print("error:  ", e)
        print("ready for production" if not errors else f"{len(errors)} problem(s): not ready")
        return 1 if errors else 0
    print("usage: python -m prepzy_check.config [check|example|list]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
