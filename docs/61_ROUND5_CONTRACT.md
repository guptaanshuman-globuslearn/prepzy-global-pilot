# Round 5 contract: student journey (A) and marketing site (B)

Written before any helper starts (17 Nov 2026). Source: the owner's Round 5 brief merged with Round 4 sessions 4.5 and
4.8. It replaces them for the student journey, the marketing site and the app UX. Guardrails are unchanged: open sections
only (`catalog.LIVE`), no checker rewrite, no new mastery model, Checker V2 and Transcription V2 flags stay off, code
decides verdicts and the checker may abstain, no fabricated live-checker results, practice estimates are never official
scores, UI 360-1440 px, keyboard and screen reader, light and dark, reduced motion, one icon family. Marketing HTML is
generated: edit `scripts/build_site.py`, `src/prepzy_check/site_content.py` and the claims registry, never the output.

## File ownership (no overlaps)
- **Helper B (marketing and demo):** `scripts/build_site.py`, `src/prepzy_check/site_content.py`, the site claims
  registry, new `src/prepzy_check/demo_pack.py`, `web/site/**` assets, `tests/test_v25_demo_pack.py`,
  `tests/test_v25_site.py`, a standalone preview under `reports/round5/preview/`.
- **Helper A (student app):** `web/app.html` (search for the functions; do not re-read it whole), the onboarding,
  Today and My Learning routes, new `src/prepzy_check/journey.py`, `src/prepzy_check/funnel_events.py`, migrations,
  `tests/test_v25_journey.py`, `tests/test_v25_events.py`.
- **Shared, written by the lead only:** this contract. If a helper needs a contract change it reports it, not edits it.

## C1. Demo data pack (B writes, A reads)
Generated at build time by code from the bank, proven by code, no live model. File `web/site/demo_pack.json`, schema
version `demo-pack-1`:
```
{"schema": "demo-pack-1", "built_at": ISO8601, "engine": "<release engine version>",
 "samples": [{"sample_id": "sat-001", "exam": "sat_math|gre_quant|gmat_quant", "skill": str,
   "question": {"stem": str, "choices": {...}|null, "answer_format": str},
   "working": [{"n": 1, "text": str, "verdict": "valid|first_wrong|unchecked|cannot_prove"}],
   "first_wrong": {"line": int, "reason": str (one sentence), "misconception_id": str}|null,
   "outcome": "found_error|all_correct|cannot_prove",
   "twin": {"stem": str, "choices": {...}|null, "key_hash": str},
   "proof": {"checker_version": str, "rule_ids": [str], "bank_item_id": str}}]}
```
At least 3 samples per exam and at least one `cannot_prove` sample overall ("I can't prove this one"). Every
`first_wrong` and every `valid` verdict must be reproducible by running the real checker on the stored working; a
test rebuilds the pack and compares. Nothing in the pack is a model reply.

## C2. Demo handoff state (B writes to browser storage, A reads at sign-up)
`sessionStorage` and, if the visitor consents to continue, a first-party cookie-free `localStorage` key
`prepzy.demo.v1` = `{"sample_id", "exam", "ran_at", "outcome", "first_wrong_line", "misconception_id"}`. No free text,
no student identifiers. On sign-up the app posts it once to `POST /v1/onboarding/demo-attempt` (A builds the route; it
records one checked attempt flagged `source=demo`, idempotent on `sample_id`+account, never counted as independent
mastery evidence, never shown as the student's own working). Consent first: the post happens only after the signed-up
account has accepted the AI-processing consent rules; adults-only and allow-listed rules apply.

## C3. Funnel events (A builds; B emits demo events through the same client function)
About ten events, snake_case, no free text: `demo_start`, `demo_complete`, `signup`, `baseline_done`, `first_check`,
`first_repair_success`, `transfer_success`, `day7_return`, `upgrade_view`, `paid`. Each: `{event, at, account_id|null,
anon_id, exam, props: {small enums only}}`. Learning outcomes (`first_repair_success`, `transfer_success`) are stored in
a separate table from engagement events and are derived from the ledger, not from clicks. Allow-listed, consent first,
adults only; every new table goes into `erasure.py`, `retention.py`, the export, a migration and
`tests/test_guardian_gates.py`.

## C4. Motion and performance rules (both)
150-250 ms, transform and opacity only, no confetti, no sound by default, `prefers-reduced-motion` gets a static
equivalent, View Transitions API where supported with a plain fallback, no animation library, prerendered content,
Core Web Vitals no worse than today (measure before and after with the same method and report both).

## C5. Approval gate
Helper B delivers a clickable standalone preview and screenshots (360, 390, 430, 768, 1024, 1440 px, light and dark)
for the owner **before** touching the generator. Helper A delivers a route and file map, a duplicated-state list and a
list of changes that could touch the checker or ledger before coding. The owner approves the prototype [APPROVAL].
Claims: no testimonials; show "what Prepzy can't do yet"; pricing and exam coverage read the same flags the app uses.

## Additional instructions (owner, 17 Nov 2026, 17:56) - binding, they override anything above that conflicts
1. **Unify diagnostics without weakening measurement.** The existing five-question onboarding becomes the START of one
   continuous adaptive baseline, not a five-question assessment that claims to find all strengths and weaknesses. Show
   provisional insights after five questions only where evidence suffices, continue towards 12 questions in the same
   assessment, and remove the separate baseline prompt from Today and My Plan. Keep the existing 20-evidence-check
   threshold for practice estimates.
2. **Keep the first meaningful mistake-fixing experience.** The onboarding flow takes a student from a wrong answer through
   diagnosis and repair; do not lose that conversion moment when merging. The sequence must not become one long
   uninterrupted examination (break it into short stages with the repair moment inside it).
3. **Static pre-signup demo.** Curated, mathematically verified examples; no live checker, no LLM. Show the first incorrect
   step, why it is wrong, a correction and a fresh question, plus a clear signup CTA. Define privacy and tracking rules
   (a short doc section) BEFORE adding any pre-signup analytics.
4. **Today recommendation** states the recommended activity, why it matters, a realistic estimated duration and the
   evidence still pending; detail sits behind "See why".
5. **Priority skills are concise:** one evidence-based, student-friendly sentence per priority skill; never expose multiple
   internal metrics on the dashboard.
6. **One-time free tutor trial: evaluate, do not just build.** The tutor is paid-only. Cost the feature first (write the
   cost model from real token numbers), then, if justified, offer ONE complimentary tutor interaction after the first
   learning loop completes, protected by server-side eligibility, age/guardian consent, token limits, idempotency and the
   global spend controls. Do not change the free daily tutor allowance globally without written justification.
7. **Strict feature availability.** Never advertise Checker V2, Transcription V2, handwriting repair, photo-check
   allowances or full mocks as generally available while they are behind feature flags or subject to account
   eligibility; claims must read the same flags and pass the claims registry.
8. **Acceptance test (must exist as an e2e test):** a new student registers, chooses an exam, sets a goal, begins one
   adaptive baseline, gets an honest initial insight, completes a mistake-fixing loop, sees a personalised next action and
   makes an informed free-versus-paid decision without being asked to repeat a diagnostic.
Do not change checker correctness rules, learner mastery models or evidence integrity as part of this UI/UX work.
Helper split: r5a = items 1,2,4,5,8 (A1-A4); r5c = items 6 and the conversion, funnel-events and demo-attempt endpoint
work (A5, A6); r5b = items 3 and 7 on the marketing site. r5a and r5c both touch web/app.html: keep edits localised to
your own functions and merge main often.
