# Round 5, Workstream A: student journey map, duplicated state, no-touch list and plan (A1-A6)

Written 17 Nov 2026 by helper r5a, before any code, as the contract (`docs/61_ROUND5_CONTRACT.md`, C5) requires. It is a map of
the build as it stands (`web/app.html`, `src/prepzy_check/app_routes.py`, `api.py`, `learning.py`, `practice.py`) and a plan. Nothing in
it is a claim about learning outcomes; every "today" statement was read from the code on branch `helper/r5a`, at commit `a459eb5`.

## 1. Route and file map of the current student app

`web/app.html` is one file (HTML, CSS and JavaScript; about 3,600 lines, 400 KB). Routing is hash based: `route()` reads
`location.hash`, splits `#name/arg`, and calls `views[name]`. Search for the function name; do not read the file whole.

| Flow | Hash route | Client function(s) in `web/app.html` | Server routes (file) | Ledger and tables it reads or writes |
|---|---|---|---|---|
| Sign-up, sign-in, age | `#auth`, `#signin`, `#age`, `#verify`, `#guardian`, `#sso` | `viewAuth`, `viewAge`, `viewVerify`, `viewGuardian` | `/v1/auth/*`, `/v1/me/age`, `/v1/guardian/*` (`app_routes.py`) | `accounts`, `guardian_*`, `consent_log`, `legal_acceptance` |
| Onboarding | `#welcome`, `#welcome/goal`, `#welcome/plan`, `#welcome/pass` | `viewWelcome`, `welcomeExam`, `welcomeGoal`, `welcomePlan` (the 5-question diagnostic), `welcomePass`, `onbSteps`, `onbTrack` | `/v1/goals`, `/v1/study-plan`, `/v1/plans`, `/v1/events` | `goals`; client-only flag `onb` (`localStorage`: "" / "diag" / "done") |
| Today | `#home` | `viewHome` (primary card, "More to do", `examFocus`, readiness), `consentBanner`, `examPicker`, `tourAuto` | `/v1/dashboard`, `/v1/notifications`, `/v1/learning/mistakes`, `/v1/guardian`, `/v1/goals` | `attempts`, `mistakes` (via `learning.next_action`), `goals`, `subscriptions`, `usage` |
| Concept card | `#mastery`, `#concept/<skill>` | `viewMastery`, `viewConcept` | `/v1/mastery`, `/v1/concepts/{skill}` | `ability`, `attempts` |
| Practice | `#practice` | `viewPractice`, `startPractice`, `practiceLoop`, `practiceSummary`, `choicesHtml`, `readAnswer` | `/v1/practice/sessions` (start), `/next`, `/answer`, `/summary`, `/active` (`app_routes.py`, `practice.py`) | `sessions`, `attempts`, `ability`, `item_stats`, `learning_events` (`attempt:practice`), `mistakes` |
| Check my working | `#check`, `#solve` | `viewCheck`, `renderCheckResult`, ink pad (`ink*`), `renderTranscription`, `viewSolve` (guided) | `/v1/check*`, `/v1/transcriptions*`, `/v1/guided*` (`api.py`, `checker.py`, `guided.py`) | `check_attempts`, `learning_events` (`attempt:check`), `mistakes`, `tx_*` |
| Fix (the loop) | `#notebook`, `#fix/<mistake>` | `viewNotebook`, `viewFix` (repair, hint, twin, review, transfer), `ladderHtml`, `beatMistake` | `/v1/learning/mistakes*`, `/v1/learning/mistakes/{mid}/repair` (`app_routes.py`, `api.py`, `learning.py`) | `mistakes`, `remediation_episodes`, `learning_events` (`attempt:remediation:*`, `repair`, `served:*`, `hint`) |
| Mock exams | `#mocks`, `#exam/<id>`, `#results/<id>` | `viewMocks`, `viewExam`, `renderExam`, `submitSection`, `viewResults` | `/v1/mocks*`, `/v1/custom-tests` (`mocks.py`) | `mocks`, `attempts`, `learning_events` (`attempt:mock`) |
| Plan | `#plan` | `viewPlan`, `goalForm`, `weeklyBars` | `/v1/goals`, `/v1/study-plan` (`intelligence.py`) | `goals`, read of `attempts` |
| Progress | `#progress`, `#learning`, `#memory` | `viewProgress`, `viewLearning` ("My learning"), `viewMemory` (timeline, week, patterns) | `/v1/progress`, `/v1/learning/state`, `/v1/memory*` | read only: `mistakes`, `learning_events`, `attempts` |
| Tutor | `#tutor/<thread>` | `startTutor`, `viewTutor`, Ask Prepzy (`ask*`) | `/v1/tutor/*`, `/v1/assistant/*` (`app_routes.py`) | `tutor_threads`, `llm_usage`, `assistant_messages` |
| Plans, billing | `#plans`, `#welcome/pass` | `viewPlans`, `buy`, `welcomePass`, `payNote` | `/v1/plans`, `/v1/billing/*` (`billing.py`) | `subscriptions`, `checkouts`, `usage` |
| Settings, export, erase | `#settings` | `viewSettings`, `consentPanel`, `eraseFlow` | `/v1/me/export`, `/v1/me/erase` (`erasure.py`) | all student tables |

