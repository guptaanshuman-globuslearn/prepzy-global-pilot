# Funnel events, conversion prompts and the demo hand-off (Round 5, A5 and A6)

Contract: `docs/61_ROUND5_CONTRACT.md` sections C2 and C3 and the owner's additional instructions 6 and 7. Code:
`src/prepzy_check/funnel_events.py`, `upgrade.py`, `demo_attempt.py`, `tutor_trial.py`, `commercial_routes.py`; migration
`0027_funnel_commercial.sql`; tests `tests/test_v25_funnel_trial.py`. The tutor trial has its own evaluation in
`docs/64_TUTOR_TRIAL.md`.

## 1. Funnel events (A6)

Ten allow-listed events, snake_case, small enums only, no free text, no URL, no IP, no user agent:
`demo_start`, `demo_complete`, `signup`, `baseline_done`, `first_check`, `first_repair_success`, `transfer_success`,
`day7_return`, `upgrade_view`, `paid`. Each row is `{event, at, subject, anon_id, exam, props}`; `subject` is the keyed
hash of the account id (the same pseudonym as `analytics_events`), `anon_id` is an optional 16 to 32 character hex id made by
the browser and accepted only on a signed-in request, `exam` is one of the open exams.

Privacy rules (the pre-sign-up demo's own rules are in `docs/63_DEMO_PRIVACY.md`, written by the marketing helper):

- **Consent first, adults only.** The same rule as `analytics.py` (conservative birth-year rule; unknown age, under 13 and
  every possible minor are never counted, a guardian's approval does not switch analytics on). Nothing is collected before
  sign-up: there is no anonymous endpoint. The demo's steps reach the server only through
  `POST /v1/onboarding/demo-attempt` after sign-up and consent.
- **No free text.** Every property is an enum; an unknown event, property or value is refused (422), never stored.
- **Data rights.** `funnel_events` and `funnel_outcomes` are in `erasure.PSEUDONYMOUS` (deleted by recomputing the key,
  exported without the row id) and in `retention.py` (396 days). `demo_attempts` and `upgrade_prompts` are keyed on the
  student: `erasure.COVERAGE`, the export, `retention.py` (90 and 400 days) and `tests/test_guardian_gates.py` (route
  classification) all name them.
- **Outcomes are not clicks.** `first_repair_success` (the first independent correct fresh twin, or the first repaired
  line) and `transfer_success` (an independent correct transfer answer) are derived from `learning_events` by
  `Funnel.sync` into the separate table `funnel_outcomes` (one row per subject and outcome, with the ledger event id). They
  cannot be recorded as events and the client cannot send them. `first_check` and `day7_return` are derived the same way
  (day 7 means first learning activity between day 7 and day 14 after sign-up). `signup` and `paid` are written where they
  happen (sign-up routes, `Billing.on_paid`). `baseline_done` is written by the onboarding baseline (the journey code calls
  `router.funnel.safe(student, "baseline_done", {"questions": n})` when the one baseline finishes). `upgrade_view` is written
  by the decision and prompt routes.
- **Reporting.** `GET /v1/admin/funnel` (admin token): distinct subjects per step over a window, each step against the one
  before with a Wilson interval, cells under 5 students suppressed.

## 2. Conversion (A5)

- **No hard paywall before the first full loop.** Practice, checks and the mistake-fixing loop never stop for a prompt. A
  prompt needs the first mistake fixed (ledger), a free plan, a student the AI/consent rules clear, and a region where
  payment can be taken.
- **Value moments only**, a fixed pattern: `pattern` (a mistake confirmed on two items or a proven step, not yet mastered)
  and `due_review` (a spaced review is due). One prompt per moment, ever (`upgrade_prompts`, unique on student, trigger and
  reference).
- **No nags, server-side.** CMS settings `upgrade.prompt_min_days` (7; doubled after a dismissal),
  `upgrade.prompt_max_total` (5 per student) and `upgrade.prompts_enabled`. The client asks `POST /v1/upgrade/prompt`; the
  server decides and records. `POST /v1/upgrade/prompt/dismiss` records a dismissal.
- **Flags and region.** The decision and prompt read the live free and paid limits (`Billing.plan_limits`), the feature
  flags and the account's country: INR with Razorpay for India, USD with Stripe elsewhere, and "payment is not open for
  your region yet" (no prompt, nothing to buy) when the provider keys are missing.
- **Pay once, no auto-renewal.** Every plan is one payment for its days (`billing.PLANS`, Stripe `mode=payment`); the
  decision says so on every plan.
- **The informed decision screen** (`GET /v1/upgrade/decision`): what is free, what is paid, what is not available yet,
  the plans in the student's currency, and the one-time tutor try only when its switch is on and the student is eligible.
  It never advertises Checker V2, Transcription V2 (handwriting reading and repair), a photo-check allowance or full mock
  exams: where such a feature is off or not generally available it is listed under "not available yet"; where it is on it is
  not mentioned (a test enforces both, and that the paid list has no such words). The tutor is a paid feature only when it
  is configured, otherwise it is listed as not available yet.

## 3. The demo hand-off (contract C2)

`POST /v1/onboarding/demo-attempt` takes `{sample_id, exam, ran_at, outcome, first_wrong_line, misconception_id}` (and an
optional `anon_id`), validates every field (patterns, enums, bounded integers, the sample id against
`web/site/demo_pack.json` when the pack is built, `first_wrong_line` given exactly when an error was found), requires the
account to be cleared by the AI-processing consent rules and to have accepted the current Terms and Privacy versions
(403 `consent_required` otherwise, so the browser keeps the result), and stores one row in `demo_attempts` with
`source='demo'`, idempotent on (account, sample). It is written to its own table and never to `attempts` or
`learning_events`, so it cannot count as mastery evidence or appear as the student's own working; the reply says
`counts_as_evidence: false`. It records `demo_start` and `demo_complete` for a counted adult.

## 3b. CMS: funnel and commercial controls

`GET /v1/cms/commercial` shows the upgrade-prompt and tutor-trial settings, the funnel counts (aggregates, cells under 5
suppressed) and pending requests. Those settings are marked `two_person` in the registry (`cms_settings.py`): a direct
`PUT /v1/cms/settings` is refused. `POST /v1/cms/commercial/changes` files a request (kind `commercial_setting`, validated
against the registry bounds) in the existing change queue; a different human approves it at
`POST /v1/cms/changes/{id}/decide`, then it is applied and audited. No change to `web/cms.html`.

Baseline of today's funnel (counts only, `scripts/funnel_baseline.py`, `reports/round5/funnel_baseline.json`): the
development database holds 0 accounts, so every count is 0. There is no real cohort to baseline yet.

## 4. Not done here, and for the owner

- The app screens: the prompt placement, the decision screen and the trial card are driven by these routes. `viewPlans`
  and the trial entry point in `web/app.html` use them; the onboarding "Free or a pass" step belongs to the journey helper,
  which should call `GET /v1/upgrade/decision` instead of `/v1/plans` (that route still lists `billing.PLANS` feature
  strings, including "30 photo checks a day" and "Full timed sections", which the marketing generator filters or rewrites).
- `docs/33_MARKETING_COPY.md` and `web/index.html` still describe the pass with "Full timed sections"; the marketing helper
  owns that text.
- The numbers: no real cohort exists, so no conversion figure is claimed anywhere.
