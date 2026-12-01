# 47 · v0.18: AI cost control, analytics and admin screen, delayed payments, pulled items everywhere (10 Nov 2026)

> Historical record (v0.18, 10 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Built as four parallel branches (`h-ai-cost`, `h-billing-ops`, `h-trust`, `h-analytics`) merged into `v018`.

## 1. What shipped

| Area | Change | Where |
|---|---|---|
| AI cost: pinned model | `PREPZY_LLM_MODEL` must be a dated snapshot id (`-YYYYMMDD`, `-YYYY-MM-DD` or `@YYYYMMDD`, a past date, never `latest`). Production start-up also requires a price for it and valid budget, cap and price settings. | `ai_cost.py`, `config.py` |
| AI cost: metering | Every model call goes through one wrapper, `ai_cost.MeteredProvider` (assistant, ask about a question, tutor, checker, English scoring). It re-checks consent, refuses an unpriced model in production, reserves tokens before the call, then records provider, model, input and output tokens and a cost in micro-USD computed by code. Tokens a provider does not report are estimated (4 characters per token) and flagged `estimated`; they are never shown as metered. | `ai_cost.py`, migration 0007 |
| AI cost: budgets | Daily and monthly token budgets per plan (free 40k / 300k, paid 300k / 3M), claimed in one transaction before the call. Over budget, each feature falls back to its code-built answer; the tutor refunds its unit. `/v1/assistant/status` returns a `budget` block. | `ai_cost.py`, `assistant.py`, `app_routes.py` |
| AI cost: global caps | Daily (USD 25) and monthly (USD 500) caps. One alert at 80% and one at 100% per period (email to `PREPZY_ALERT_EMAIL` and a log line), de-duplicated in `ai_cost_alerts`. At 100% every feature falls back to code (fail closed). Totals live in `ai_spend`, which has no student column, so erasure cannot lower the month's spend. | `ai_cost.py` |
| AI cost: report | `/v1/admin/ai-cost` (admin token): tokens, calls, cost per feature and per model for today, this month and the last 30 days; cap status; p50/p90/p99 cost per active student (hidden under 5 students). No student identifiers. | `ai_cost.py` |
| Payments | Stripe: `checkout.session.completed` grants only when `payment_status` is `paid`; `unpaid` marks the checkout `pending`. `async_payment_succeeded` grants exactly once in either order; `async_payment_failed` marks `failed` and sends one in-app notice. Razorpay bug fixed: a `payment.captured` webhook without notes (tab closed before confirmation) is matched by order id, so the student is no longer charged without a pass. | `billing.py`, `notifications.py` |
| Daily jobs | `scheduler` service in `docker-compose.yml` runs `scripts/daily_jobs.py` (weekly memory report at 02:00 UTC by default; once per UTC day; retries; `--once` and `--list`). Run exactly one copy. | `scripts/daily_jobs.py` |
| Pulled items | Pulled items are no longer served anywhere new: IELTS Listening, Academic and GT Reading full tests and TOEFL Form A (left out and shown as "withdrawn, not scored"; the raw score is out of the remaining items, labelled as a shortened form, no band); review-time twins (none for a pulled item; a template with a pulled twin is skipped); legacy `/v1/next-question`; `/v1/plan`; `/v1/twin`; the question browser; concept card examples; objective English scoring. An item pulled during a test before its section is submitted is voided (not scored, not used for routing, no key shown). | `mocks.py`, `practice.py`, `learning.py`, `api.py`, `reports.py` docstring |
| Analytics | Server-side events from a fixed allow-list (signup, answer_checked, misconception_shown, fix_drill_started/completed, plan_set, plan_day_done, checkout_started, purchase), plus `POST /v1/events` for onboarding_step and weekly_report_seen. Small enum or integer properties only, no IP, user agent, URL, question ids or third-party scripts. Stored under an HMAC pseudonym; **adults only**. | `analytics.py`, `analytics_routes.py`, migration 0008 |
| Metrics | `/v1/admin/metrics` (admin token): activation in 24 h and 7 days, checks per active student per week, plan adherence, week-1 and week-4 retention by sign-up cohort, minutes to first misconception, conversion, and the aggregate north star. Every rate has its n and a Wilson 95% interval; cells under 5 students are hidden. | `analytics.py` |
| Admin screen | `/admin`: token kept in sessionStorage only; tabs for Metrics, Reports triage (queue, resolve, audit) and AI cost. No-index, no-store, strict CSP, keyboard and screen reader, light and dark, 390 px and 1280 px without overflow. | `web/admin.html`, `web_routes.py` |

Data protection: `llm_usage` (new columns) and `analytics_events` are in erasure (analytics by recomputing the
pseudonym), the export and retention (`llm_usage` 90 days, analytics 13 months, unpaid, pending and failed
checkouts 30 days); `ai_spend` and `ai_cost_alerts` hold no student id. New routes (`/v1/admin/ai-cost`,
`/v1/admin/metrics`, `/v1/events`, `/admin`) are classified in `tests/test_guardian_gates.py`.

## 2. Evidence

Full suite: **1260 passed, 11 skipped** (Postgres-only tests skip without a server). New tests: `test_v18_ai_cost.py` (22), `test_v18_billing_async.py` (17),
`test_v18_daily_jobs.py` (11), `test_v18_pulled_items.py` (15), `test_v18_analytics.py` (15). Release gate
`tools benchmark --per-template 150`: **36/36 rows PASS** (reports/v018.md). Content audit: **0 errors** in all 13 cartridges.
Billing was checked with signed fixture payloads only, not a provider sandbox.

## 3. Decisions taken without asking (change any of these)

1. Budget and cap defaults above; the token budget covers all AI features together, and the existing daily message allowance still applies on top.
2. Built-in prices for nine Anthropic and OpenAI snapshots are list prices **[CONFIRM against vendor pages before launch]**; `PREPZY_LLM_PRICES` overrides them.
3. `llm_usage` rows are deleted after 90 days (previously never purged).
4. A model reply that ask-question discards (it contradicted the key) is still recorded as a cost.
5. Stripe `no_payment_required` sessions are never granted (every session we create has a fixed non-zero price).
6. Fixed forms with a pulled item become shortened forms with no band, rather than substituting an unvalidated alternate.
7. Analytics records adults only, including when a guardian has consented (that consent covers AI features, not analytics). There is no student opt-out yet.
8. Events are included in the student's data export (pseudonymous data is still personal data).

## 4. Gaps and known limits

- **Owner accounts still needed:** deploy (docs/42), live SMTP, Stripe and Razorpay sandbox run of docs/42 section 6a, Razorpay capture set to automatic.
- **AI cost:** typed and photo checks have no code-built answer, so when refused they return 503 with the unit refunded. Calls with no signed-in student count toward the caps but do not reserve first (small race near the cap). The `tools benchmark` CLI and the legacy `doubt_solver_app` are not metered. The Anthropic provider adds "Return one JSON object only." to chat prompts too (existing bug). `web/app.html` does not yet show `budget.paused` or remaining tokens.
- **Pulled items:** the photo and typed checker still grade a student-supplied question that matches a pulled item. `app.html` does not yet read `withdrawn`, `withdrawn_note` or `shortened`; a voided mock item still shows "Wrong" or "Not answered" in review.
- **Analytics:** mock answers are not counted as checks; metrics load the whole events table (fine at current volume); thresholds for plan days, adherence and retention are constants in `analytics.py`.
- **Scheduler:** remembers runs in memory, so two copies would each send the weekly email.
- Migrations 0007 and 0008 were not run against a PostgreSQL server here.
- Not done this session: onboarding funnel under 4 minutes, human review sample (C13), score calibration, graphing calculator, SAT R&W charts, ACT geometry, second IELTS GT form, memory next layer, legal text merge, performance and store wrappers.