### Reusable components already in `web/app.html`
`shell()` (rail and bottom bar, focus management), `loading()` and `skeleton()`, `empty()`, `ic()` (the one inline icon family, 24-px
stroke), `toast()`, `modal()`/`confirmDialog()`, `busyButton()`, `showError()`/`errInfo()`, `examPicker()`, `choicesHtml()`/`bindChoices()`/`readAnswer()`
(question rendering for every format), `ladderHtml()` and `designHtml()` (the fix ladder), `evidenceHtml()`, `fixCard()`, `stimulusHtml()`, `qActs()`,
CSS classes `.panel`, `.primary-next`, `.focus-grid`/`.fcard`, `.feedback`, `.level`, `.mark`, `.tbl-wrap`, `.tl` (timeline), `.eprog`, and the
`prefers-reduced-motion` blocks. Theme tokens (`--ink`, `--paper`, `--hi`, `--ok`, `--bad`, `--focus`, light and dark) are defined once in `:root`.
Round 5 adds components only where none fits: `.nextcard`, `.prio` list, `.pcard` (pattern card), `.beforeafter`, `.upsell`; all use these tokens.

## 2. Duplicated state (the thing A1 removes)

| Duplicate | Where | Problem |
|---|---|---|
| "5-question diagnostic" | `welcomePlan()` -> `startPractice({mode:"adaptive",length:5})`; sets `onb="diag"` in `localStorage` | Onboarding baseline, about 3 minutes, no coverage guarantee |
| "12-question baseline" | `viewHome()` -> `baseline = readiness.evidence_checks < 20` -> `startPractice({mode:"adaptive",length:12})` | A second baseline: Today asks again after onboarding, and keeps asking until 20 answers |
| `onb` flag ("" / diag / done) | `localStorage`, per account key | Client-only; lost on another device; read in `practiceSummary`, `viewFix`, `viewHome` |
| `S.hasGoal`, `S.goalTarget`, `WZ` | in-memory, rebuilt on each `viewHome`/`viewWelcome` | Two sources for "is setup done" (`goals` row and `onb`) |
| "What is open" | `/v1/dashboard.open_mistakes` (counts every wrong attempt) vs `/v1/learning/mistakes` (the ledger's patterns) vs `/v1/memory` | Three counts of "mistakes" with different meaning |
| Mastery wording | `viewLearning`, `viewMemory`, `viewNotebook`, `ladderHtml` each explain the ladder in their own words | Four copies of the same sentence |

Single source after A1: the server journey state (`journey.py`, derived from `sessions` with `mode="diagnostic"`, `attempts` and the ledger). The
client keeps no onboarding flag that decides behaviour; `onb` stays only as a legacy read for old sessions and is never written for new ones.

## 3. Changes that could touch the checker or the learner-evidence ledger (avoid; list for the reviewer)

Round 5 may read these; it may not change them. Anything below that a task seems to need is reported instead of done.

1. `learning.py`: `_observe`, `attempt`, `_attempt_once`, `next_step`, `record_repair`, `RULES_VERSION`, `TWINS_TO_REVIEW`, `RETENTION_DAYS`, `REVIEW_DELAY`,
   the `STATES` tuple. No new state, no new threshold, no new mastery rule, no change to what counts as `independent`.
2. `checker.py`, `checker_v2.py`, `offbank*.py`, `transcribe/*`, `key_check.py`, `diagnosis.py`, `misconceptions.py` (`LIBRARY`): no edits.
3. `practice.grade`, `Practice.record`, `Practice.answer`: the grading and the writes to `attempts`, `ability`, `item_stats` stay as they are. A1 adds one
   session `mode` (`diagnostic`) to `Practice.start` and `Practice.next` that **chooses** items with the existing `_adaptive_pick` (and `ability.choose`);
   answers go through the unchanged `answer` and `learning.observe`.
4. Anything that writes `learning_events` or `mistakes`: only `learning.observe`, `learning.attempt` and `learning.record_repair` may. New code never
   inserts into those tables. The demo hand-off (C2) therefore writes to its own table and never to the ledger, so it cannot be independent mastery evidence.
5. `/v1/learning/mistakes/{mid}/repair` (`api.py`): called as it is; the first-session win reads its result, it does not re-grade.
6. Guided answers (`guided.py`, hints, "reveal"): remain `independent = 0` / uncounted; the win page never converts them to mastery.
7. Funnel outcomes `first_repair_success` and `transfer_success` are **derived by reading** the ledger (kinds `repair` with `correct=1`,
   `attempt:remediation:twin|review|transfer` with `correct=1 AND independent=1`). They are a separate table and never feed back.

## 4. Plan for A1-A6

Server code lives in new `src/prepzy_check/journey.py` (state and read models), `journey_routes.py` (routes, mounted from `api.py`) and
`funnel_events.py` (events and outcomes). One migration (`0024_journey_funnel.sql`) adds three tables; each goes into `erasure.py`, `retention.py`,
the export and the tests (including `tests/test_guardian_gates.py`).

**A1. One adaptive "find your top 5 mistakes" diagnostic.** New practice mode `diagnostic` (10 questions, about 10 minutes at a typical pace; the
student may stop after 5 and see what was found). Item choice: a skill not yet covered in the session first (coverage), then the existing adaptive pick
inside the skill. One diagnostic per exam section per account; an unfinished one resumes. First insight: after 3 answers `GET /v1/journey/diagnostic/{sid}`
returns what was found so far; the app shows it at question 5 (so within about 5 minutes) and the first named mistake is shown as soon as it happens.
Result: up to 5 named patterns from the ledger, ranked by how often they appeared in the diagnostic, then evidence strength; unnamed misses are grouped
by skill and labelled "no single pattern identified". It says "up to 5" and says so when fewer were found. Today stops asking for a baseline: the server
state `needs_diagnostic` is false once a diagnostic exists for that exam or 12 or more answers exist for it. Onboarding step 4 starts the same diagnostic.
Diagnostic answers do not use the daily free practice allowance (one per section, capped at 10 answers), so no one hits a limit inside the first loop.

**A2. First-session win.** `GET /v1/journey/first-win` reads the ledger and returns one stage: `found` (one real mistake, with the student's own answer
and the code's reason), `fixed_once` (a verified repair of their working, or one independent correct answer on a fresh twin), and `next` (a fresh
question and the initial plan). The "before / after" shows the student's own response before and after (their answer and the corrected step the code
checked). The page states plainly that one fix is not mastery: mastery needs a delayed review and a different kind of question, as everywhere else. Guided
or hinted answers can never produce `fixed_once`.

