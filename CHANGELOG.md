# Changelog

## Unreleased: reviewer fixes and owner directives (19 Nov 2026)

- Flags: an automatic pause of Checker V2 or Transcription V2 now e-mails `PREPZY_ALERT_EMAIL` (alert only, never waits for a reply; a failed e-mail never undoes the pause). Tests: `tests/test_flag_alerts.py`.
- Student app: maths is typeset. `mx()` in `web/app.html` renders the bank's plain-text maths (x^2, 3^(2x), sqrt(), a_1, ≤ ≥ π) and the few LaTeX items as real superscripts, subscripts, roots and fractions in questions, choices and solutions. Escapes first (as safe as `esc`), leaves currency alone. 8,863 of 95,846 bank strings change; about a dozen deeply nested roots stay as text. Tests: `tests/test_maths_typesetting.py`.
- Bank integrity audit (`bank_integrity.py`, `reports/strict_5h_20261119/`): every item in SAT Math, GRE Quant and GMAT Quant is checked (ids, placeholders, unsafe markup, response type against choices and key, duplicate options, figure re-render, raw LaTeX after the page's own typesetting, exact duplicates) and tiered `recomputed` / `generation_verified` / `seed`. Items with an error are quarantined (`retired/quarantine.json`, honoured by the loader, source kept). It found real display defects in 300+ items (`\\textbf`, `\\(s\\)`, `\\approx`, `\\sin`, a literal `\\n`, `$J$` pairs); `mx()` now typesets them, so none needed quarantining. Items with identical wording (figure items) are never matched by text.
- Photo uploads from the student app are WebP (JPEG where the browser cannot encode WebP). The Check screen carries the handwriting and "confirmed means what you wrote, not that the maths is right" wording.
- SAT geometry and graphs: `cartridges/sat_math/generated/figures2026.jsonl` has 424 items with real figures (right triangles, trigonometry, circles and sectors, rectangle diagonals, parallel lines, triangle angles, slopes and intercepts, parabolas, systems, scatter plots, bar charts). `geofig.py` draws every figure from a spec with exact arithmetic, and `tests/test_sat_figure_items.py` recomputes each answer independently from the spec. Generator: `python -m prepzy_check.seed_gen_sat_figures` (byte-identical on rerun). Items that need a picture are kept out of the text-only Check browser (`api._needs_visual`).
- Marketing page: more vibrant on phone, tablet and laptop (gradient hero glow, gradient-edged demo card, a colour per exam, tinted bands, a bold closing call to action; contrast kept at AA, motion off for reduced motion). CSS only; no copy changed.
- Marketing copy in the CMS (first slice of docs/48 4.6c): `marketing_copy.py` holds one default per editable string (hero sentence, footer line, closing call to action, contact email). Pages carry `{{COPY:key}}` tokens and the contact email is replaced everywhere, so every page shows the same wording. Staff request a change (`marketing.edit`), a different person approves it in the change queue, rollback is a change too, and a claims guard refuses percentages, guarantees, rankings, "official" and score claims. Routes: `GET /v1/cms/marketing-copy`, `POST .../changes`, `POST .../rollback`. Tests: `tests/test_marketing_copy.py`.
- Flutter app (`mobile/prepzy_app/`): figures and typeset maths in Practice, in-app account deletion (`POST /v1/me/erase`), and fixes from two reviews (token-refresh races, offline refresh no longer ends the session, stale responses, secure-storage errors). Verified under a real Dart SDK for the logic and networking layers; the screens have never been compiled with Flutter.
- `seed_gen_gre.py`: exceptions are chained (`raise ... from exc`).
- `scripts/smoke.sh` signs up with `accept_terms: true` (the app requires it); smoke passes again.
- `tests/regression/test_reg_pulled_items.py`: the "large share pulled" precondition is a ratio of 20%, not 30% (the SAT bank grew to 2,370 items); the serving-path assertions now run.
- 31 safe lint fixes (unused imports and similar); a duplicated key block removed from `transcribe/pilot.py`'s summary (identical values). 52 lint findings remain, none a runtime bug.
- Known and not fixed: `tests/test_v24_level_sample.py` fails because the committed blind level sample was drawn from an earlier bank; it must be re-drawn deliberately (it may already have been sent for review).
- Owner decisions D31 to D36 recorded (admin contact, 95% held-out checker coverage, live without a human in the loop, transcription confirm-before-check, spend signed off) with the instruction `docs/inputs/PREPZY_AUTONOMOUS_LIVE_2026-11-19.md`. Checker V2, Transcription V2 and the tutor trial remain OFF in this build; the staged go-live is in `docs/inputs/GO_LIVE_PACK_2026-11-19.md`.

## Unreleased: tutor trial approval work (Round 7)
- Stuck-mode guard compares equations, not strings: a middle solution step is never shown early.
- Practice question pasted into the chat: key and full solution withheld by default (CMS `chat.pasted_question_policy`; owner decision D30).
- Tutor prompt: number rule so the answer guard stops replacing good replies; approval criteria, re-evaluation and switch-on runbook in docs/64. The trial stays OFF.

## 0.22.1-dev: SAT seed-based generation run (18 Nov 2026)
- 49 transformed SAT Math families from abstract seeds of free online sources are in `families/bank/sat_math.json`
  (27 hard, 22 medium; 11 drafted by `gpt-5.5-2026-04-23`, 38 by `gpt-6-luna`, resolved id logged as `gpt-6-luna`),
  confirmed by `gpt-5.4-2026-03-05`, 200-seed code verification and the near-copy gate (0 rejections). They supply 490
  items (0 easy; 290 hard, 200 medium) after `bank_gen --materialise`. Provenance: `families/bank/provenance_sat.json`.
- Four earlier accepted families (`g_xsat_s005_b2`, `s023_b3`, `s063_b3`, `s047_b2`) were removed: their generated
  misconceptions were never saved to the library, so they could not load. Their seeds can be re-run.
- New spend this session US$14.95 (ledger lines 601 onward in `reports/generation/spend_seed_sat.jsonl`).
- Merged `feature/content-review-hardening` (misconceptions.json by union, 492 entries). Doc item counts updated to 8,697
  served, 5,758 in the open sections.

## 0.22.1-dev: Checker v2 .16: cascade, more code proof, typed coverage 89.4% to 91.9% (18 Nov 2026; flag stays OFF, not advertised, no routing change)
- **Cascade** (`checker_v2.check_cascade`, `eval/checker/cascade.py`): cheap pair first (gpt-5.4 + mini), `gpt-5.5-2026-04-23` only when it abstains; same gates, no vote on answers.
  Typed: 91.9% coverage like the strong pair, 0 / 3,071 wrong verdicts, 0 / 1,465 false alarms, at US$0.0077 per check against US$0.0152 (cheap pair 83.5% at US$0.0056); mapping-only escalation US$0.0072.
- **Code proves more** (each with a must-refuse test): remainder period fixed, degree trig, `least_prime_factor`, counting bounds, prime and two-unknown search, arithmetic inside sentences (true only),
  statistics of the question's own list, trig lines and quotients of letters in a student's chain. D13's 95% is NOT met (91.9%); first-line precision 97.5%. Nothing loosened; "right answer with unread lines is correct" not built.
- **Fix on the live V1 path:** `OffBankResolver._verify` raised `TypeError` for a solved value with a free symbol; it now abstains (regression test). V1 rule-extracted keys were wrong for 13 of 22 questions in the baseline (not changed, reported).
- Spend US$7.67 of US$15 (ledger `spend_checker_r7chk.jsonl`). docs/59 section 4k.

## 0.22.1-dev: R7 steps 5 and 6: demo reveal, accessibility audit, handwriting note, page length (helper r7ux, 18 Nov 2026)
- **Demo card progressive reveal** (`web/assets/home.js`, `home.css`, `site_home.py`): result, then (if chosen) a fresh question or the worked steps,
  then the save panel, one at a time in one `#stage` area that keeps the height of the tallest panel (a measured floor per width, grown by script);
  the save-and-consent panel is not built until "Save this as my first attempt"; "Back to the result" and "Forget it" return to the result.
- **Fixed**: the `.cant` class collision that stripped the padding from the "can't pin down the line" card; anchors now land below the sticky header
  (`scroll-margin-top`; the 1440 nav overlap in the stitched capture was a stitching artefact for every section except `#try`, which was really
  hidden by 36 px and is fixed); the app's `.check` rows are 44 px.
- **Audit tests** (`tests/e2e/test_e2e_a11y_r7.py`, `audit_helpers.py`): WCAG AA contrast, 44 px targets, reduced motion; landing (also the open menu and
  after the demo runs) and student screens (home, check, practice, learning, plans, welcome, the no-line panel), light and dark, 360 and 390.
- **Viewport screenshots** (not stitched) at 360, 390, 430, 768, 1024, 1440 in `reports/round5/preview/viewport/` (`take_viewports.py`).
- **Handwriting note**: "Here it goes wrong." uses Patrick Hand (SIL OFL 1.1) subset to Latin, `assets/hand-note.woff2`, 10 KB, `font-display: swap`,
  same origin, licence served beside it. Throttled lab LCP on /home 652 to 1064 ms against 652 to 1476 ms before, CLS 0 both, transfer 34.6 KB to 47.0 KB
  (the font is 10 KB; the rest is the new demo and How-we-verify code). docs/50's "no web font on the marketing site" rule is relaxed for this one file.
- **Funnel**: `baseline_done` is now written where the baseline completes (last answer, or the summary after an early stop); once per student, adults only.
- GMAT coming-soon copy no longer leans on the internal "exam-level audit".

## 0.22.1-dev: R7 step 4: the no-line-found experience and conditional claims (helper r7ux, 18 Nov 2026)
- **App** (`web/app.html`): when the check proves the answer wrong but cannot locate a line (verdict incorrect, no proven or known-trap line),
  the student sees the verdict, then "I can't pin down the line" with three next steps (compare my lines with the worked steps, try a similar
  question, ask Prepzy about this), each at least 44 px; no line is circled and the old "nothing is wrong here" text no longer shows for a proven
  wrong answer. Logged with the existing analytics mechanism as the client event `no_line_found` (`action`: shown, compare, similar, ask; enums
  only; adults only like every analytics event). No new table, so no migration, erasure, retention or export change (`analytics_events` is covered).
- **Demo** (`web/assets/home.js`, `demo_pack.py`): the "can't prove" sample now says "I can't pin down the line" and offers the worked steps
  (added to the pack for those samples), a similar question and an Ask Prepzy note; no line is circled.
- **Claims made conditional** everywhere (hero, story, FAQ, guides, exam pages, structured data, titles, OG image, app, pricing neighbours):
  "the first line it can prove false", "names the mistake when it can". `tests/test_r7_conditional_claims.py` scans pages, generators, the app and the
  demo for unconditional wording.
- **How we verify** gains section 6 with measured rates and limits, read from `reports/checker_eval/v2_15_strong.md` by `site_content.line_eval_figures`
  and labelled synthetic regression figures from a test version that is not switched on for students (Checker V2 stays off and unnamed).
  The trust page's seeded-line figure is relabelled as template-only.
## 0.22.1-dev: Transcription V2 no default on disagreement, approval criteria, second evaluation (18 Nov 2026; flags stay OFF, not advertised)
- **No default on disagreement** (`transcribe/pipeline.py`): when the OpenAI reader and Mathpix read a line differently the line has no text, no chosen reading
  (`no_default`), both readings offered in vendor-neutral order; `confirm` is refused, only `choose`, `edit` or `remove` lets it through; the student app preselects nothing.
  The daily monitor no longer counts such lines as corrections (`flags.disagreement_counts` reports them). Tests: `tests/test_transcription_no_default.py`.
- **Approval criteria and rollout runbook**: `docs/65` sections 11 and 12, `docs/65a_TRANSCRIPTION_ROLLOUT_RUNBOOK.md`, `tests/test_transcription_claims.py`. Corrected the real-data size
  needed for a 0.5% bound (765 error lines, not 600). Synthetic evidence only; the real-handwriting and human-label criteria are not met.
- No migration (no new student tables); the last migration is still 0029.

## 0.22.1-dev: Checker v2 .15: typed coverage 81.9% to 89.4%, zero wrong verdicts and false alarms (18 Nov 2026; flag stays OFF, not advertised)
- **Formaliser prompt and helpers** (`checker_v2.py`): the model writes calculations from the question's numbers, never answers; code runs
  `median`, `mode`, `mean`, `count_primes`, `count_multiples`, `sum_distinct_prime_factors`, `greatest_prime_factor`, `dice_ways`, every residue
  class of a remainder problem, and an integer search for "least / greatest integer that satisfies". A first draft let two models agree on a wrong
  key; the search removed it (docs/59 section 4j).
- **Code proves more**: chain proofs for rewriting steps (expressions, inequalities), `% of`, `pi`, cube roots; a correspondence (`3 parts = 18 cups`)
  and an angle unit change are never proof of a false line.
- **Second line parser** for lines that lean on a mapped question variable (`ask_parse2`): the two parsers must agree or nothing is proved; no coverage cost.
- **Typed re-score on dated models** (`eval/checker/score.py --formal1 --formal2 --parse-model --parse2-model --input-type`, `formalise_probe.py`):
  gpt-5.4 + gpt-5.5 89.4% (0 / 3,029 wrong verdicts, 0 / 1,384 false alarms); gpt-5.4 + mini 80.0%. D13's 95% is NOT met (honest ceiling about 91-93%);
  the floor was not lowered and no verdict rule was loosened. Hand-checked calibration set `eval/checker/calibration/` (90 rows, 0 errors, upper 4.0%).
- Spend US$10.48 (ledger `spend_checker_v2_coverage.jsonl`) of the owner's US$40 cap. Checker V2 stays off, at 0%, never advertised; no flag changed.

## 0.22.1-dev — Round 5 (r5b): marketing home v2 prototype, for owner approval (18 Nov 2026)
- **Home v2 in the generator** (`site_home.py`, `scripts/build_site.py`, `web/assets/home.css|js`): hero demo with working shown
  unmarked, "Check my working", line-by-line ticks then the pen circle, optional "Guess the wrong line first", SAT/GRE/GMAT tabs,
  more samples in a menu, one "I can't prove this one" sample, explanation only after the check, a "What works today" block under
  the left column; five-stage sticky story on one worked example; four headline differences with Live/Limited/Coming; three honest
  points; pay-once pricing block built from `billing.PLANS` and `upgrade.advertised_features`; sticky phone CTA.
- **Demo pack** is served at `/site/demo_pack.json` (the file the demo-attempt API validates against) and fetched after first paint
  instead of being inlined; fails closed (the demo says so and disables its buttons). New `/how-we-verify` page.
- **Claims**: photo and handwriting shown as Limited; no `docs/` paths, version labels or engine names on public pages other than the
  evidence pages; tests: gated-claims hedge scan, internal-term scan, pricing parity, pack route.
- **Fonts**: system stack kept (docs/50 rule unchanged); the unused brand woff2 files were removed.
- **Hand-off**: "Create your free account" carries the `prepzy.demo.v1` record in the URL fragment (never sent to a server) and in
  sessionStorage (localStorage only if ticked). The app-side reader is not part of this change.
- Preview and screenshots: `reports/round5/preview/` (`build_preview.py`, `take_screens.py`).
## 0.22.1-dev: Round 5 completion, acceptance blockers and app polish (helper r5app, 18 Nov 2026)
- **One pricing decision**: onboarding's free-or-pass screen and the pricing page both read `/v1/upgrade/decision` and render through one function; no buy button unless payment is ready; `/v1/plans` is no longer called by student screens. 64-cell test matrix (region, flags, plan, payment).
- **Demo pack in the site build, failing closed**: `scripts/build_site.py` writes `web/site/demo_pack.json`; `POST /v1/onboarding/demo-attempt` answers 503 `demo_unavailable` and writes nothing without it; test that every accepted sample id belongs to the generated pack.
- **Honest first five**: all correct gives "no clear weakness has been identified yet"; a hard start is calm and names no pattern from one answer (`first_five`, `can_fix_first` in `/v1/journey/diagnostic/{sid}`).
- **Server-authoritative onboarding**: `onboarding_state` (migration 0028), `GET/POST /v1/journey/onboarding`, forward-only, server wins; the `pz_onb_<id>` localStorage flag is no longer written. Erasure, export, retention and guardian-gate coverage. Storage audit in docs/62 section 8.
- **My Learning on a phone**: top three open patterns first, "See all history" for the rest with evidence.
- **Demo hand-off in the app**: reads `prepzy.demo.v1` from `#demo=` or storage, posts once after sign-up and consent, pre-selects the demo's exam in onboarding; no anonymous pre-signup events.
- **Part 2 polish**: first-session phone audit at 360 and 390 px (docs/62 section 9) with the baseline's side actions folded away, the first look scrolled into view, a sticky sign-up button; resume tests; accessibility pass (words for ticks and circles, red-pen focus rings, reduced motion); copy pass ("likely range", one plain sentence per priority skill, no "item response theory").
- Flags unchanged: Checker V2, Transcription V2, Mathpix and the tutor trial stay off. No checker, mastery or evidence change.

## 0.22.1-dev — Checker v2 .14: rollout machinery and code-side coverage (18 Nov 2026; flag stays OFF, not advertised)
- **Rollout and kill switch** (docs/59 section 9): stages 5/25/100 by the stable student hash were already in `flags.py`; added the
  reviewed-outcome audit (migration 0029, `checker_v2_audit`, no student column), `checker_rollout.py` (record / resolve / status),
  `Flags.check_checker_v2` (a wrong verdict or false alarm pauses the flag at once, which restores the v1 path), stage, resume
  and start gates while one is unresolved, and a daily job `checker-v2-kill-switch`. Test: `tests/test_v24_checker_v2_rollout.py`.
- **Coverage** (docs/59 section 4i), code only, version `checker-v2-2026-11-18.14`: typed coverage 75.5% -> 81.9% (all rows 74.2% ->
  80.5%), 0 / 3,573 wrong verdicts, 0 / 1,779 false alarms; D13's 95% is still not met. Percentage answers, quotients of the
  question's own numbers, identity coefficients, a length is not negative, a name or lead-in before the arithmetic, `LCM`, `C(n,k)`,
  congruences, algebra steps that follow from earlier lines. Three hazards the measurement exposed are fixed (a percent sign is
  never proof of a false line; `100/12 = 8`; `4√16` root index, also present in .13). Spend US$0.09 (54 mini calls).
  Tests: `tests/test_v24_checker_v2_coverage.py`. `score.py` gains `--ledger`.
## 0.22.1-dev — Round 5 (r5c): funnel events, conversion prompts, demo hand-off, one-time tutor trial (17 Nov 2026)
- **Tutor trial evaluated first** (`docs/64_TUTOR_TRIAL.md`, `scripts/tutor_trial_cost.py`, `reports/round5/tutor_trial_cost.json`):
  input tokens measured from the real tutor prompt on 36 bank items (mean 459, max 568 per first turn), output assumed;
  one trial costs US$0.0004 to US$0.0036 typical and at most US$0.007; break-even about 0.06 conversion points. Built, but
  `tutor_trial.enabled` is **off by default** and switching it on is gated by a real-model evaluation (owner decision). The
  free daily tutor allowance is unchanged (`FREE_LIMITS["tutor"] == 0`).
- **One complimentary tutor reply** (`tutor_trial.py`, `POST /v1/tutor-trial`, `GET /v1/tutor-trial/status`): server-side
  eligibility (free plan, first mistake fixed from the ledger, adult or guardian-approved, tutor configured, unused, under the
  daily trial and spend caps), consent gate first, single use through a row in the existing `usage` table (kind
  `tutor_trial`, day `lifetime`), idempotency key fixing the thread id, output cap 350 tokens (`ExamTutor.respond(max_tokens=)`),
  feature `tutor_trial` in `llm_usage` and `ai_spend`, global AI caps apply, claim released when no reply was produced. New CMS
  settings: `tutor_trial.enabled/max_output_tokens/daily_trials/daily_spend_cap_usd`, `upgrade.prompts_enabled/prompt_min_days/prompt_max_total`.
- **Conversion** (`upgrade.py`, `docs/66_FUNNEL_AND_CONVERSION.md`): `GET /v1/upgrade/decision` (free, paid, not available yet,
  plans in the student's currency, pay once, no auto-renewal) never advertises Checker V2, Transcription V2, handwriting repair,
  photo-check allowances or full mocks; `POST /v1/upgrade/prompt` shows a prompt only after the first fixed mistake, only at a
  value moment (repeat pattern, review due), with server-side frequency limits; `/v1/plans` no longer lists the photo-check or
  "full timed sections" lines and lists the tutor only when it is configured. `web/app.html`: the pricing page, a dismissible
  prompt in "Fix my mistakes" and in the first-win screen (`#upsell`), and the free-reply flow in `startTutor` / `viewTutor`.
- **Funnel events** (`funnel_events.py`, migration 0027): the ten contract events, allow-listed, adults only, consent first, no free
  text, pseudonymous; `funnel_outcomes` (first repair, transfer) derived from the learning ledger; `GET /v1/admin/funnel`.
- **Demo hand-off** (`demo_attempt.py`): `POST /v1/onboarding/demo-attempt`, idempotent per account and sample, `source=demo`,
  its own table, never mastery evidence, consent first.
- **CMS** (`commercial_cms.py`): `GET /v1/cms/commercial` and `POST /v1/cms/commercial/changes`; the prompt and tutor-trial settings change only through the two-person change queue (`Setting.two_person`). Pricing page now leads with "Pay once. No auto-renewal." Baseline: `scripts/funnel_baseline.py` (0 accounts today).
- New tables (`funnel_events`, `funnel_outcomes`, `demo_attempts`, `upgrade_prompts`) are in `erasure.py`, `retention.py`, the export,
  migration 0027 and `tests/test_guardian_gates.py` (routes) / `tests/test_erasure.py`. Tests: `tests/test_v25_funnel_trial.py`.
## 0.22.1-dev — Checker v2 pilot 2: stronger second formaliser (18 Nov 2026; flag stays OFF)
- `pilot.py` gains `--ledger`, `--cache`, `--disjoint-from-seed`. mini + `gpt-5.4-2026-03-05` on the same 150 items:
  coverage 71.3% (vs 56.7% for mini + nano); on a disjoint 150: 73.3%; pooled 72.3% (66.9-77.3). 0 wrong verdicts
  (0/123, upper 3.0%), 0 false alarms (0/94, upper 3.9%), no validation failures. Cost US$0.988 of the US$15 cap,
  US$0.00455 per judged check. Recommendation: route mini + gpt-5.4 (docs/59 4h).
## 0.22.2-dev — Chat live evaluation (18 Nov 2026)
- Live adapter finished (`eval/chat/live.py`, gpt-6-luna generation, dated judge chosen by a calibration rule: flags every corrupted
  explanation, at most one false flag); D25 US$30 chat evaluation budget recorded. Real results in `docs/62_CHAT.md` and
  `reports/chat/live_2026-11-1{7,8}.json`: 900 explanations with 0 shown contradictions, 1 of 198 hints flagged, marketing held-out right fact 75%.
  US$0.45 spent in total. Known gaps listed in the doc.
## 0.22.1-dev — Test stages and CI split, Session 4.7 (17 Nov 2026)
- **Stages.** pytest markers `fast`, `standard`, `nightly` (registered in `pyproject.toml`), assigned per file from
  `tests/stages.json` by measured duration; `scripts/test_stages.py` checks and lists them. Stages are cumulative
  (`-m fast`, `-m "fast or standard"`, everything). `scripts/regression.sh` gains `fast` and `standard` tiers (`core`
  is the whole suite, alias `nightly`) and defaults to 2 xdist workers (was auto) because workers crash on memory.
- **CI.** `ci.yml` extended, not replaced: a `plan` job maps the event to stages; `fast` on every push and pull
  request; `standard` on pull request to main, push to main, nightly and tags; `nightly-stage` plus a combined
  `coverage` floor check on nightly, manual and tag runs; PostgreSQL, e2e (serial), audit and docker follow the same
  plan; the release gate stays enforced on main, nightly and tags. Previously every job ran the whole suite.
- `tests/test_v24_ci_stages.py` checks that the workflows parse and reference only existing scripts, modules and
  registered markers, with pinned standard actions, no secrets in `ci.yml` and `-n 2` at most.
- Re-measured the 18 files added by the Round 5 merge (pytest-reported seconds) and placed them: nightly `test_v25_journey` (162 s), `test_v23_cms_control` (82), `test_v24_offbank_evidence` (82), `test_guardian_gates` (54, moved up from standard), `test_v24_stuck` (37); standard `test_erasure` (26, re-timed), `test_v24_checker_v2_task6`, `test_v24_site_chat`, `test_v21_platform`, `test_v25_demo_pack`.
- Not done: result caching by content hash. The workflows have never run on GitHub. See `docs/51_TESTING_AND_CICD.md` section 2a.
## 0.22.1-dev — Round 5 Workstream A, owner revisions (18 Nov 2026)
- **Finish your baseline (N left)** on Today and My Plan resumes the same assessment; the old baseline prompt, the
  "Start the baseline" button and the "12-question baseline" text are gone. A quick adaptive set is the entry for
  students who skipped onboarding. Both say the practice estimate appears after about 20 checked answers.
- **Provisional insight after question 5 is labelled "likely"**; one wrong answer is never stated as a fact about a
  misconception.
- **Onboarding is one question per screen** (target, date, time) with a visible "Why we ask"; every goal field is optional.
- **Check my working, when it cannot judge a line**, offers next steps: confirm the line, a similar question, ask the tutor.
- **Today recent progress**: improved, fixed independently, returned, due for review. No raw-count streaks.
- Plain-language copy, 44 px tap targets, a red-pen circle loader and focus ring (static under reduced motion).
- docs/02 migration table lists 0024 and 0026.

## 0.22.1-dev — Round 5 Workstream A: student journey, A1 to A4 (17 Nov 2026)
- **One adaptive baseline (A1).** New practice mode `diagnostic` (12 questions, one per exam section and account,
  resumable): each pick takes the skill the set has covered least, then the existing adaptive pick; answers go through the
  unchanged grading and ledger. The onboarding five questions are the start of the same set, not a separate assessment.
  A provisional first look is offered after question 5, only where answers support it; stopping early is allowed and
  said to give a thinner picture. Today no longer shows a baseline prompt (it only resumes an unfinished one); the
  20-evidence-check threshold for practice estimates is unchanged. The baseline never spends the daily practice allowance.
- **First-session win (A2).** `GET /v1/journey/first-win`: one real named mistake from the ledger, the student's own
  answer or checked working before, and after a code-checked repair or an independent correct fresh question. A hinted
  or guided answer is shown as practice and never as the fix; "fixed once" is never called mastery.
- **Today (A3).** `GET /v1/journey/today`: what, why, about how long, which evidence is pending, and up to three priority
  skills with one plain sentence each and a short "See why". The five quick actions stay.
- **My Learning (A4).** `GET /v1/journey/my-learning`: struggling with, fixed, keeps returning, what next. Each named pattern
  is a card with inspectable evidence; "beaten" only when the ledger state is `mastered`; a returning pattern reopens
  honestly with its count. One 200 ms transform/opacity settle when a card is first seen beaten; static under reduced motion.
- New: `journey.py`, `journey_routes.py`; no new tables (A1-A4 read `sessions`, `attempts`, `mistakes`, `learning_events`).
  No change to the checker, mastery rules or evidence integrity. Docs: `docs/62_ROUND5_JOURNEY_MAP.md`.
  Tests: `tests/test_v25_journey.py`, `tests/e2e/test_e2e_journey_r5.py`, `tests/e2e/test_e2e_acceptance_r5.py`.
## 0.22.1-dev — Transcription V2 pilot on synthetic handwriting (17 Nov 2026)
- **Pilot of Transcription V2 with `gpt-5.4-mini-2026-03-17` (cheapest dated model, D20), `gpt-5.4-2026-03-05` (run only
  after mini failed the stress gate) and Mathpix**, on a reproducible synthetic set (120 pages, 500 lines, 40.0% deliberate
  student-error lines, 14 blotted digits, 8 skipped lines) and the same pages photographed much worse. New:
  `scripts/transcription_pilot/` (generator, runner, table), `prepzy_check/transcribe/pilot.py` (metered image calls on the
  existing `Spend`, cached readers, silent-correction scoring with Wilson intervals), `tests/test_transcription_pilot.py`,
  prompts `read_working_faithful.md` and `read_working_faithful2.md` (pilot only; the shipped prompt is unchanged), reports
  under `reports/transcription_pilot/`, ledger `reports/generation/spend_transcription_pilot.jsonl` (about US$3.2 of the
  US$5 cap; the Mathpix share, about US$0.50, uses an assumed US$0.002 per request because the API returns no cost).
- **Finding:** silent correction (a wrong line read back as the right one) was 0/200 on clean pages for every engine, but
  2.5% (OpenAI mini) and 4.5% (larger model) on poor photos; Mathpix 0/200. Two reads from different vendors (OpenAI plus
  Mathpix, the shipped `ConsensusReader`) accepted no silently corrected line in either set (0/200, upper bound 1.9%);
  two reads from the same vendor accepted 1.5%. The corrected reading is still shown, preselected, when the readers
  disagree. **`transcription_v2` stays off**; no flag was changed. See `docs/65_TRANSCRIPTION_PILOT.md`.
## 0.22.1-dev — Checker v2 hardening and integration, Task 6 (17 Nov 2026; flag stays OFF)
- **Diagnosis in production.** `_check_v2` calls `checker_v2.diagnose_detail`; a misconception is offered only when code
  reproduces the wrong answer from the question's numbers, always `suspected`; the proven error is kept separate
  (`result.misconception` stays empty). Timeouts, provider errors, malformed replies and internal errors abstain.
- **Five separate outputs** in `CheckResult.v2` (answer correct, each transformation, first provably wrong step with the
  violated relation, possible misconception, diagnosis confidence) plus resolved model ids, prompt and checker versions
  and validation failures.
- **Checker v2 `.13`:** code reads the student's own lines (no model), trusted question letters make a false line in the
  question's own letter a proven wrong line, roundings are not false, self-contradictions are reported without blame,
  photo/pad readings separate a possible misreading from the student's error. **Bug fixed:** a decimal such as `0.25 x 80`
  was read as the list label `0.` followed by `4 x 80`. Coverage 74.2% (typed 75.5%), 0 wrong verdicts (0/3,367), 0 false
  alarms (0/1,568); first wrong line found 25.3% of judged wrong working (21.2% of all wrong), reported apart from coverage.
- **Off-bank learning evidence** (`offbank_evidence`, migration 0027; erasure, export, retention, guardian-gate and
  acceptance tests): idempotent canonical attempt id, input mode, checker/prompt/rule versions, proven error and diagnosis
  kept apart, question text kept 30 days, weak skill mapping never raises mastery, guided or hinted work never independent.
- **Evaluation:** `score.py` reports coverage, abstention, wrong verdicts, false alarms, localisation (of judged and of all
  wrong working), diagnosis, by exam, input and skill, each with n and a 95% interval; `--cache-only` re-scores at no cost.
- **Pilot** (`eval/checker/pilot.py`, through `/v1/check`, owner-approved US$10 cap): `gpt-5.4-mini-2026-03-17` +
  `gpt-5.4-nano-2026-03-17`, 150 typed items, 0 wrong verdicts, 0 false alarms, coverage 56.7%, US$0.336. See docs/59 4g.

## 0.22.1-dev — Independent level audit tooling, Task 3 (17 Nov 2026)
- **`level-sample`** draws a seeded, stratified sample of 300 served items (100 each SAT Math, GRE Quant, GMAT Quant;
  by skill and difficulty, every skill present, spec-family / template / imported / hand origins covered, GRE
  quantitative comparison oversampled to 15 and weighted). Writes 12 blind batches of 25 (what a student sees, opaque
  ids, no key, solution, skill, difficulty or origin) and `sample_key.json` to `reports/level_audit/independent/`.
  Refuses to redraw without `--force` once the sample is frozen. Drawn with seed 20261117.
- **`level-compare`** reads `reviews/<reviewer>/batch_NN.json` (and an optional second judge), grades `my_answer`
  against the key by code, and reports agreement and Cohen's kappa, per bank below-level share with a one-sided 95%
  Clopper-Pearson upper bound, key-wrong, ambiguity and grammar rates, shares by origin and family, GRE QC on its own,
  D14 hard/easy mix per skill over the whole served bank, and the families to retire or regenerate. `--write-doc`
  writes the "Independent audit" section of `docs/60_LEVEL_AUDIT.md` (append, then replace only itself). No reviews
  have been run yet; no model was called.
## 0.22.1-dev — CMS control plane, Session 4.6 partial (17 Nov 2026)
- **Control room** (`GET /v1/cms/control`, page): AI spend against the caps, flag rollout, students near their limits,
  content pipeline, sign-ups, latency, chat switches, recent audit; counts only; unreadable sections say so; the page
  lists what is not built.
- **Two-person change queue** for retire and restore (`/v1/cms/changes`): request by Owner, Content lead or an
  automation identity, approval by a different human (automation never approves), 7-day expiry, items re-checked and
  applied through the serving overlay. New table `cms_change_requests` (migration 0024; no student data).
- **No self-approval for anyone.** The platform switch `admin_self_approve` no longer waives the two-person rule;
  the admin override needs a different approver. Test updated.
- **Roles (D6) in the UI and dashboards.** All eight roles can be assigned on the Staff page; `owner` and
  `content_lead` see the same dashboards, audit scope and last-owner guard as `admin` and `approver` (they saw nothing
  before). Role table pinned by test; 2FA tested for every role.
- **Settings registry** (`cms_settings.py`, `/v1/cms/settings`, generic Settings page): modules register typed bounded
  settings in code. Registered: `marketing_chat.enabled` (default off), `marketing_chat.daily_message_limit` (10),
  `marketing_chat.daily_spend_cap_usd` (2.00). Nothing reads them yet (the chat is Session 4.4).
- **Feature flags page**; staged flags no longer restart their stage clock when the same percentage is saved.
- **Per-student limit overrides** with reason and expiry (table `student_limit_overrides`, migration 0024): used by
  `Billing.consume`/`entitlement`; added to erasure, export and retention (tests updated).
- Not done in 4.6: question editor learning-design fields, item-quality view and coverage matrix, marketing blocks and
  the claims registry, the lifecycle engine, Mathpix spend and health probes in the control room. See `docs/48_CMS.md`
  section 11.
## 0.22.1-dev — SAT Reading and Writing: hard-target run (17 Nov 2026)
- Owner asked for hard items. The first 302 were 243 easy / 59 medium / 0 hard because one strict judge moved labels down
  and solver accuracy does not separate difficulty. New `--hard` mode in `seed_gen_sat_rw.py`: per-skill hard-design rubric in
  the prompt, drafter `gpt-5.5-2026-04-23`, a second judge (`gpt-5.4-mini-2026-03-17`), the target label kept unless BOTH
  judges say below (both recorded in provenance), and a one-step proxy (blind small solver right in one step rejects).
- Result: 169 more items (456 attempts, 37.1%), 76 labelled hard and 93 medium; bank file now 471 (243 easy, 152 medium, 76 hard).
  Short of the 6-hard-per-skill aim for pronouns (2), modifiers (2), punctuation (1), boundaries (1), quant evidence (3),
  subject-verb (5): the judges rate those conventions items below hard. Spend US$10.35 of a US$12 cap
  (`spend_seed_sat_rw_hard.jsonl`). Difficulty labels remain uncalibrated: only student response data can calibrate them.
  Items stay model-confirmed, unreviewed, hidden. The first 302 were not touched.

## 0.22.1-dev — SAT Reading and Writing: seed-spec generation pipeline, no items yet (17 Nov 2026)
- Owner decision (17 Nov 2026): extend the online-seed approach to the verbal sections and keep the items in the bank
  but hidden. New `src/prepzy_check/seed_gen_sat_rw.py` (one module per exam; no shared module changed), tests in
  `tests/test_seed_gen_sat_rw.py`, a short SAT R&W blueprint (`docs/content/BLUEPRINTS.md` section 6, from the College
  Board pages) and 85 abstract seed specs in `reports/seeds/sat_rw_seeds.jsonl` covering 15 skills (no source text).
- Pipeline: drafter `gpt-6-luna` (undated; the resolved snapshot id goes in every ledger row and item), blind solver and
  judge `gpt-5.4-2026-03-05`, code gates (schema, evidence contract, loader, length, reading level, near-copy at 10%, bank
  duplicates), own ledger `reports/generation/spend_seed_sat_rw.jsonl`, cap US$15. Items are labelled "model-generated,
  model-confirmed (two models), not code-verified" and written with `review_status: model_confirmed_unreviewed`, so the loader
  does not serve or count them; `sat_rw` stays coming soon and no public count changes.
- **Run (api.openai.com became reachable later):** 302 items accepted from 1,110 logged attempts (27.2%), 15 skills,
  about 20 per skill (cross-text 23, pronouns 15, boundaries 18), US$2.59 spent (1,440 calls), ledger `reports/generation/spend_seed_sat_rw.jsonl`
  (cap US$15). Drafter id logged as `gpt-6-luna` (no dated snapshot returned), confirmer `gpt-5.4-2026-03-05`. The judge
  relabels difficulty, so items skew easy and none is labelled hard. Rejects by reason and per-skill counts: `reports/seeds/sat_rw_summary.md`.
  Seed specs have no shingle hashes (raw source text was not fetchable), so the near-copy gate is inactive; a seed-echo
  gate and code-assigned topics replace it. Items are model-confirmed only and unreviewed.
## 0.22.1-dev — Session 4.4: stuck-mode, learning state, marketing chat, chat evaluation (17 Nov 2026)
- Stuck-mode hint ladder in untimed practice (`/v1/assistant/stuck`), guarded model rephrasing, chat events in the ledger,
  hinted answers never corroborate; learning-state context for Ask Prepzy; post-answer replies with invented numbers discarded.
- Marketing chat from a committed, generated facts file with sources, refusal outside the facts, optional consented email,
  CMS switch (default off), limits and spend cap, per-visitor rate limit, contact-form handoff. Migration 0025.
- `eval/chat/run.py` with a committed mock run; the paid run is not wired. See docs/62_CHAT.md.
## Unreleased: GRE Quant seed-based generation (18 Nov 2026)

- `seed_gen_gre.py`: 102 abstract seed specs from free GRE practice pages (`reports/seeds/gre_quant_seeds.jsonl`; no stem text, shingle hashes only), a QC family spec (keys re-derived on a grid of values, traps by evaluating the wrong path), a near-copy gate (5-word shingles > 10% or same numbers) and drafter routing (gpt-6-luna, gpt-5.5-2026-04-23 for hard; confirmer gpt-5.4-2026-03-05). Wraps `bank_gen`/`family_gen`/`family_spec`; none modified.
- 330 new items served (170 QC; 130 algebraic_comparison) after two budgets, none below level; provenance in `families/bank/provenance_gre.json`; spend US$23.19 (`reports/generation/spend_seed_gre.jsonl`). Summary: `reports/seeds/gre_quant_summary.md`.
## 0.22.1-dev — GMAT Quant seed specs and transformation generator (17 Nov 2026)
- **55 abstract seed specs** (`reports/seeds/gmat_quant_seeds.jsonl`) from a free public GMAT practice-question set, all
  7 skills, 64% hard / 7% easy, no source text stored (number set, hashed shingles, abstract operations and traps only).
- **`prepzy_check.seed_gen_gmat`** turns a seed into a new family through the existing `bank_gen` pipeline (wrapped, not
  edited): drafter `gpt-6-luna` with the resolved snapshot logged on every ledger row, confirmer `gpt-5.4-2026-03-05`,
  near-copy gate (10% shingle overlap or equal number set) and a level gate before the confirmer is paid; provenance to
  `families/bank/provenance_gmat.json`. 6 tests.
- **Second phase (19 Nov):** 15 of 55 seeds now give families: 150 items (130 hard, 20 medium percents), 0 wrong keys,
  served 1,053, below level 20; total spend US$35.36 over two authorisations. Items are internally labelled only,
  pending independent review. Summary updated.
- **Paid run (first phase, partial):** 9 of 55 seeds gave verified, confirmed families (gpt-5.5 drafter on hard seeds; gpt-6-luna
  produced none): 90 new hard band-3 GMAT Quant items, 0 wrong keys, spend US$21.78 of 25. Served 913 -> 993, below
  level 30 -> 20. D14 still unmet in every skill; 46 seeds not done. Details in `reports/seeds/gmat_quant_summary.md`.
  `provenance_gmat.json` keeps its rows under `provenance` (not `families`) so the family loader skips it; the bank test
  skips `provenance_*.json`.

## 0.22.1-dev — SAT seed-to-family generation, pipeline and seeds (17 Nov 2026)
- `prepzy_check/seed_gen_sat.py`: turns an abstract seed spec of a free online SAT practice question into a new,
  transformed family through the existing bank pipeline (imported, not modified): drafter `gpt-6-luna` (resolved
  snapshot logged in every ledger row), `family_spec.verify`, a per-item level gate (all 40 built items at or above the
  target band), a near-copy gate (5-word shingle overlap above 10% or an equal number set is rejected) and the
  `gpt-5.4-2026-03-05` confirmer. Provenance goes to `families/bank/provenance_sat.json`; own ledger
  `reports/generation/spend_seed_sat.jsonl`, cap US$25.
- `reports/seeds/sat_math_seeds.jsonl`: 86 abstract seed specs (11 free sources, all 16 skills, hashes only, no source
  text). `reports/seeds/sat_math_summary.md` has the counts and the D14 mix.
- The paid run did not happen: `api.openai.com` is refused by this sandbox's egress proxy. No family or item added;
  spend US$0.

## 0.22.1-dev — SSO sign-up Terms and Privacy acceptance enforced on the server (17 Nov 2026)
- An SSO account with no accepted current Terms/Privacy version is refused (`403 legal_reaccept_required`) on every
  gated route, including when `PREPZY_REQUIRE_TERMS=0`. Its first acceptance via `POST /v1/me/legal` is recorded as
  `sso_signup`; `legal.first_time` lets the app word the prompt as a first-time acceptance. Acceptance is idempotent.
  Age, guardian and AI-processing consent are unchanged. No new tables. Closes the docs/57 review row.
## 0.22.1-dev — Checker v2 correctness fixes, Task 2b (17 Nov 2026)
- **Multiple roots.** `solve_model` no longer drops negative roots ("x squared is 4" has 2 and -2). A restriction
  applies only when the question states it (a `constraints` field applied by code); more than one surviving value, or
  none, abstains. The formaliser prompt is not yet changed to fill `constraints` (that needs a paid re-scoring run).
- **Repeated numbers.** The parse check counts numbers instead of comparing sets ("2 + 2 = 4" read as "2 + 4 = 4" no
  longer passes), and for plain arithmetic code reads the line itself and the parse must evaluate to the same values.
- Re-scored from the reply cache (no model calls): 0 / 3,367 wrong verdicts, 0 / 1,501 false alarms; coverage fell
  from 76.2% to 73.2% (typed 77.8% to 74.6%), further from the D13 floor. Version `checker-v2-2026-11-17.12`.
  Details in `docs/59_CHECKER_V2.md` section 4c.
## 0.22.1-dev — Level audit follow-up: retirements and distinct-operations measure (17 Nov 2026)
- **Retired 35 more below-level items** through the overlay (`bank_gen --retire`): GRE Quant 34 (30 one-step data-set
  totals, 4 legacy seeds), GMAT Quant 1. SAT Math 0: its 3 flagged items are test fixtures (`bank_gen.HAND_KEEP`).
  GRE `algebraic_comparison` keeps 38 flagged items because the skill would fall under 40 (`MIN_PER_SKILL`): a named
  generation gap in `docs/60_LEVEL_AUDIT.md`. Served: SAT 2,296, GRE 1,712 (was 1,746), GMAT Quant 913 (was 914).
- **Level audit counts distinct operations, not solution lines** (rules `level-2026-11-17.1`). Padding a solution no
  longer raises the band. Band 3 falls from 37% / 42% / 45% (SAT / GRE / GMAT Quant) to 18% / 18% / 16%. The stricter
  measure flags 529 SAT (23%), 221 GRE (12.9%) and 30 GMAT Quant (3.3%) served items as below level, so SAT and GRE no
  longer meet the 10% threshold (strict expected-failure test). Ratchet baseline re-recorded on the new measure.
- **Bank families re-checked.** Under the new measure 38 of the 233 generated families (SAT 11, GRE 20, GMAT Quant 7)
  fall short of their declared band, and 75 of their served items are below level. They are listed in
  `reports/level_audit/band_mismatch.json` (strict expected-failure test plus a ratchet) for relabelling or
  regeneration; nothing was retired for it.
- **Counts from code.** `web/` regenerated by `scripts/build_site.py`; `README.md`, `docs/03_CARTRIDGES.md`, `NEXT_SESSION_PROMPT.md`, `docs/VISION.md`, `docs/56_SHIP_READINESS.md`
  and `docs/content/LEVEL_AUDIT.md` updated; `tests/test_v24_claims.py` item counts come from `load_all` and pass.

## 0.22.1-dev — Round 4, Session 4.1: checker corpus and Checker v2 (17 Nov 2026)
- Fixed a flaky `test_student_journey_across_features`: it keyed the learning-loop twin by `sorted(correct_choices)[0]`, which fails when the practice item that seeded the mistake is a grid-in family item (twin has no letter key). Test-only; product behaviour is correct. Added a deterministic grid-in twin regression test.
- **Labelled corpus.** 6,650 pieces of working on questions not in the bank (`eval/checker/`), keys computed by
  SymPy, errors injected at a known line. Synthetic and model-written; no student data.
- **Two production false-alarm paths closed.** A search match must now be the same question, nearly word for word
  (a radius question had been checked against a diameter question's key). Without a key, a line the checker reads
  as false is shown as "take another look" and never released as "incorrect" (v1 false alarms on unfamiliar correct
  working were 82.7%).
- **Checker v2** (`checker_v2.py`, off by default behind the `checker_v2` flag and two CMS routing features): two
  different models formalise the question and must agree on the key; a model parses each line; code proves. After the
  independent review's fixes, on the full corpus: coverage 76.2% (typed 77.8%), 0 / 3,439 wrong verdicts, 0 / 1,626
  false alarms. The 95% coverage floor
  (D13) is not met; the causes are in `docs/59_CHECKER_V2.md`.
- **Spend.** Corpus US$2.86; Checker v2 evaluation US$44.75 against a US$40 job cap (US$4.75 from the reserve). The
  scorer now enforces the job's cap across runs.

## 0.22.1-dev — Round 4, Session 4.0: blockers and honest basics (17 Nov 2026)
- **Vision.** `docs/VISION.md` holds the owner-approved vision, goals and non-goals from the Round 4 brief (D17)
  verbatim, with today's value of each goal measured from this build or marked "unmeasured". README and the docs
  index link it.
- **Honest benchmark headline.** The site, README and docs quote the in-scope figure (SAT Math, GRE Quant, GMAT Quant,
  GMAT Data Insights): 11 of 20 in-scope slices pass; 9 fail on abstention. The trust page keeps the ACT and LSAT
  slices in an appendix. The figure is computed by `site_content.benchmark_scope` from the report and `catalog.LIVE`.
- **Site claims from code.** GSM8K (retired, D2) is no longer described as a current question source. Free limits,
  prices, item counts, exam status and benchmark figures on the public pages are generated from code and checked by
  `tests/test_v24_claims.py`. IELTS sections on a coming-soon exam no longer show "Live: practice".
- **Docs drift.** Item counts (7,895 served; 4,956 in the three open sections), migration ranges, engine version and
  benchmark figures corrected; `tests/test_v23_doc_consistency.py` reads them from code.

## 0.22.1-dev — Round 3: exam-level banks, consent, control plane (17 Nov 2026)
- **Question level.** Blueprints from College Board, ETS and GMAC pages (approved). A code level audit for every
  maths item. 233 exam-level families (SAT 91, GRE 91, GMAT Quant 51) are model-drafted, code-verified and confirmed
  by a different dated model, giving 2,330 items. Every wrong option names a misconception. GSM8K was removed, and
  below-level template items were retired by a reviewable overlay. Below-level share: SAT 33% to 0.1%, GRE 51% to
  4%, GMAT Quant 53% to 0.1%. No SAT stem is shared with GRE or GMAT. GMAT Data Insights is still below level (named
  gap). Spend US$116.12 of US$150.
- **Consent.** Terms and Privacy acceptance is required and recorded per version at sign-up. Research consent is
  optional, and the research export includes only students who opted in. The guardian text v2 matches the Privacy
  Notice on photos.
- **Control plane.** The approved staff roles are in force (Owner, Content lead, Reviewer, Writer, Marketing editor,
  Support, Analyst, two automation identities). The Ask Prepzy allowance is a CMS usage limit. Feature flags
  support cohorts, and transcription V2 rolls out in stages with an automatic pause.
- **Learning loop.** Retention checks at about 7, 21 and 60 days after mastery reopen the pattern on a miss. A
  noisy-learner simulator reports false mastery.
- **Sessions.** The same answer sent twice replays the first result (200, `replayed: true`, free); a different answer
  is 409 and is refunded. Unfinished sets can be resumed, typed working survives a refresh, and answer times are
  sanitised.
- Dated models only for content jobs (`gpt-5.4-2026-03-05` confirmer, `gpt-5.4-mini-2026-03-17` diagnosis proposer).
- Release benchmark: 27 of 36 slices pass with 0 wrong verdicts and 0 false alarms; 9 off-bank slices still fail on
  abstention (open blocker). The trust page shows this run.
- Docs: the owner decisions register, the level-audit and blueprint docs, round 3 notes, a doc-consistency test and
  the remediation diagram.

## 0.22.1-dev — Session 2: close the learning loop (16 Nov 2026)
- 52 transfer families drafted by GPT, verified by code and confirmed by a different model: 141 of 155 diagnosed
  maths patterns can now reach "mastered" (simulator-proven); the rest are named gaps that fail the build if they grow.
- Propose-and-verify diagnosis overlay for wrong answers that match no trap (model proposes, code reproduces).
- Fix-loop answers have their own allowance; Fix my mistakes names and groups skills with one next action.
- Spec engine hardened after an independent review (labels, value and degree caps, re-confirmation).

## 0.22.1-dev — dev(7) review: mastery integrity, safe checks, guided solving (16 Nov 2026)
- A pattern is mastered only after a transfer question that tests the SAME mistake from a different family; without
  one it stays "fixed on fresh questions". Eight new transfer families; targeted-transfer coverage tracked as a KPI.
- Check attempts are a recoverable state machine (migration 0020): one unit, one checker run and one complete
  record per logical check, even with failures part-way or duplicates in flight.
- Remediation serving and answering are safe under concurrent requests.
- Solve it step by step (from the Prepzy.ai doubt solver): verified solution, code-checked steps, help on request.
- My learning page; off-bank percent-decrease false alarm fixed; `python -m pytest` needs no PYTHONPATH.

## 0.22.1-dev — dev(6) review adopted, Round 2 and part of Round 3 (16 Nov 2026)
- One logical check is one record everywhere: an attempt key per submission, replayed on retry (migration 0018);
  analytics record the real input mode.
- Transfer checks on step-checkable questions need working that the code checker accepts; mastery says whether it
  was shown with checked working or final answers only. Check results say how they were checked.
- Phone tab bar: Today, Practice, Check, Fix, More.
- CMS learning-design block per item (prerequisites, step checkability, objective, hints, transfer eligibility,
  cognitive demand), validated and used by the engine.
- Expert sign-off for cross-exam concept mappings (migration 0019): nothing crosses exams until approved.
- Admin Learning loop view with denominators, intervals and suppression; de-identified research export CLI.
- Writing pad palm rejection; small motion cues; site copy matches what is open today.

## 0.22.1-dev — Round 1 of the core-engine brief (16 Nov 2026)
- Every input modality (typed, photo, confirmed photo, handwriting transcription, writing pad) now feeds the
  learning engine through one path, with the input mode recorded; before, photo and handwritten work did not.
- Remediation episodes (migration 0017): each attempt to fix a pattern is kept; a returning pattern starts a new one.
- Pattern rules: questions from the same generator are not independent evidence; honest pattern language
  (seen once, seen twice, recurring, came back, skill gap).
- Repair step: rewrite your working from the first proven wrong line, checked by code; optional, never mastery.
- Coming soon: ACT, LSAT, IELTS, TOEFL, the English sections of SAT/GRE/GMAT, writing, speaking and full-length
  mocks are refused by the server and shown on a Coming soon page; SAT, GRE and GMAT maths (and GMAT Data
  Insights) stay open. `PREPZY_COMING_SOON=none` reopens everything.

## 0.22.1-dev — learning engine phase 1b and full maths coverage (16 Nov 2026)
- Every SAT Math, GRE Quant and GMAT Quant skill now has at least two verified template families (fresh twins
  plus a genuinely different transfer check) and 40+ served items; every misconception the bank diagnoses has
  a twin family that sets that trap. 37 new misconceptions, 47 family registrations (`templates_v22.py`),
  278 new bank items (`generated/coverage2026.jsonl`, deterministic builder). Live bank: 8,412.
- The learning loop reaches mastery on every maths skill in tests; the checker judges every new family's worked
  solution correct and names the misconception of every trap answer.
- Events record item version, template family and rules version (migration 0016).
- Recurrence after mastery counts only real re-exposures; mastered-but-not-retested reported separately.
- `GET /v1/learning/state` labels each estimate; Skills shows open mistake patterns beside the practice level.
- Patterns resting on a pulled question are qualified, not counted against the student, until restored.
- Fix: the GRE `lin` family always set the "stopped early" trap but did not declare it.

## 0.22.1-dev — learning engine phase 1a (16 Nov 2026)
- Audit of every attempt path and learning state store: docs/learning-engine/01_CURRENT_ARCHITECTURE.md.
- Mastery integrity: a failed delayed review or transfer check now resets the record to practising (before, a
  student could keep drawing review/transfer questions until one was right). An answered item is never served
  again and a second answer replays the first result.
- `learning_events` is append-only (no more UPDATE); `context_mistake` and a unique idempotency key per student
  (migration 0015). Practice, mock, check and remediation answers count once across retries; three identical
  checks are one attempt.
- `Learning.reconcile` / `tools learning-reconcile`: evidence lost between a stored attempt and its learning
  event is replayed once. Withdrawn or voided mock items are never evidence.
- Hinted wrong answers no longer confirm a pattern.
- Targeted practice no longer runs the legacy `mistake_progress` machine; "Try a fresh question for this mistake"
  opens Fix my mistakes when the record has a step to do.

## 0.22.1-dev — content-review hardening (16 Nov 2026)
- Importers: a key must be exactly one of the item's choice letters (`datasets.valid_choice_key`). `None`, empty,
  whitespace, `AB` and absent letters were accepted or crashed the CRMQ import (`key in "ABCD"`); they are now
  excluded with a reason, and `ReviewQueue.approve` refuses them too.
- The second translation is called what it is: a **confirmation pass** (same model, higher effort by default), not an
  independent reader. Optional `PREPZY_REVIEW_CONFIRM_PROVIDER` / `_MODEL`; approvals record both readers and
  `confirmation_independent`.
- Semantic gate (hold only): "additional N percent", missing figures/tables, could/must-be-true questions, items an
  earlier recorded review did not confirm, and any ambiguity a translation reports. Unit-conversion gate: choices in
  a unit the question never mentions need a shown conversion. Conversion constants are allowed only when the wording
  names the unit.
- Translation cache: schema 2, keyed by provider, model, effort, prompt version and question hash; errors and
  malformed replies retried and never cached; atomic writes; old or corrupt caches quarantined.
- Prompts: the question is a JSON data field (`untrusted_question`), instructions stay in the system message; strict
  reply schema with length limits; prompt-injection tests.
- `tools auto-review-challenge` (every wrong letter, 95% upper bound, `review/calibration.ndjson`) and
  `tools auto-review-reaudit` (withdraws approved items that fail newer gates; append-only `withdrawn` decisions).
  Final challenge: 0 of 867 SAT, 0 of 1,968 GRE and 0 of 1,968 GMAT wrong-key cases approved.
- Re-audit of the 520 items approved earlier the same day: 415 now served (SAT 94, GRE 162, GMAT 159); the rest are
  back in the queue, never served. Live bank: 8,134 items (`load_all`).
- Provenance `approval` block on every review approval; `GET /v1/cms/auto-review` and an "Automated content review"
  dashboard panel show this path separately from the CMS's two-person workflow. Run records in `review/runs.ndjson`.
- Docs reconciled: 58 §4, 48 §10, 02 §7, 03 and README counts, 56, NEXT_SESSION_PROMPT.

## 0.22.1-dev — datasets put to use (16 Nov 2026)
- Off-bank SAT skill attribution: held-out precision 0.44 → 0.82, coverage 0.22 → 0.63; topics without a cartridge
  skill now get none (measured on College Readiness Math Questions, CC BY 4.0).
- New page flag `red_marks` (teacher's red ink): every line on a marked page goes to the student. 94% of marked
  real pages flagged, 0 false alarms on 177 unmarked pages.
- Dataset register: `crmq` (CC BY 4.0), `exam_papers_anon`, `hw_equations_60` (licence unknown, refused).
- `import-dataset --dataset crmq` queues 289 reviewed SAT items as drafts (never served before approval).
- docs/58; evaluation scripts in scripts/dataset_eval/.
- `tools auto-review`: the app reviews its own queues, no human step. Exact solvers first; otherwise a model only
  translates, code solves and matches the choice, a second translation (a confirmation pass, see above) must agree, and only exact
  solvers may reject. Served: SAT 121, GRE 201, GMAT 198 (520 in total); calibration with deliberately wrong keys:
  0/289 SAT and 1/493 AQuA approved; all 413 served AQuA items agree with the independent v0.14 verdicts.
- Re-levelling no longer rewrites builder-owned files (v15.jsonl); config: PREPZY_REVIEW_CONFIRM_EFFORT.
- `reading_key`: ÷ and \div are the same division sign (readers no longer "disagree" over markup).
- Equation labels checked by the production readers: 52/59 confirmed, 0 contradicted, 0 silent alterations.

## 0.22.1-dev — transcription reliability fixes
- Consensus: `2*3`/`23` and `a*b`/`ab` no longer count as agreement; ×, \times, \cdot share one token.
- Lines only one reader saw are kept and asked about; reader lines are aligned by position and text.
- Checker handoff uses only the literal reading; model completions are stored as `model_interpretation`.
- A single reader never auto-accepts; page quality flags (heuristic, uncalibrated) always ask the student.
- Transcription API limited to SAT/ACT maths, GRE/GMAT quant (`exam_not_supported`).
- A failed read deletes the uploaded evidence and returns the unit. Docs: docs/54 §9.
- Direct photo path (`transcription.py`, approved): the engine checks the literal reading only; a model's own
  plain form is dropped, or, when the LaTeX cannot be converted, kept at a confidence that makes the student confirm.
- Review round 2: `(-3)^2` ≠ `-3^2` and other scope cases (exponent, fraction, factorial vs ≠) in the consensus key,
  checked against an 81-pair SAT/ACT/GRE/GMAT notation sweep; an unsettled reading difference asks the student;
  lines in different columns are never paired.

## 0.22.1-dev, second pass — Experience and engineering (14 Nov 2026)
- Today shows one primary action (finish setup, the mistake you are fixing, the baseline, or a quick set), the
  exam toolkit, and a short "More to do" list; "Worth the most points" moved to My plan.
- Check my working asks how you show your working: Type, Photo or PDF, or **Write on screen** (new pad for
  finger, stylus or mouse, with pages, undo and clear; raw strokes kept unchanged as an original). For photos
  and writing, the working comes first and the question is optional.
- Discarding an upload deletes it now (`DELETE /v1/transcriptions/{id}`), after a confirmation.
- Messages: new error codes `upload_rejected` (shows the server's reason), `lines_need_you`, `version_changed`;
  the size-limit message no longer quotes the old 4-photo limit; capitalisation and contractions made
  consistent.
- The Ask button hides on phones while typing or writing. The operator page uses the app's palette.
- `ruff check src tests scripts` is clean with the CI version; e2e test for the writing pad (phone and desktop).
- CMS: **development sign-in** for test servers (`PREPZY_CMS_DEV_LOGIN=1`): one button per role (admin,
  approver, reviewer, writer) on /cms, demo accounts created on first use, every sign-in audited. Refused at
  start-up and answering 404 when `PREPZY_ENV=production`. Dashboard says "all exams" instead of listing
  cartridge ids; empty lists are one quiet line instead of an empty table with headings.
- Marketing site: document pages (fact sheet, legal pages, guides, 404) had no side margin on phones (a CSS
  shorthand reset the gutter); fixed for every such page.
- Tests: the CMS QR-code checks decode with zxing-cpp when installed (OpenCV's detector missed about 1 in 10
  valid codes: 54 of 60 against 60 of 60); the chat budget test waits for the panel's refresh instead of
  reading it at once. Both had been intermittent.

## 0.22.1-dev — Reading and checking accuracy (14 Nov 2026)
- Mathpix: the reader asked for `line_data`, which returns a stack of equations as one line (measured live:
  5% of lines came back as lines). It now asks for `word_data` and groups it into rows, each with its own
  measured box and confidence; an equation stack in older responses is split into rows.
- Transcription reads every page with two readers when both are configured (`PREPZY_TRANSCRIPTION_READERS=
  consensus`, the default): gpt-6-luna's reading is shown first, and a line is accepted without asking only
  when Mathpix read the same. Measured on synthetic handwriting-style pages: 0 wrong lines accepted
  (on the hard set: gpt-6-luna alone 2.6-4.4%, Mathpix alone 7.4%). docs/55 section 7.
- Checker (approved changes to protected files, docs/55 R1-R5): a degree sign or unit after a correct answer
  no longer produces a "proof" that the line is wrong; units and question nouns after a value are labels;
  lines with `%` are not proven; answers written as phrases ("the greatest integer is 6") or with `≈` are
  found; a wrong value in an `=` chain is shown as "take another look". The engine is unchanged; the
  synthetic benchmark is identical before and after.
- OpenAI provider: `PREPZY_LLM_REASONING_EFFORT` (e.g. gpt-6-luna at `low`).
- Ship-readiness review (docs/56): exam coverage now and next, consistency audit, 197 screens checked. Fixed:
  readable maths instead of raw LaTeX in the photo review; human labels instead of internal line statuses in
  check results; a visible selected state on Type/Photo working; one plural rule ("1 question"); "Not measured
  yet" instead of a starting estimate with no answers; "No daily limit" instead of 1000000; one passing toast
  at a time; "Check my working" offered once on Today; the GMAT-only section-order note shown only for the
  GMAT; an HTML 404 page for mistyped page addresses (API paths still answer JSON).
- Version 0.22.1-dev everywhere (code, README, docs index); migrations 0001-0014 in the docs; release record
  regenerated from a fresh 150-per-template benchmark (`reports/v022.md`, identical to v0.19 in every cell).
- e2e tests run with the published daily limits (`PREPZY_LIMITS_PROFILE=standard`); one test had been failing
  since v0.21 because local limits were in effect.
- `scripts/probe_checker.py` (50 hand-written cases) and `scripts/handwriting_eval/` (synthetic corpus,
  live reading, scoring). Tests: `tests/test_v22_checker_accuracy.py`, new cases in `test_v22_transcription.py`.

## 0.22.0-dev — Maths handwriting transcription, P0 (13 Nov 2026)
- New `transcribe/` package and migration 0014 (docs/54): photos (JPEG, PNG, WebP, HEIC) and PDFs are kept
  unchanged with a SHA-256, read line by line, and shown beside the place each line came from. The reader's
  literal reading is first and the default; lines the reader was unsure of must be confirmed, chosen, typed
  or removed by the student, and the checker is not called until every line is. Versions are append-only;
  a new version makes older results stale. The answer key, SymPy and the solver are never used to choose a
  reading. Behind `PREPZY_TRANSCRIPTION_V2` (off by default); the existing photo flow is unchanged.
- Routes `/v1/transcriptions` (create, get, page image, confirm, check), consent-gated and metered as photo
  checking; classified in `tests/test_guardian_gates.py`.
- Student data: all `tx_*` tables are erased with the account, exported, and deleted after 30 days
  (`PREPZY_TRANSCRIPTION_RETENTION_DAYS`). Privacy page updated ([COUNSEL TO VERIFY]).
- Mathpix: the line contour it already returns is kept as the line's position (additive).
- Dependencies: `pypdfium2` and `pillow-heif` pinned in `requirements.lock` (HEIC was broken in production).
- Benchmark: `python -m prepzy_check.transcribe.benchmark` (silent alteration rate and more). No corpus yet.
- Invention log: `docs/invention-log.md`. Tests: `tests/test_v22_transcription.py`; full suite run.

## 0.21.0-dev — Platform settings, bulk approve with admin override, photo fix (10 Nov 2026)
- CMS "Platform" page (`platform.py`, `GET|PUT /v1/cms/ai/platform`, public `GET /v1/platform`): switch an exam
  off and it leaves onboarding and the pickers, practice, mocks and goals for it answer 403, its marketing hub
  answers 404 and cards, tabs and links to it are hidden. Nothing is deleted. Applies within about 5 seconds.
- CMS bulk approve (`POST /v1/cms/revisions/bulk-approve`, panel on the Review queue). An admin can tick
  "Admin override" to publish drafts and revisions the validator flags and skip the review step; every
  override is audited (`content.override`). Two Platform switches control it: admin override (default on) and
  admins publishing their own revisions (default off). An item that cannot be loaded is still refused.
- Photo working: the button was greyed out with no explanation whenever the server had no photo reader. The
  page now says why. With a provider API key in the environment, choosing a model for "Photo reading" in the
  CMS now turns photo checking on without PREPZY_LLM (it was ignored before).
- Exam player: questions ease in on navigation (off under reduced motion); exam chips sit level.
- Tests: `tests/test_v21_platform.py`. The full suite was last run on 0.20.0-dev; for this build only the
  page, site, CMS, limits, AI config and platform tests were re-run.

## 0.20.0-dev — Exam-aware student app, configurable limits, Question studio (10 Nov 2026)
- Student app: the navigation rail is grouped (Study, exam skills, Review, Account) and shows only the tools
  that exist for the student's exam in the exam group; tools for other exams move to "Other exams". A goal
  card in the rail shows the exam, target and days to go. Today opens with "Your <exam> toolkit": the tools
  for that exam, ordered by the goal (timed tests lead within 21 days of the test date; open mistakes first).
  The section picker lists the student's exam first.
- Exam player: live "answered" count and progress bar, a five-minute timer warning, a centred reading
  column, and bare-key answers (A to H or 1 to 8) next to the existing Alt shortcuts.
- Usage limits are configurable (`limits.py`): CMS page "Usage limits" (per-plan daily allowances and
  generation caps, audited, applied within 5 seconds), `PREPZY_LIMITS_PROFILE` (`standard`, `local`, `auto`).
  With `auto`, requests from this machine get generous limits while `PREPZY_ENV` is not production. The
  published limits (terms, pricing) are unchanged.
- CMS: "Question studio" shows live questions and open drafts per skill and fills thin skills with AI drafts
  in batches (existing `/v1/cms/ai/generate`; drafts still need review and a different approver). New routes
  `GET /v1/cms/ai/coverage`, `GET|PUT /v1/cms/ai/limits`. CMS palette aligned with the student app.
- Marketing site: "Pick your exam" strip under the hero (CSS-only tabs).
- Tests: `tests/test_v20_limits.py`. The release record and fingerprints are not regenerated; this is a
  development build, not a release candidate.

## 0.19.2-rc1 — Visual refresh of the student app and the marketing site (10 Nov 2026)
- Student app: one calm design system shared with the public site. Warm paper palette in light and dark,
  serif headings with a system UI font, a single accent colour, pill buttons, quieter borders and cards,
  segmented tabs, skill chips in place of raw checkboxes, refined inputs, navigation rail and mobile tab bar.
- Marketing site: lighter headings, more white space, softer cards and borders, translucent header, quieter
  entity paragraph. Content, structured data and URLs are unchanged.
- Styling only: no flow, route or behaviour changed. Page, design, CSP and browser tests pass; the full
  suite was not re-run for this release.

## 0.19.1-rc1 — Review findings closed, documentation cleaned (10 Nov 2026)
- Typed and photo checks refuse a bank question that has been pulled (409 `item_withdrawn`, unit returned).
- Daily jobs take a database claim per day and the weekly email claims each student's week before sending,
  so several scheduler copies cannot send duplicates (migration 0012).
- Model calls with no signed-in student reserve against the global spend caps while in flight (migration
  0013); the `draft-english` command is metered.
- AI allowance shown in Settings; CMS AI settings fixed against the real backend, with a browser test.
- Documentation: README rewritten; every doc classified current or historical in docs/00; historical docs
  carry a banner; current docs checked against the code. Old root notes moved to docs/archive/.
- Marketing site cites the v0.19 benchmark report. Evidence and status: docs/52.

## 0.19.0-rc1 — CMS, AI configuration, journeys, SEO/GEO, CI/CD, mock concurrency (10 Nov 2026)
- Content management system at `/cms`: staff accounts with mandatory 2FA, four roles with per-exam scope,
  two-person rule, versioned edits with code validation, approval and publishing as live overlays,
  human-review verdicts, serving pull and restore, work batches and assignment, role dashboards, audit. docs/48.
- AI configuration in the CMS: provider and model per feature, question-generation routes per exam, content
  area and skill; generated questions arrive only as drafts for review and approval.
- Fix (release blocker): mock exams no longer lose answers when several app instances write the same exam
  (database claim row, migration 0011; regression test with two connections on SQLite and PostgreSQL).
- Student app: live chat fixes, AI allowance shown, withdrawn and shortened results rendered, paused checks
  explained, onboarding dead ends removed for all seven exams, self-hosted font. docs/49.
- Marketing site: exam hubs, guides, facts page, structured data, sitemap, robots, llms.txt. docs/50.
- CI/CD: enforced release gate, PostgreSQL job, browser tests, coverage floor, signed image and staged
  deploy; regression tiers and scenario matrix. docs/51.
- Release record now carries the benchmark fingerprint. Migrations 0009 (CMS), 0010 (AI config), 0011.
- Status of the external v0.18 review and open items: docs/52.

## 0.18.0-rc1 — AI cost control, analytics and admin screen, delayed payments, pulled items everywhere (10 Nov 2026)
- AI cost control: pinned, dated model ids; every model call metered through one wrapper with code-computed
  cost; per-plan daily and monthly token budgets claimed before the call; global daily and monthly spend caps
  with de-duplicated alerts; fall back to code-built answers when over (fail closed); `/v1/admin/ai-cost`.
- Payments: Stripe delayed methods (`completed` grants only when paid; `async_payment_succeeded` grants once;
  `async_payment_failed` notifies). Razorpay webhook without notes is now matched by order id (fixes a paid
  student getting no pass). Daily `scheduler` service runs the weekly memory report.
- Trust: pulled items are left out of new IELTS and TOEFL fixed forms (shortened form, no band), review twins,
  `/v1/next-question`, `/v1/plan`, `/v1/twin`, the question browser and concept cards; items pulled mid-test
  are voided.
- Privacy-safe analytics (allow-listed events, HMAC pseudonym, adults only, 13-month retention) and
  `/v1/admin/metrics` (activation, weekly checks, plan adherence, week-1/4 retention, conversion, north star,
  Wilson intervals, cells under 5 hidden); internal `/admin` screen with Metrics, Reports triage and AI cost.
- Migrations 0007 (AI cost) and 0008 (analytics); erasure, export, retention and guardian-gate tests updated.
- Tests: 1260 passed, 11 skipped. Release gate 36/36 PASS (reports/v018). Content audit 0 errors. docs/47.

## 0.17.0-rc1 — Learning memory, question-level trust, content gaps (10 Nov 2026)
- Learning memory (the differentiator): "My mistakes memory" screen with one timeline per misconception
  across all exams (first seen, recurrences, twins solved, reviews, state), a weekly "What you no longer
  get wrong" report (in-app; email opt-in, default off), patterns with evidence (pace, late-section
  fatigue, time of day, careless versus conceptual) and the north-star metric, recurrence after mastery
  with its 95% interval, on Progress. All computed by code. docs/46.
- "Ask Prepzy about this question" after answering (never before, never in a timed section), grounded on
  the code-checked solution and the student's own mistake history; a model reply that contradicts the key
  is discarded.
- "Report a problem" on every answered question: triage queue, automatic pull after 3 distinct
  answer-accuracy reports, admin resolve and an audit trail without student identifiers.
- Content: ACT Reading paired passages (27 items), LSAT parallel reasoning (13) and evaluate (7), IELTS
  General Training Reading test (40 questions, raw score), IELTS Speaking cue cards (14 sets, on-device).
- Institute pilot kit (roster import, class misconception dashboard with small-cell suppression, pitch,
  agreement template) and compliance drafts (breach runbook, data-rights workflow, open items).
- New student tables item_reports and report_prefs are covered by erasure, export, retention and
  migrations 0005 and 0006; every new route is classified in the guardian-gate test.
- Tests: 1167 passed, 11 skipped. Release gate 36/36 PASS (reports/v017). Content audit 0 errors.

## 0.16.0-rc1 — Review, IELTS/TOEFL full practice, deep LSAT/GRE DI, deployable (10 Nov 2026)
- Blueprint gaps closed: SAT Advanced Math 120 → 470 items (nonlinear functions, equivalent
  expressions, radical and absolute-value equations); ACT Math adds Number and Quantity,
  probability, mean/median and area/volume (12 new code-verified templates, off-bank readers).
  Release gate re-run: 36/36 rows PASS (reports/v016_math).
- Verbal depth: GRE Verbal 81 → 171 (two/three-blank TC, SE, RC with multiple-select and
  select-in-passage), GMAT Verbal 80 → 125 (8 RC passages, CR evaluate/paradox/method/role).
- Journey and compliance: end-to-end journey tests (sign-up to deletion), full profile
  correction (PATCH /v1/me), separate marketing-email consent with logged withdrawal and a
  signed unsubscribe link, conservative minor detection everywhere, privacy notice with
  subprocessors, storage, retention, CCPA/CPRA, FERPA, DPDP grievance officer and breach
  wording (draft for counsel). docs/44.
- First-run product tour (7 steps, mobile and desktop, keyboard and screen-reader friendly,
  on demand from Settings and Ask Prepzy) and one consistent outline icon family across the app.
- Phone exam bar fits one row (icon-only timer, calculator and reference buttons that keep their
  text for screen readers; title truncates); Two-Part Analysis column headers readable on phones;
  v0.15 micro-interactions restored.
- Marketing site: conversion-led home (hero, 3 steps, feature grid, proof, pricing, FAQ with
  JSON-LD, final CTA), v0.16 coverage copy, non-affiliation and trademark notices.
- v0.15 adversarial review: 12 defects fixed (chat allowance races, chat during timed exams, lost
  parallel answers, late answers scored, Markdown/link safety, unlabeled keyless replies, GMAT/ACT
  score rounding, sign-up timing leak, Mathpix fail-closed, refunds, past test dates). docs/39.
- IELTS: two full Listening (browser speech, play-once) and two full Academic Reading tests; code-
  checked completion keys; full-test simulations with raw /40 (no band until verifiable). docs/40.
- TOEFL iBT 2026: multistage Reading and Listening (router + modules), Build a Sentence, Email and
  Academic Discussion prompts, on-device Speaking practice (Listen and Repeat, Interview). docs/41.
- Deploy: Docker/compose, PostgreSQL via DATABASE_URL with migrations, SMTP/SES mailer, security
  headers (hash CSP, HSTS), JSON logs, /healthz /readyz /metrics, production start-up checks, AWS
  Mumbai runbook; GMAT section-order choice. docs/42 (written as the agent hit a usage limit; review).
- Content depth: LSAT RC 12 passages (3 comparative pairs), prose LR 91, GRE DI 42 sets; three
  non-overlapping full LSAT and GRE tests. docs/43.
- Merge fix: one /v1/mocks/{mid}/play route for TOEFL (audio_id) and IELTS (?part=).
- Tests: 1059 passed, 11 skipped (Postgres-only tests skip without PREPZY_TEST_POSTGRES_URL).

## 0.15.0-rc1 — Every exam, full-length tests, a learner model and Ask Prepzy (9 Nov 2026)
- Vision rewritten (docs/38): one trusted platform for every exam pathway; operating principles kept.
- Full-length practice simulations: SAT (400–1600), ACT (composite from E/M/R, optional Science),
  GRE (V+Q), GMAT (Q, V, optional break, DI; 205–805), LSAT (LR, RC, intermission, LR; 120–180).
- Server-held pause between sections: a reload can no longer start the next clock (v0.14 bug).
- Question sets (passages, MSR, data sets) are served whole; adaptive GMAT sections content-balance.
- Content: GMAT DI Table Analysis, Graphics Interpretation, Two-Part Analysis, Multi-Source
  Reasoning; GRE data-interpretation sets; ACT Science cartridge; LSAT Reading Comprehension and
  prose LR; +36 ACT English and three 9-question ACT Reading passages. Keys computed or
  evidence-cited; `tools build-v15` rebuilds deterministically.
- 365 collapsed-option template items topped up to the real option count (`tools repair-choices`).
- Charts drawn from data (charts.py): deterministic SVG with alt text and data tables.
- Learner intelligence (intelligence.py): cross-exam skill graph, borrowed evidence, goals,
  study planner, progress with Wilson/Newcombe intervals.
- Ask Prepzy live chat: streaming, safe Markdown, Gemini-style voice with barge-in, consent gate,
  daily allowance, keyless guide, 30-day retention.
- Writing workspace for GRE, ACT, LSAT, IELTS and TOEFL tasks (checklist, no score).
- Enumeration-proof sign-up with email verification; Mathpix handwriting reader.
- Exam pages and app copy updated to the new coverage. Version 0.15.0rc1.
- Follow-up: 2.5x more GMAT DI items (135), GRE DI sets (30) and ACT Science passages (30);
  second LSAT batch (6 RC passages / 41 questions, 25 prose LR); sections built only from sets
  (ACT Science) fill exactly. Mobile: five-tab bottom bar (Today, My plan, Practice, Mock exams,
  More sheet) replacing an 11-item scrolling strip; cards stack instead of squeezing; chat hidden
  in exams; no stray focus outlines on question text.

## 0.14.0-rc1 — Exam fidelity, ship-readiness and site (9 Nov 2026)
- Release benchmark gate 32/32 PASS at 150/template (reports/v014); roots extractor on; LSAT
  off-bank logic; robustness suite (no 500s on any route, end-to-end journey).
- Exam formats verified from official sources (content/exam_specs.json); mocks corrected; GMAT
  Verbal and LSAT mocks added; real section pace; option-count fidelity in mocks.
- English QA: 429 items reviewed, 201 fixed, +62 longer SAT/GMAT CR items; AQuA verdicts for 500
  rows; content ingestion spec and validator.
- App: new design system, exam player, error-message table, stimulus renderer, guardian consent
  flow, password reset, Google/Apple SSO (flagged), PWA. Single error contract (errors.py).
- Marketing site, exam pages, trust page, legal drafts, SEO/GEO (JSON-LD, sitemap, llms.txt).
- Strategy: docs/37 (360° review, PMF, AI responsibility map, roadmap). Tests: 723.

## 0.12.0-rc1 — Public data and logical reasoning
- Licence-gated dataset imports (datasets.py, `tools import-dataset`): GSM8K code-verified
  (800 items), AQuA-RAT to review queues (not served); research-only sets refused.
- Approved-only serving; LSAT cartridge with truth-table-proven conditional reasoning.
- Fixed destructive `tools generate` re-run. Tests: see README. See docs/26.

## 0.11.0-rc1 — The learning loop
- Learning Intelligence Engine core (src/prepzy_check/learning.py, docs/25): evidence-graded
  diagnosis (unclassified / suspected / confirmed), server-side hint tracking, served-item
  integrity, mastery through 2 independent twins, a delayed review and a transfer item;
  recurrence reopens. Practice, mocks and the checker all feed it.
- /v1/learning API; student app "Fix my mistakes" and fix flow; Today leads with the next action.
- New 'markup' template (reverse % after an increase) as the transfer partner for discounts.
- Scope: subjects limited to what SAT/ACT/GRE/GMAT/LSAT/TOEFL/IELTS test (no calculus or
  science engines). Tests: 210. Release candidate: benchmark gate still red (sample size,
  off-bank abstention); 0 false alarms.

## 0.10.0-rc1 — Review of the OpenAI UX/English upgrade, with fixes
- Imported the OpenAI "v0.9.2 product UX upgrade" (English/verbal cartridges, photo review
  flow, exam tutor, photo benchmark, latency logging) on top of v0.9.2.
- Fixed: GRE Sentence Equivalence items with two valid answers; SAT grammar traps sharing one
  explanation; GMAT off-bank exponent attribution and work-rate extraction; OCR preview
  retention (20 minutes, purged on startup); UI emphasis and copy.
- Release candidate only: the benchmark gate is still red on sample size and off-bank
  abstention. See docs/24 for the review and the next brief. Tests: 198.

## Unreleased — photo-review UX, learning handoffs and latency/accuracy measurement
- Added a two-step photo flow: authenticated photo transcription preview, editable lines with
  confidence indicators, and explicit student confirmation before mathematical checking.
- Added short-lived account-bound single-use photo tickets. Photo reading consumes one check unit;
  confirmation reuses that unit. Preview content is recoverable after refresh for 15 minutes and
  pruned after one day. Reader/provider failures refund the reserved unit.
- Integrated “Check my working” from incorrect practice feedback, incorrect mock review items and
  mistake-notebook entries. Legacy `/check` now redirects to the authenticated app at `/#check`.
- Added privacy-preserving route latency telemetry (feature, duration, status, timestamp) and
  browser-side timing labels. This instruments latency; it does not claim a measured speedup.
- Added a real-photo benchmark harness and protocol for transcription CER, exact-line rate,
  proof-backed false-wrong rate, first-wrong localisation and abstention. No labelled real-photo
  corpus was supplied, so real-world accuracy remains unmeasured.
- Added regression tests for single-use/account-bound/expiring previews, no double billing,
  refresh recovery, legacy redirect, UI handoffs and photo benchmark calculations.
- This remains an untagged 0.9.2 candidate; the existing benchmark release gate remains unchanged.

## Unreleased — P0 working-checker reachability and metering
- Added `Check my working` to the authenticated student app with typed and photo modes, daily-unit visibility,
  fail-closed wording, proven-first-wrong display, verified solution display, and guarded "Beat this mistake"
  / "Talk it through" handoffs where a bank attempt can be persisted.
- Persisted authenticated bank-item checker attempts so a failed check can enter the mistake notebook and tutor flow.
- Metered `/v1/check`, `/v1/check/photo`, and `/v1/english/objective-score`; costly custom tests now consume a
  section unit when timed or longer than 15 questions. Consumption is atomic and provider failures refund the unit.
- Added regression coverage for the free check limit, persisted check attempts, custom-test metering, and the
  existing photo-route contract.
- Validation: 177 tests pass. Repository content audit completes with 0 content errors but existing maths
  `no_machine_key` warnings. The benchmark remains gate-failing, including the previously reported GMAT
  attribution issue, so this candidate is not tagged.

## Unreleased — P1 English/verbal + P1b tutor candidate (not tagged)
- Expanded to six original English/verbal cartridges (217 objective starter items): SAT Reading & Writing,
  ACT English/Reading, GRE Verbal, current GMAT Verbal, IELTS Reading and TOEFL Reading/sentence building.
- Added a machine-readable exam/task-type coverage ledger and a competitor/gap analysis. The inventory
  explicitly records missing audio, writing, speaking, full-length and calibration coverage.
- Added the optional “Talk it through” tutor from practice feedback, mock review and the mistake notebook.
  The server rebuilds handoffs from authenticated graded attempts; SAT/ACT/GRE/GMAT use a retrieval-free
  direct tutor path; replies are checked against the stored key and solution or replaced with the static solution.
- Added paid-plan, under-18 guardian-consent and per-student token-usage gates for the tutor. Added English
  end-to-end handoff tests and fail-closed guard regressions.
- Tightened legacy student-data authentication and corrected benchmark CLI exit behavior.
- Validation: 175 tests pass; all six English cartridge audits have 0 errors and 0 warnings. The
  repository-wide audit has pre-existing maths warnings, and the maths benchmark remains gate-failing,
  so this candidate is not committed, version-bumped or tagged.

## 0.9.2 — GRE mock realism
- GRE mock sections now carry the real question-type mix (4-5 QC, 1-2 multi-answer). Tests: 139.

## 0.9.1 — Account hardening
- Sign-in throttled: 5 failed attempts per email per 15 minutes (429).
- PREPZY_ENV=production refuses to start without PREPZY_AUTH_SECRET. Tests: 138.
- Exam-format facts (SAT modules and domains, GRE sections, GMAT 3-change review) verified
  against published sources; docs/18 updated.

## 0.9.0 — Computer-based student app
- On-screen practice with instant misconception diagnosis; IRT adaptivity (3PL, Elo-style).
- Real-format mock exams (SAT routed modules, GRE routed sections, ACT, GMAT in order + review),
  custom tests, IRT score estimate with error band, results with habits and twins.
- Concept cards for all 39 skills, mastery levels with spaced review.
- In-app notifications: quiet hours, daily cap, dedupe, expiry, reasons, preferences.
- Accounts (scrypt, signed tokens, guardian email) and prep-pass payments (Stripe, Razorpay).
- Content: 18 more templates (GRE QC and multi-select among them); 3,923 items; trap dedupe.
- Student web app at /, checker at /check. Tests: 127 → 137. See docs/18.

## 0.8.0 — Student loop, security fixes, real providers

Security and correctness
- `/v1/global/*` now require the student's token (v0.7 accepted any raw student_id).
- `/v1/english/objective-score` computes correctness server-side (v0.7 trusted the client).
- CI security check can fail; release audit warns visibly.

Student and client features
- Verified twin questions (`twins.py`, `/v1/twin`, web "Beat this mistake").
- Questions at stake per skill, readiness range, daily plan (`impact.py`, `/v1/plan`).
- Item difficulty for every item, so adaptive practice works (`difficulty.py`, `tools difficulty`).
- Anthropic and OpenAI providers over HTTP; photo reading works with a key.
- Class insights for institutes in the white-label API.
- Indicative IELTS bands for 40-item practice sets.

Housekeeping
- Release notes moved to `docs/releases/`; English README is `docs/17_ENGLISH.md` (leaked chat
  citation tokens removed); review in `docs/16_V08_REVIEW.md`.
- Tests: 114 → 127.

## 0.7.0 — Release identity and English hardening (OpenAI-assisted build, imported as received)
- Release record with source and content fingerprints; content and release audits.
- English: calibration registry, dataset contracts, session primitive.

## 0.6.0 — English subsystem
- IELTS and post-January-2026 TOEFL task contracts; calibrated-or-abstain scoring
  (docs/releases/RELEASE_NOTES_V0.6.md).

## 0.5.0 — Global Reliability Leap

- Added deterministic release identity and source/content fingerprints.
- Added retention and transfer-aware adaptive practice selection.
- Added explicit repair / retention / transfer / practice recommendation modes.
- Added multi-version Python CI and security checks.
- Preserved fail-closed accuracy policy; no benchmark claim is upgraded by synthetic tests alone.
- Added regression coverage for release reproducibility and adaptive scheduling.
