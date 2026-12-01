# 09 · Limitations and data rules

Status: current for v0.19.1. This page lists what the product does not do, or has not proven, today. Each item
names where the limit lives in the code or the evidence. The release status and the open review findings are in
[52](52_V019_RELEASE.md); the legal and compliance open items are in
[compliance/OPEN_ITEMS.md](compliance/OPEN_ITEMS.md).

## 1. Accuracy and evidence

1. **The benchmark is synthetic.** The release gate (`python -m prepzy_check.tools benchmark --per-template 150`,
   `reports/v022_round3_benchmark.md`, 17 Nov 2026: 11 of 20 in-scope slices pass; 9 fail on abstention; the
   full table, with ACT and LSAT, is 27 of 36) uses template-generated questions with typed working. It measures
   the checking, not the reading. Real photographed handwriting and real exam wording have not been
   benchmarked; `calibration_fingerprint` in `release_record.json` stays null until a real-script study exists.
2. **The benchmark covers the code-checked maths sections only** (SAT Math, ACT Math, GRE Quant, GMAT Quant
   and Data Sufficiency, and the formal-logic items). Verbal, reading, listening and data-interpretation items
   are graded against stored keys that passed the validators and the content audit; they have no accuracy
   bound of their own.
3. **Finding the exact wrong step is weaker than the correct or incorrect verdict.** When the working is true
   arithmetic on the wrong approach, nothing proves where it went off; the checker says "take another look" or
   gives no location. Trap locations are worded "take another look" by default
   (`Policy.release_trap_location` is off).
4. **Thresholds are defaults, not measured values**: the photo read-confirmation threshold (0.70,
   `engine/config.py`) and the question match threshold (0.6, `checker.Policy`).
5. **Human review of content has not been run.** The CMS has the workflow and the preset for the 20% sample
   of helper-written items (docs/48 section 5); no reviewer has worked a batch yet.

## 2. Scores

1. **No official scores, and no prediction of one.** Full-length tests give practice estimates with a range,
   not calibrated against official score reports. IELTS shows a raw score out of 40 and no band; IELTS and
   TOEFL have no target score in goals (docs/49 section 1).
2. **Essays and speaking are not scored.** AI English scoring abstains unless a calibration registry is
   supplied (`PREPZY_ENGLISH_CALIBRATION_FILE`); none ships. Speaking practice runs on the device and audio
   never reaches the server. Listening audio is browser speech, not studio recordings; server speech (TTS, STT)
   is not enabled (docs/48 section 9).

## 3. Product coverage

1. **Step-by-step checking** exists for SAT Math, ACT Math, GRE Quant and GMAT Quant. All other sections are
   practice with stored keys and a named trap for each wrong option.
2. **Fix drills ("twins")** exist only for templated skills, that is, the quantitative sections.
3. **Talk it through** is available for SAT, ACT, GRE and GMAT; LSAT, IELTS and TOEFL offer "Ask Prepzy about
   this question". The external doubt-solver service is not wired (docs/07).
4. **Chat replies** are produced in one model call and then streamed to the screen; tokens are not streamed
   from the provider.
5. **CMS**: twins (`twin-*`) cannot be edited; editing a template-generated item does not change its
   generator; the 429 lockout, rebase and reassign screens have API tests but no browser test.

## 4. Operations

1. **Nothing has run outside the build machine.** The GitHub workflows have never executed on GitHub; the
   Docker build, the compose stack and the ECS deployment steps have not been run (docs/51 section 10,
   docs/42).
2. **Payments** are verified with signed fixture payloads only. No Stripe or Razorpay sandbox or live account
   has been used (docs/42 section 6a has the checklist).
3. **PostgreSQL**: migrations, schema parity, the regression journey and the mock concurrency test pass on
   PostgreSQL 16; the complete suite has not been run on PostgreSQL on the final tree. CI is set up to do so.
4. **One database connection per process**, with write transactions serialised across instances; rate limits
   and metrics are per process (one uvicorn worker per container). No load test exists.
5. **No automated backup and restore drill** (`tests/regression/SCENARIOS.md`, gaps G5 and G6).
6. **Built-in model prices** are list prices recorded for this release and must be confirmed against the
   vendors' price pages before launch (`ai_cost.DEFAULT_PRICES`, `PREPZY_LLM_PRICES`).
7. **The white-label API** keeps tenants in a file and its rate limits and class counts in memory (docs/12).

## 5. Legal

The privacy policy, terms, refund policy and guardian-consent page on the site are drafts awaiting legal
review. Every `[CONFIRM]` and `[COUNSEL]` item is listed in `docs/compliance/OPEN_ITEMS.md`.

## 6. Student data rules

Students include minors.

- **Consent.** Under 13: features that send work to an outside AI service are never available. 13 to 17: they
  need a guardian's approval by e-mailed link, which the guardian can revoke. Every route that can call a model
  is consent-gated and the gate is re-checked at the model wrapper (`consent.py`, `guardian.py`, `ai_cost.py`,
  `tests/test_guardian_gates.py`).
- **Photos** are not stored. Text read from a photo is readable for 15 minutes and deleted within 20
  (`retention.py`).
- **Rights.** A student can download their data (`GET /v1/me/export`) and erase their account
  (`POST /v1/me/erase`). Every student-keyed table must be in `erasure.py`, the export, `retention.py`, a
  migration and the guardian-gate test; the tests fail otherwise.
- **Retention** periods are defined once, in `retention.py`, and enforced by a purge that runs inside every
  app process; `/readyz` fails if it stops.
- **Logs and URLs** carry no personal data, tokens or working text (`tests/test_log_privacy.py`).
- **Analytics** are first-party, allow-listed events under an HMAC pseudonym, adults only, kept 13 months.
- **Staff tooling.** No CMS table or response holds a student identifier; report notes are shown as plain text
  without the reporter.
- **Model vendors.** Photos and working of consenting students go to the configured provider (Anthropic or
  OpenAI). Use vendor terms with no retention and no training on the data.