**A3. Today next-action card.** `GET /v1/journey/today` returns what to do, why, about how long, which evidence is pending (a delayed review that unlocks
later, a transfer check, a retention check) and three priority skills, each with one plain line and an evidence list behind "See why", all computed from
`attempts` and the ledger. The five quick actions on Today stay.

**A4. My Learning.** `GET /v1/journey/my-learning` answers four questions: what you are struggling with, what you have fixed, what keeps coming back,
what next. Each named pattern is a card with inspectable evidence (timeline of events, distinct questions, episode count). A card is "beaten" only when
the ledger state is `mastered`; a pattern that returns is shown as reopened, with the count. Delight is tied to that moment only: a 200 ms
transform/opacity settle on the card when it becomes beaten (once per card, remembered in `localStorage`), static under `prefers-reduced-motion`,
no confetti, no sound.

**A5. Conversion.** No hard paywall before the first full loop (the diagnostic and the fix loop use allowances that are not the daily practice cap).
`GET /v1/journey/upgrade` returns a prompt only at a value moment (first loop done, a pattern beaten, a due review, a daily limit reached), capped
to once per 3 days per moment, with prices from `billing.PLANS` in the account's currency (region) and only when payments are configured and the CMS flag
`upgrade_prompts` is on. Always: pay once, no auto-renewal, free stays. One free tutor interaction per account, only after the AI cost check
(`ai_cost.budget_status`) and the consent gate pass; the follow-up messages need a pass.

