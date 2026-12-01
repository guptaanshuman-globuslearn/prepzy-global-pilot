# Developer handover: hosting Prepzy Global (19 Nov 2026)

> **Superseded for the closed pilot (30 Nov 2026):** follow `docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md` first; where they
> disagree, it wins. Progress and pending work: `docs/PILOT_PROGRESS.md`.

For the developers who will host the build. Everything here is read from the repository on 19 Nov 2026; the full runbook is
`docs/42_DEPLOY_V016.md` (first deploy, backups, observability, launch checklist, and the environment-variable reference in its section 10).
Nothing in this file has been rehearsed on a real host.

## 1. What you are hosting

One Python 3.12 image (`Dockerfile`) serves the student app (`/`), the marketing site (`/home` and the generated pages), the staff CMS (`/cms`)
and the operator page (`/admin`) from the same ASGI process (`uvicorn prepzy_check.api:app`, one worker per container; scale by adding
containers). PostgreSQL 16 is the production database (SQLite is for local runs and tests). Health: `/healthz`, readiness: `/readyz`.
`docker-compose.yml` shows the four services: `db`, `migrate` (runs `python -m prepzy_check.migrate up` once per release, before the app),
`app`, `scheduler` (`python scripts/daily_jobs.py --hour 2`: retention, monitors, daily reports; it must run in production).
TLS terminates at the load balancer. The dependency lock is hash-pinned (`requirements.lock`).

## 2. Configuration (names only; values come from the host's secret store, never from the repository)

Start from `.env.example`; every variable is documented in `docs/42` section 10 and in `src/prepzy_check/config.py`. The ones that matter first:
`PREPZY_ENV=production`, `PREPZY_AUTH_SECRET`, `PROFILE_SECRET` (two different random values), `DATABASE_URL`, `PREPZY_PUBLIC_URL`, `PREPZY_SITE_URL`,
`PREPZY_SMTP_HOST` and the SMTP credentials, `PREPZY_MAIL_FROM`, `PREPZY_TRUSTED_PROXIES`, `PREPZY_METRICS_TOKEN`, `PREPZY_ADMIN_TOKEN`,
`PREPZY_ALERT_EMAIL` (spend alerts today), the AI spend caps (`PREPZY_AI_DAILY_CAP_USD`, `PREPZY_AI_MONTHLY_CAP_USD`), and the provider keys:
`OPENAI_API_KEY`, `PREPZY_MATHPIX_APP_ID`, `PREPZY_MATHPIX_APP_KEY`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, the Stripe keys.
**Set provider keys only for the feature that is switched on.** `.env.example` still names an Anthropic model in `PREPZY_LLM_MODEL`; check the
current routing in `src/prepzy_check/ai_routing.py` and the CMS before relying on it.

## 3. Feature state at hand-over (all must stay as shown until the go-live steps say otherwise)

`checker_v2`, `transcription_v2` and the tutor trial are OFF (CMS feature flags, `flags.py`). The website chat is OFF. Open exams are SAT Math, GRE Quant
and GMAT Quant (`catalog.LIVE`); GMAT Data Insights, ACT, LSAT, IELTS, TOEFL and the English sections are coming soon and are refused by the server.
Set the flag first, then the deployment switch (`PREPZY_TRANSCRIPTION_V2=1`), never the reverse. Sequence and gates:
`docs/inputs/GO_LIVE_PACK_2026-11-19.md`, `docs/65a_TRANSCRIPTION_ROLLOUT_RUNBOOK.md`, `docs/64_TUTOR_TRIAL.md`, `docs/71_CHECKER_V2_ROUTING_DECISION.md`.

## 4. Before the first public user (owners left blank in docs/42 section 6)

1. Rotate any API key that was ever pasted into a chat, email or document. Keys live only in the secret store.
2. Run `scripts/regression.sh smoke` and `fast` against the deployed image (fast: about 5 minutes, 1,786 tests passed on 19 Nov; known: the level-audit sample test fails until the sample is re-drawn).
3. Payments: configure the Razorpay and Stripe webhooks (`docs/42` section 6a); a failed webhook must not grant access. Test a refund.
4. Backups and point-in-time recovery, and one tested restore (`docs/42` section 4). Erasure and retention jobs verified (`tests/test_erasure.py`, the scheduler).
5. Legal: the Terms and Privacy pages are drafts for counsel; a minor's AI processing needs that minor's own guardian approval (`tests/test_guardian_gates.py`). The product admin address is held in the host configuration, not in code.
6. Monitoring and alerts (`docs/42` section 3), a staging environment that mirrors production, and a rollback plan for the image and for the last migration.

## 5. What is not done (do not promise it to students)

Checker coverage on unseen questions is below the 95% target (91.9% on the tuned corpus); handwriting transcription has no real-student evidence; the question
bank has no independent human review and no diagrams for SAT geometry; there has been no penetration test or load test; there is no native mobile app
(a Google Play wrapper plan is in `docs/42` section 5). Native apps must not use Razorpay or Stripe for digital passes sold inside the app without checking
Apple's and Google's billing rules.
