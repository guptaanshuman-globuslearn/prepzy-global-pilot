> Historical record (v0.13 to v0.16, 10 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

> **v0.16 update (10 Nov 2026):** read CHANGELOG 0.16 and docs/39–43 first. Remaining gaps: real-photo
> benchmark (Mathpix), score calibration with official scores, vendor TTS/ASR for studio-quality
> audio, essay calibration, real-browser QA of the IELTS/TOEFL players, docs/42 deploy review,
> legal review of web/legal drafts, then deploy (docs/42) and store wrappers (docs/34).

# Prepzy Global — Handoff (updated to v0.15.0-rc1, 9 Nov 2026)

> **v0.15 update (start here):** read docs/38_V015_VISION_RELEASE_AND_ROADMAP.md: the rewritten
> vision, what v0.15 delivers, the AI responsibility map and ranked gaps. New modules:
> `mocks.py` (FULL_EXAMS, server-held breaks, question sets), `charts.py`, `data_insights.py`,
> `act_science.py`, `lsat_v15.py`, `act_english_v15.py`, `act_reading_v15.py`, `content_v15.py`
> (`tools build-v15`), `intelligence.py` (skill graph, goals, planner, progress), `assistant.py`
> (Ask Prepzy chat), `writing.py`, `verification.py`, `plugins.MathpixReader`.
> New env: `PREPZY_SIGNUP_MODE` (verify|instant; verify by default in production),
> `PREPZY_MATHPIX_APP_ID`/`PREPZY_MATHPIX_APP_KEY`. Deploy needs SMTP (`PREPZY_SMTP_HOST`) for
> verify-first sign-up. The v0.13/v0.14 notes below are history.

> **v0.14 update:** all 723 tests pass; release gate 32/32; the v0.13 "known failing tests" and
> root-sums items below are DONE. Start with docs/37_360_REVIEW_AND_ROADMAP.md (current status,
> PMF, which AI does what, roadmap), then docs/31–36. Content authoring for any LLM: content/INGESTION_SPEC.md.


## Vision
Prepzy Global is the international spin-off of Prepzy Check for SAT, ACT, GRE, GMAT, LSAT, IELTS and TOEFL.
**A student photographs their working. We find the first wrong step, we never call a correct step wrong,
and then they beat that exact mistake on a fresh, verified question until it is mastered.**
Principles: code decides every verdict and answer key; fail closed ("take another look" rather than guess);
publish error rates with confidence bounds; original content only; minors protected by default.
Revenue lines: D2C student app (freemium, metered checks) and a white-label Verified Step-Check API for coaching institutes.

## Where the product stands
| Area | Status at v0.13 |
|---|---|
| Maths checker (SAT/ACT/GRE/GMAT) | Working. Benchmark at 150/template: **31 of 32 gate rows pass**, 0 wrong verdicts, 0 false alarms, 100% localisation (docs/27, reports/v013). |
| Off-bank questions (not in our bank) | 14 new code-verified extractors (ratio, remainder, QC, median, successive %, circle, trig, functions, slope, inequality, factors, LSAT logic, roots). |
| Learning loop | Mistake → diagnosis → twin drills → spaced review → transfer → mastery (docs/25). |
| English/verbal | SAT R&W 162, GRE Verbal 81, GMAT Verbal 60, ACT 60, IELTS 12, TOEFL 54 items; every item has named traps; reading items cite passage evidence with labelled distractor flaws (docs/28). Three non-repeating SAT and GRE mocks. |
| LSAT | 400 truth-table-proven conditional-reasoning items, 8 templates, 48 shapes, 14 misconceptions (docs/30). No Reading Comprehension yet. |
| Public data | GSM8K imported; AQuA-RAT behind a review CLI (7 code-verified, 1 wrong key found, 492 need humans). |
| Launch readiness | Retention purge, data export/erasure, token refresh/revocation, login rate limits, refund/dispute webhooks, guardian-consent gate on every model-calling route (docs/29). |
| Tests | ~450 automated tests. |

## State of the code (read before continuing)
* All work is in this folder. A merge commit integrated four parallel tracks. **3 tests are known to fail**
  in `tests/test_offbank_shapes.py` because the LSAT generator was rewritten after the off-bank LSAT
  extractor was written against the old one (see "Engineering next steps" 1).
* Sum-of-roots extractor exists but is OFF by default (`RuleExtractor(root_sums=False)`); turning it on makes
  the last gate row green but requires updating `tests/test_v2.py::test_offbank_abstains_on_sum_of_solutions`
  to expect the code-computed key. Decision taken: turn it on, after look-alike checks.
* Nothing has been tested with real student photos, real devices, or real payment sandboxes.

## Engineering next steps (need a developer with Python — Suneesh/Puneet)
1. Fix the 3 failing LSAT off-bank tests: port the "is not not" negation fix into the new `logic.py`, re-target
   the 300-distinct test at the new templates, extend the logic extractor to the new shapes.
2. Turn `root_sums` on and update the test; run `tools generate --per-template 50 --seed 7`; content-audit;
   benchmark `--per-template 150`; expect 32/32.
3. `web/app.html` does not render the new `notes` and `reading_text` stimulus types (English).
4. Code never sets `guardian_consent_at`: build the guardian consent flow (email/OTP to parent).
5. Password reset flow; sign-up email enumeration; run uvicorn with `--proxy-headers`.
6. Confirm Stripe/Razorpay refund/dispute event names in sandbox.
7. Real-photo benchmark on consented, labelled phone photos (harness ready: docs/22).
8. Bump version to 0.13.0-rc1, CHANGELOG entry, regenerate `release_record.json`.

## Tasks suited to a web-only assistant (no code execution)
Give it the named files as attachments/pasted text. Ask for outputs as text/JSONL we can paste in.
1. **Content review (highest value):** review English items from `cartridges/sat_rw/generated/*.jsonl` and
   `cartridges/gre_verbal/generated/*.jsonl` in batches of 20: for each, is exactly one answer defensible?
   Is each distractor's labelled flaw correct? Is any item too easy (answerable by word-matching)? Return a table.
2. **New original content:** write SAT passages of 80–150 words (current ones are ~40 words), GMAT Critical
   Reasoning arguments, LSAT Reading Comprehension passages, IELTS/TOEFL reading sets — in the exact JSONL
   schema of an existing item (paste one as the example). Developers then validate with the content audit.
3. **AQuA-RAT human review:** paste rows from `cartridges/gre_quant/review/aqua_rat.jsonl`; ask it to solve each
   independently and mark keep / reject / wrong key, with working.
4. **Policy and legal drafts:** retention schedule, privacy notice, guardian-consent wording for DPDP Act
   (India), COPPA (US), GDPR (EU/UK); refund policy. Inputs: docs/29 and SECURITY.md. Mark for lawyer review.
5. **Exam-fact verification:** check every "to be verified" statement in `content/english_blueprint.json`,
   docs/20 and docs/25 (section lengths, timings, question counts, LSAT format) against official sources.
6. **Go-to-market:** pricing pages, landing copy, competitor comparison refresh (docs/20), institute pitch
   for the white-label API, onboarding emails — all claims limited to what docs/27 actually proves.
7. **UX copy and flows:** review `web/app.html` screens (paste HTML) for wording, error states, mobile layout.

Rules to give it: never invent exam facts or accuracy claims; original content only, no paraphrased official
questions; every item must have exactly one defensible answer; flag uncertainty instead of guessing.

## Reading order
docs/27 (gate) → docs/28 (English) → docs/29 (launch) → docs/30 (LSAT) → docs/24, docs/25 → README.md.