**A6. Funnel events (C3) and the demo hand-off (C2).** `funnel_events.py`: ten events, `funnel_events` table (engagement, pseudonymous subject or a random
`anon_id`) and a separate `funnel_outcomes` table (derived from the ledger, never from clicks). `POST /v1/funnel/events` (anonymous demo events only
with the visitor's explicit opt-in flag; signed-in events adults only). `POST /v1/onboarding/demo-attempt` records one `demo_attempts` row,
idempotent on account plus `sample_id`, after the consent rules, never in the ledger.

## 5. Tests, evidence and risks
- Targeted tests only: `tests/test_v25_journey.py`, `tests/test_v25_events.py`, plus the existing erasure, retention, guardian-gates, claims, doc-consistency
  and the affected e2e files. The full suite is not run by this workstream.
- No model calls and no keys anywhere in this workstream. The first free tutor interaction is tested with the fake tutor.
- Open risks reported for the owner: whether anonymous pre-sign-up demo events (opt-in) are acceptable under the privacy notice; the 10-minute figure is a
  design target (10 questions), not a measured completion time; priority-skill lines are rule-based and provisional until real students exist.

## 6. Status after the owner's additions (17 Nov 2026, 17:56)
A1 now follows the owner's instruction 1 and 2: the onboarding five questions are stage 1 of ONE 12-question adaptive baseline;
a provisional first look appears after question 5 with the repair moment ("Fix my first mistake", then back to the rest) inside
the sequence; Today has no separate baseline prompt and only resumes an unfinished baseline; the 20-evidence-check threshold
is unchanged. The "top 5" wording is retired from the UI. Items A1-A4 and the acceptance e2e are built; A5 and A6 are owned by r5c.
Features behind flags (Checker V2, Transcription V2, handwriting repair, photo-check allowance, full mocks) are not advertised by any
text added here. The earlier plan text above about a 10-question set and A5/A6 is superseded by this section.

## 7. Owner revisions of 18 Nov

Applied on this branch: "Finish your baseline (N left)" on Today and My Plan (same assessment, resumable); provisional
insight after question 5 labelled "likely"; one onboarding question per screen with a visible "why we ask" and optional
goal fields; next steps when Check my working cannot judge a line; recent progress on Today; plain language, 44 px tap
targets and a red-pen loader/focus motif. No checker, mastery or evidence change.

## 8. Round 5 completion, Part 0 (acceptance blockers), 18 Nov 2026 (helper r5app)

| Item | What shipped | Where | Tests |
|---|---|---|---|
| 1. One pricing decision | Onboarding `welcomePass()` and the pricing page both call `/v1/upgrade/decision` and render through one function (`decisionPlans`). A buy button is drawn only when `payments_ready`; otherwise the screen says payment is not open and offers "Keep going free". `/v1/plans` is no longer called by any student screen. | `web/app.html` | `tests/test_v25_acceptance.py` (64-cell matrix: region x flags x plan x payment, plus the shared-renderer check); `tests/e2e/test_e2e_onboarding.py` |
| 2. Demo pack in the build, failing closed | `scripts/build_site.py` writes `web/site/demo_pack.json` (the code-proven pack from `demo_pack.py`; `built_at` is kept while the content is unchanged so `--check` stays stable). `POST /v1/onboarding/demo-attempt` answers 503 `demo_unavailable` and writes nothing when the pack is missing. No public page claims the demo is live. | `scripts/build_site.py` (about 15 lines), `commercial_routes.py`, `errors.py` | `test_v25_acceptance.py`: the build contains the pack, the file on disk equals a fresh build, every accepted sample id belongs to it, an outside id is refused, missing pack gives 503 and no rows |
| 3. Honest first five | All five right: provisional card says "no clear weakness has been identified yet" and that further questions give a broader picture; no pattern invented. Two or fewer right: calm wording, no pattern named from a single answer (a pattern needs two sightings; single ones become "answers to look at again" by skill); the repair moment stays available as "Look at one question I missed". Server field `first_five` (`all_correct`, `mostly_wrong`, `mixed`) and `can_fix_first`. Mixed sets are unchanged. | `journey.py`, `web/app.html` | `tests/test_v25_journey.py` (three new tests) |
| 4. Server-authoritative onboarding | New table `onboarding_state` (migration 0028), `GET/POST /v1/journey/onboarding`, only moves forward, server wins; a device value (`legacy`) is accepted only when the server has no row. The `pz_onb_<id>` localStorage flag is no longer written; it is read once, handed over if the server is empty, then deleted. Erasure, export, retention line and guardian-gate classification added. | `journey.py`, `journey_routes.py`, `0028_onboarding_state.sql`, `erasure.py`, `retention.py` | `test_v25_acceptance.py` (second device, cleared storage, forward-only, legacy rule, erasure and export, no localStorage write); `test_erasure.py`; `test_guardian_gates.py` |
| 5. My Learning on mobile | At 640 px and below: "Work on these first" (the top three open patterns, returning ones first), the next action, then "See all history" (a button with `aria-expanded`) revealing the four questions and the skills table with every card's evidence. Wider screens are unchanged. | `web/app.html` | `tests/e2e/test_e2e_journey_r5.py` (360 and 430) |
| 6. Flags stay off | No flag, default or setting was touched. | none | the existing flag and claims tests |
| 7. Privacy, demo hand-off | The site's `prepzy.demo.v1` record (six fields, no free text) reaches the app by the `#demo=` fragment or by storage; the app validates it, removes the fragment from the address bar, and posts it once to `/v1/onboarding/demo-attempt` only after sign-up; the server answers 403 until the consent rules are met, so the record waits in the browser. `demo_start` and `demo_complete` are written by the server at that moment, never as anonymous pre-signup events. Onboarding pre-selects the demo's exam and says the demo is not counted as the student's own work. | `web/app.html` (`demoClean`, `demoHandoff`, `demoFromFragment`), `demo_attempt.py` | `test_v25_acceptance.py`, `tests/e2e/test_e2e_acceptance_r5.py::test_demo_handoff...` |
| 8. Full verification | Not run here: the lead runs the CI stages. Targeted results are in the final report. | | |

### Client-side storage audit (item 4)
Every browser storage key the student app writes, and who is authoritative:

| Key | Storage | Authority | Status |
|---|---|---|---|
| `pz_onb_<id>` (setup stage) | localStorage | server (`onboarding_state`) | no longer written; one-time read, hand-over, delete |
| `pz_token`, `pz_refresh` | localStorage | server session | needed to stay signed in |
| `pz_exam`, `pz_exam_acct` | localStorage | server (`goals`, account exam; the account exam wins on a new device) | UI convenience: which section is open |
| `pz_theme`, `pz_off`, `pz_cat` | localStorage | UI preference; `pz_off` and `pz_cat` are caches of `/v1/platform` refreshed on every load | UI only |
| `pz_tour_<id>`, beaten-card keys | localStorage | none | UI only (a first-run tour; a one-time settle animation) |
| `pz_new`, `pz_resume`, `pz_draft_w`, practice queue, ink, photo and ask keys | sessionStorage | none | tab-scoped drafts and routing |
| `prepzy.demo.v1` | sessionStorage, localStorage only if the visitor ticked the box | server, after consent | removed after a successful hand-over, a refused (422) record, or "Forget it" |

Nothing in this list decides what the student is told about their learning; those states (baseline, repair, beaten,
next action) come from the server.

## 9. Part 2: app polish

### Abstain moment (item 1)
Checked, not changed: when the checker cannot judge a line, `abstainPanel` always offers three next steps (confirm or edit and
re-check the lines, try a similar question, ask Prepzy), each at least 44 px. Typed, photo and handwritten working arrive in the
same panel. Covered by `test_check_that_cannot_judge_a_line_always_offers_a_next_step`; screenshots `final_abstain_*`.

R7 step 4 adds the second state. When the checker can prove the working wrong (the final answer fails the verified key) but cannot locate a
line, `noLinePanel` says "I can't pin down the line", does not circle a line, and offers compare with the worked steps (or edit and re-check when
there is no solution), try a similar question and Ask Prepzy about this, each at least 44 px. The analytics event `no_line_found` (`action`: shown,
compare, similar, ask) is the existing client-event path (`POST /v1/events`), enums only, adults only. `tests/e2e/test_e2e_noline.py` covers it at
360 (light) and 390 (dark); the demo mirrors it for the "can't pin down the line" sample (`tests/e2e/test_e2e_demo_home.py`).

### First session on a phone (item 2)
`tests/e2e/test_e2e_phone_audit.py` walks sign-up to the first look and the found mistake at 360 and 390 px and writes
`reports/round5/app_screens/phone_audit_360.json` and `_390.json` with every step. Measured, after the changes: 23 taps and
5 typed fields (name, email, password, birth year, target score), 0 to 1 scroll to reach a control, about 6 seconds of
machine time (not a human time; a person reading five questions will take several minutes, and the five-minute target for the
first honest insight is a design target that real students have not yet confirmed).

Every extra tap, scroll and wait found, in order of cost:

| # | Friction | Cost | Action |
|---|---|---|---|
| 1 | After each baseline answer, the verdict was followed by up to five side actions (check my working, fix now, talk it through, solve step by step, ask Prepzy) pushing "Next question" below the screen | a scroll on every one of five questions | fixed: Next follows the verdict; the side actions sit in one "More for this question" fold during the baseline |
| 2 | The provisional first look appeared below a long feedback block at question 5 | a scroll and a search for the button | fixed: the card scrolls into view (instant under reduced motion) and its heading takes focus |
| 3 | The sign-up button sat below the fold on a phone | a scroll before the first conversion | fixed: the button is sticky at the bottom of the screen on phones |
| 4 | "I'm stuck" stayed after the answer was checked | a dead control in the baseline | fixed: removed in the baseline after checking |
| 5 | The header said "About 12 minutes left" at question 1, against the five-minute target | a perceived wait | fixed: stage 1 says how many questions remain to the first look |
| 6 | Today said "find your top 5 mistakes in about 10 minutes" (retired wording) | a wrong promise | fixed: "start a short baseline" |
| 7 | Three setup screens (target, date, hours) | 3 taps and 3 waits | kept: each is optional (one tap to skip) and owner-approved as one question per screen |
| 8 | "Your plan is ready" before the baseline | 1 tap and a read | kept: it is where the goal is confirmed and the baseline explained; owner decision if it should be removed |
| 9 | Answer, Check, Next per question (3 taps x 5) | 15 taps | kept: Check is how the answer is graded; no auto-advance, so the student sees the verdict |

Limits of this audit: it counts a scripted walk in headless Chromium on a fast machine. It does not measure reading time,
hesitation or confusion; that needs the Part 3 student sessions.

### Resume (item 3)
A baseline left at question 4 is the same assessment after a reload: Today and My Plan say "Finish your baseline (9 left)" and
the button opens question 4 (`test_baseline_left_at_a_question_resumes_there_after_a_reload`, 360 and 390). No second assessment
is offered anywhere.

### Accessibility (item 4)
The result list in "Check my working" is an ordered list with a label; each line speaks its number and verdict ("Line 2,
proven wrong, circled in red") and the proven-wrong line carries `aria-current="step"`. The drawn tick and red-pen circle are
`aria-hidden`, never the only signal. Every focus ring, including inputs, is now the 3 px red pen outline (it was purple on
inputs). The baseline's tab order is verdict, Next, then the side actions; focus moves to Next after a verdict and to the
first-look heading when it appears. Reduced motion: the pen loader is a static ring, scrolling is instant. Tests:
`tests/e2e/test_e2e_a11y_r5.py`. Not done: a screen-reader session with real assistive technology; only the markup and computed
styles were checked.

### Copy (item 5)
"95% range" became "likely range" in student screens (Progress, My plan, My learning); "Practice estimate from item response
theory" became "Practice estimate from your answers so far" (plan and mock results). Each priority skill on My plan is one
plain sentence ("Needs the most work so far."); the numbers sit behind "See why" with the sentence "This is a practice
estimate, not an official score". No unsupported score language was found in the strings searched.

## 10. Limitations after this build (written list)
1. Part 0 item 8 (full test suite and browser E2E on CI, with durations) has not been run by this helper; only targeted tests.
2. The phone audit is scripted and fast; it counts taps, not time or confusion. The five-minute first insight is a target.
3. For a mostly wrong first five the repair moment stays available ("Look at one question I missed") and the first-win page
   still labels its pattern "likely". Whether that conflicts with "no misconception named from one answer" is an owner decision.
4. The demo pack has 13 samples; the site that plays it is helper r5b's and awaits owner approval. The app side of the
   hand-off is built and tested, but no real visitor has used it.
5. The demo record is carried by a URL fragment and storage. A visitor who signs in on another device, or whose browser blocks
   storage, arrives without it; the app then simply starts onboarding as usual.
6. Onboarding stage is forward-only; there is no way to restart setup from the app.
7. A migration number (0028) may collide with another branch's; renumber at merge.
8. Checker V2, Transcription V2, Mathpix and the tutor trial remain off; nothing here advertises them.
9. Screen-reader and real-device testing were not done; screenshots come from headless Chromium.
10. Payment-readiness is read from provider keys being present, not from a live provider check.
