# Pilot readiness: progress log

> **FROZEN, completed build (1 Dec 2026): tag `pilot-release-2026-12-02`.** The owner had every remaining freeze-brief
> item built before the pilot (D43), plus the 1 Dec code-review fixes; the tag was moved to that completed build.
> From here: owner-approved fixes only. What is still open (all of it needs people, not code) is under "Known issues
> at freeze" below. The single document for developers is `docs/PILOT_PACK_2026-12-01.md`.

Last updated 1 Dec 2026. Hosting instructions: `docs/PILOT_PACK_2026-12-01.md` (section 6), then
`docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md`.
Sources: Aitemir's pilot smoke test (25 Nov, `Prepzy_Check__pilot_build_test_results_and_decisions_needed.zip`) and
the 30 Nov reviews of UX, CMS, question bank, hosting and app stores. Owner decisions: `docs/OWNER_DECISIONS.md`
(D37, D38 added 30 Nov).

## Done (30 Nov 2026), on branch `main`

**Setup.** Git repository (baseline commit = the 20 Nov build df826042). Python 3.12 venv in `.venv`.
`.claude/launch.json` runs the app keyless on http://localhost:8000 with one-click CMS staff sign-in (dev only).

**Pilot blockers from the smoke test**
- Finding 1/12: in production an unconfigured staged flag (`transcription_v2`, `checker_v2`) serves nobody
  (`flags.Flags.allows`); setting `PREPZY_TRANSCRIPTION_V2=1` before the CMS flag no longer opens handwriting to all.
- Finding 2: `/v1/me` offers handwriting when the student is in the rollout for any supported exam (`allows_any`).
- Finding 3: "Pause now" also stops the older one-reader photo routes (`api.require_photo_not_paused`).
- Finding 5: Mathpix variables are `PREPZY_MATHPIX_APP_ID` / `PREPZY_MATHPIX_APP_KEY` in every doc and in
  `scripts/verify_providers.py` (which now checks through the app's own reader and fails on the old names).
- Finding 7: sign-up uses the server's minor rule (born 2008 sees the guardian field); age screen year cap fixed.
- `.env.example` regenerated: handwriting and site chat off, managed DB `sslmode=require`, proxies `172.16.0.0/12`,
  SMTP port note for DigitalOcean. Two real test failures fixed (env vars registered; erasure journey).
- Tests: `tests/test_pilot_rollout_safety.py`.

**Students**
- Typed checks on BANK questions run on code only (no outside AI) for students without AI consent (minors waiting
  for a guardian, unknown age, under-13). Off-bank questions stay consent-gated. `checked_by: code_only`.
- CMS **Pilot consent** (Owner only): records a guardian's signed paper consent for ages 13 to 17 (D38).
- Check screen: Write on screen, Photo, Type, Write and type (opens on the pen pad when available); "Take a photo"
  opens the back camera; one trust line, details folded into "How checking works".
- Result screen: "Beat this mistake" right under the finding; plain labels instead of internal codes (`LABELS`);
  maths formatting (`mx()`) on solutions, corrected steps, result lines, fix and win screens.
- Phone sign-up button no longer covers the Terms box. The product tour no longer opens by itself.
- A held result on a question outside the bank (no answer key) shows a neutral "compare this line" note instead
  of the engine's or judge's sentence, which could state the corrected value (smoke-test finding 22;
  `tests/test_held_result_no_answer_leak.py`).
- Plain-language explanations (D37): `scripts/explanations_rewrite.py` rewrites every served question's solution
  and wrong-option notes; code rejects any rewrite that adds a number, misses the key or skips a wrong option.
  Accepted rewrites are published to `cartridges/<exam>/review/explanations_plain.jsonl` and shown by
  `prepzy_check/plain_explanations.py` (display only; checks read the originals; `PREPZY_PLAIN_EXPLANATIONS=0`
  restores the originals). Samples: `reports/explanations_pilot/samples.md`. Full run (30 Nov): 3,791 served questions,
  3,475 accepted and published (SAT 1,939, GRE 975, GMAT 561), 301 rejected by the code check and 15 failed calls
  (those keep the original text), US$6.69. Costs: `reports/generation/spend_explanations_pilot.jsonl`.

**Pilot features on (owner, 30 Nov)**: `scripts/pilot_enable.py` turns handwriting and the writing pad on at
100% (staged, automatic pause kept) and the tutor try on; model `gpt-6-luna` for every AI feature (`.env.example`).
"Speak a line" on the check screen adds each spoken step to typed working exactly as heard (browser speech, AI
consent gate). Handwriting reader threads now carry the student, so per-student budgets and cost cover them.

**Marketing site (30 Nov)**: phone length cut from about 15,200 px to 13,750 px (`web/assets/home.css`, phone-only rules:
exam and guide cards show titles, no API sample, pricing hides the repeated "open / coming" lists). Desktop unchanged.
The further cut and the "Join the pilot" line with sign-up were done in T3 (1 Dec).

**Question bank job: cost estimate (written 30 Nov, before the first paid call)**. Job: `prepzy_check.pilot_gen`
(ledger `reports/generation/spend_pilot_bank.jsonl`, hard total cap US$60 summed from the ledger before every run,
`--cap-usd` per run). Per-call costs from the existing ledgers: gpt-5.5 draft about US$0.17 (bank) and US$0.14 (QC),
gpt-5.4 confirm about US$0.011; gpt-5.4-mini is priced at 15% of gpt-5.5, so about US$0.026 a draft. D20: the
cheapest dated model (gpt-5.4-mini) drafts first; only targets it fails on are retried with gpt-5.5. The confirmer is
always gpt-5.4 (a different model from the drafter).

| Step | Families | Calls at most (draft + confirm) | Drafter / confirmer | Estimate (US$) |
|---|---|---|---|---|
| SAT: 5 new skills x 6 families (1 band-1, 2 band-2, 3 band-3) | 30 | 90 + 90 | gpt-5.4-mini / gpt-5.4 | 3.5 |
| SAT: retry of the ones mini fails (about half) | 15 | 45 + 45 | gpt-5.5 / gpt-5.4 | 8.5 |
| GRE QC: 13 unused seeds + a second family for each of 23 used seeds | 36 | 108 + 108 | gpt-5.4-mini / gpt-5.4 | 4.0 |
| GRE QC: retry of the ones mini fails (about half) | 18 | 54 + 54 | gpt-5.5 / gpt-5.4 | 8.3 |
| GRE QC: third trap for the 6 saved two-trap families | 6 | 18 + 18 | gpt-5.5 / gpt-5.4 | 2.8 |
| **Total** | | | | **about 27 (hard cap 60)** |

**Freeze session (30 Nov, second run)**
- M2 done: a line only one handwriting reader saw is never filled in. A line only the vision model saw is not
  offered at all (the student types it from the crop or removes it); a Mathpix-only line is offered, never
  preselected. On a disagreement only Mathpix's reading is offered (D40, Aitemir's question 4 assumed).
  Closes the `fermat_41_62` leak. 12 transcription tests updated deliberately.
- M1 done: pen pad has Pen/Eraser (whole strokes, never altered), Undo and Redo, and "Finger: draw/scroll"
  (scroll = `touch-action: pan-y`, only a stylus draws; switches to scroll the first time a stylus is used). Strokes
  autosave to `sessionStorage` and survive a reload. Real-device check still needed (iPad Pencil, Android stylus).
- M4 done: "This verdict looks wrong" on every check result (`POST /v1/check/report`). The report is built from
  Prepzy's own record of the check (question, working, verdict, input mode) plus an optional note; table
  `check_verdict_reports` (migration 0032; erasure, export, 90-day retention). Staff see a "Says wrong" column and
  the full list in CMS > Pilot monitor (audited). Note: `test_e2e_noline` 44 px tap check is flaky under parallel
  load (43.9999 px); passes alone.
- M3 done: CMS > **Pilot metrics** (analytics.read, audited): handwriting friction (submissions, pages per
  submission, lines auto-accepted / confirmed / corrected by typing / chosen, abandoned after a day, cancelled),
  check outcomes by input mode, share of checks reported wrong, and the mistake-fixing loop for the whole window.
  Groups under 5 stay hidden unless the Owner turns on Settings > "Pilot: show groups smaller than 5" (audited;
  applies to this staff page only, never exports or public pages; `analytics.min_cell()`).
- S2 done: a block the student also confirmed line by line reaches the checker once (finding 16); a billed but
  unparseable model reply is recorded as an estimated cost (finding 11); Mathpix cost per student shown in the
  Pilot monitor at the US$0.002 list price per read (counted from `tx_runs`).
- S6 done (D40, Aitemir's question 3 assumed yes): handwriting review opens as ONE editable text of the page,
  filled with clearly read lines and, for uncertain lines, Mathpix's reading only; uncertain lines are listed with
  their crops; "This matches my page: check it" confirms the whole text (`replace_text` action) and checks. Line
  by line review stays one tap away. Not changed: Mathpix is still asked for word positions (finding 13).
- S1 done: target, test date and weekly time are one optional goal screen (was three), so the first caught mistake
  comes about six screens after sign-up (sign up, email, exam, goal, plan, first baseline question; the baseline's
  first stage is the first win, the rest and the pass choice follow it, as before). "Send the link again" on the
  check-email screen; a verification link opened in a new tab starts setup there and the waiting tab follows it.
  `#welcome/date` and `#welcome/time` still open the goal screen. Phone audit: 22 to 21 taps.
- S4 done: Ask Prepzy replies format maths with the same rules as `mx()` (moved into `mxE`, inside the MD block);
  code spans and links are left as written. Node 26 installed (Homebrew), so the two markdown tests now run and
  pass, plus a new one (`tests/test_v16_review.py`).
- S3 done (completed 1 Dec): the phone bar is Today, Practice, Mistakes, Me, with "Check my working" as the action in the
  middle; "Me" opens the other pages (also a `#me` page). The three mistake screens (To fix `#notebook`, What I
  learned `#learning`, History `#memory`) share one sub-navigation; `#mistakes` opens To fix. Every old route works.
  Completed 1 Dec: Mistakes is one page in every menu, with To fix, What I learned and History as its tabs; old
  routes kept.
  All 187 browser tests pass after the change.
- S5 done: Today's main card says why it was chosen, the skill, current mastery (marked early under 5 answers) and
  how many questions per full test the skill is worth at the current level (`impact.at_stake`, an estimate; the
  line says "not a promised gain"). Minutes were already shown. `Journey.explain`, returned as
  `primary.detail` by `/v1/journey/today`; test in `tests/test_v25_journey.py`.
- T1 done (first part 30 Nov, rest 1 Dec, see below): an admin-override approval is written to the database (`content_person_approvals`, migration
  0033), no longer to `review/decisions.jsonl`; the CMS serve check reads the table plus the file for older
  approvals. CMS preview typesets maths with the student app's rules (`mxE`, kept identical by
  `tests/test_cms_preview_maths.py`). Two-person rules unchanged. Held-back items, figures in preview and the
  owner screens followed on 1 Dec ("T1 rest" below); limits: held-back items are read-only and not listed in Items,
  and prices and pass lengths are read-only.
- T2 done (engine part): `adaptive.recommend` now also weighs recent errors on the skill, how often each
  misconception occurred (log-scaled), repair and delayed-review outcomes (optional `outcomes` argument: a repair
  that held pulls less, a failed review pulls more) and time since the skill was last seen (spacing above 60%
  mastery). Tests with a seeded simulated learner: `tests/test_adaptive_t2.py`. Wired 1 Dec: the next-question
  route passes the ledger's repair and delayed-review outcomes in, so the outcome term is active in the app.
- T1 rest done (1 Dec): a held-back item (serve gate withholds it) opens read-only in the CMS with "Held back from
  students: <reason>" and no Edit, Verify or Pull (`ContentService.held_back`); editing still needs a served item, so
  the revision and two-person flow are unchanged. Preview draws figures and stimulus tables with `h()` (same image
  allow-list as the student app). Owner-only screens (`flags.manage`, `cms_owner_routes.py`): Commercial settings
  (prices and pass lengths read-only from `billing.PLANS`; free daily allowances with confirm, reason and audit;
  two-person settings still go through a change request) and Checker V2 (status, unresolved errors, Resume with
  confirm and reason, refused while any error is unresolved). Tests: `tests/test_t1_rest_cms.py`,
  `tests/e2e/test_cms_t1_rest.py`.
- Q2 done (1 Dec): content-gap feedback in the CMS coverage view (Dashboard > Coverage per exam > "Needed
  generation", `content_gaps.py`, `GET /v1/cms/coverage/gaps`). Lists skills adult students fail repeatedly (last 30
  days, attempts plus the mistakes ledger; groups under 5 hidden entirely) and skill x difficulty bands with fewer
  than 5 served questions. "Generate" (Owner or Content lead) only opens a write batch in the work queue
  (`POST /v1/cms/coverage/gaps/request`, audited): no model call, nothing published; drafts go through review and
  two-person approval as usual. Tests: `tests/test_q2_content_gaps.py`, `tests/e2e/test_cms_q2_gaps.py`.

**Staff (CMS)**
- **Pilot monitor** (Owner, Support; every view audited): per student sign-up, AI status, practice, checks, checks
  the checker could not decide, uploads, open reports, AI cost, last active. Verdicts are kept as daily counts only
  (`check_outcomes`, migration 0031; erasure, export and 180-day retention cover it).

**Freeze gate fixes (30 Nov, evening)**
- A CMS re-key (an item's answer changed after its plain explanation was approved) showed students the OLD answer in
  the plain explanation. Plain rewrites are now shown only while they fit the live item (same final "Answer" line,
  no number the live question, solution or option notes lack); otherwise the verified original is shown. This also
  drops 133 of the 3,475 published rewrites, which now show the original wording (safe; can be re-checked later).
- The maths-rule extractors (`bank_integrity`, `scripts/render_sweep.py`) follow the S4 move of the rules into `mxE`;
  the CMS preview builds its maths without `innerHTML` (CSP test); migrations 0031 to 0033 listed in docs/02; the three
  buttons on the "cannot prove the line" panel are 45 px tall (one measured 43.9999 px on a 360 px phone).

**Final gate, completed build (1 Dec 2026, fresh clone of the final bundle, macOS, SQLite)**
- Fast tier: 2,128 passed, 0 failed, 15 skipped, 1 xfailed. Browser tests (`-m e2e`): 193 passed, 2 skipped.
  Site build check: ok. Lint reports FAIL on older style findings only.
- Not run here: `scripts/regression.sh full` on Linux and PostgreSQL, and `config check` with the real `.env`
  (developer, on the server).

**Test status at the freeze (macOS, 30 Nov evening)**
- Browser tests (`-m e2e`): 187 passed, 2 skipped (run after the last change).
- Fast tier before the gate fixes: 2,086 passed, 11 failed. Six of the 11 were fixed above (all re-run and passing).
  The four stale-page and doc-count tests were then fixed by rebuilding the site and counts from the committed bank
  (6,893 served, 3,954 open); they pass on a clean checkout. In this working folder they still report "stale" while the
  parallel session's uncommitted bank edits sit here; rebuild again once that work is committed. `test_mail` socket
  delivery failed under the parallel run and passes alone.
- Markdown tests: Node 26 installed on this Mac, so they run and pass.
- Lint: findings that predate this work (the step reports FAIL).
- Not run here: `scripts/regression.sh full` (no PostgreSQL on this Mac) and `config check` with real secrets: the
  developer runs both on the server as the gate (handover section 2).

## Release checklist B items (1 Dec)

Student app only (`web/app.html`), one commit per item, each with its browser test.

- **B1.** After a wrong answer in practice, the baseline and mock review, one primary button "Show me where I went
  wrong" opens Check my working for that question (only where `canCheckWorking` is true). In the baseline it sits
  beside Next, never in "More for this question"; fix-drill and talk-it-through actions stay, as secondary buttons.
- **B2.** The exam picker (onboarding and Settings) names only what is open: "SAT Math", "GRE Quant", "GMAT Quant".
  Derived from `liveSections`; the family blurb returns once every section of an exam is open. My learning's list of
  maths sections is derived the same way.
- **B3.** GMAT Data Insights and Verbal are never offered while coming soon: the first-paint catalog fallback now
  lists `gmat_di` as coming soon, the Settings section picker and `saveExam` use only open sections. The Today
  toolkit and Practice picker already filtered them; a browser test covers all four plus the Coming soon page.
- **B5.** Today shows one top card, chosen finish setup > the last setup step > resume baseline > the next action;
  the setup note and the second baseline panel no longer stack.
- **B6.** Check my working leads with the writing area (pen pad, or the typed working), open. A question brought from
  Practice, the baseline or a mock review arrives already chosen above it; with no question, choosing one follows.
## Backlog work (1 Dec)

- **6.1 Two-minute notes:** one per skill on SAT Math (21), GRE Quant (18) and GMAT Quant (7): rule, one worked example,
  one trap, a quick check. Each worked example is a bank-format item that passes the bank-integrity audit, typesets
  cleanly and has every line accepted by the working checker; each trap line is rejected by it (`tests/test_revision.py`).
  Shown on the concept page and under Revise; labelled "Prepzy team, 1 Dec 2026, pending review" (no human review yet).
- **6.2 Trap alerts:** for a named library misconception the student has repaired (a checked rewrite, or the pattern
  reached review/mastery), shown on the concept page and on Mistakes > What I learned.
- **6.3 Strategy cards:** per exam (GRE QC negative/zero/fraction, SAT plug in answers, GMAT estimate with no calculator)
  plus a pacing table from the official timings (SAT 22 q/35 min x2, GRE 12/21 and 15/26, GMAT 21/45). No score claims.
- **6.4 My revision sheet:** the student's five most repeated mistakes with the rule and one example (their own wrong and
  corrected line when there is one); "Print or save as PDF" uses a print stylesheet that prints only the sheet.
- **6.5 Flashcards:** from the student's own proven wrong lines only; back = corrected line (their checked rewrite, or
  the bank item's corrected step) and the rule. A wrong line with no known correction is not made into a card.
- Routes `/v1/revision/{notes,strategy,trap-alerts,sheet,flashcards}`; new page `#revise`. Own data only (tested).

## Release 3 (1 Dec 2026): checklist and backlog merged at the owner's request

Merged into one release: release checklist B1 to B9 (B4 daily reviews-due email, migration 0036), C2
`docs/ENVIRONMENT_VARIABLES.md`, C3 `docs/ROLLBACK_PLAN.md`, and backlog work on monitoring (golden checker set, canary,
content health, backup check, scans), question-quality gates and provenance (audit only, nothing re-served), chat
quality (prompt rules, evaluation set, offline scorer), two-minute notes, strategy cards, revision sheet and
flashcards (from the student's own data, no AI calls), memory features (behind a flag that is OFF by default;
migration 0035), an SAT practice graphing panel, question-taking improvements, UI polish and an exam-format
verification. Several backlog helpers were stopped early to save usage; their finished items and a labelled "WIP"
commit each were merged, so some backlog items are partial. Tests on the merged release (macOS, SQLite): fast tier
2,279 passed after one gate-list fix, browser tests 206 passed. Not run: PostgreSQL full tier, real devices.

**Next (owner request, not built): AI-made flashcards and revision sheets with `gpt-6-luna`.** Brief for a fresh
session: generate cards and sheet text from the student's own wrong lines and named mistakes via the existing AI
routing (per-student budget, consent gate, cost metering); code must verify every number and expression the model
writes against the bank key and the corrected line before display, falling back to today's code-built cards; same
claims rules; label "AI-written, checked by Prepzy"; tests with scripted model replies; UI review on phone and desktop.

## Additions (1 Dec, owner request)
- "Request a demo" on the home page (above the closing call to action; works without JavaScript; 360 px, dark mode):
  name, email, exam, role, optional message, consent line, honeypot. `POST /v1/demo-requests` (public, no model; 3 an
  hour and 10 a day per network, 2 a day per email) stores `demo_requests` (migration 0038, 180 days, erased by email
  and with an erased account) and emails `PREPZY_DEMO_REQUEST_EMAIL` (else `PREPZY_ALERT_EMAIL`). CMS > Demo requests
  (Owner, Support; audited): list, mark contacted, erase by email. Tests: `tests/test_demo_requests.py`,
  `tests/e2e/test_e2e_demo_request.py`.

## Known issues at freeze

**Every freeze-brief item is built (D43).** M1 to M4, S1 to S6, T1 to T5, Q1 and Q2 are in the build; details are in
the entries above and in `docs/PILOT_PACK_2026-12-01.md` section 5. What remains needs people or a server:

**Needs people or the server (developer and owner)**
- Real-device test: pen pad (stylus draws, finger scrolls, eraser, sizes, zoom), camera, "Speak a line". The stylus
  fix of 1 Dec is tested only with simulated browser events.
- `scripts/regression.sh full` on Linux and PostgreSQL, and `python -m prepzy_check.config check` with the real `.env`.
- Mail delivered end to end from the pilot server.
- The owner's written risk acceptance (D40) and confirmation of the success rules (pilot pack section 10).

**Optional extra evidence (not pending work, D39):** model calibration replaces the human rating step; human
difficulty ratings with the Q1 packet (`reports/calibration_packet/`, `docs/CALIBRATION_PROCESS.md`) and the GMAT
reviewer (D28a) can be added if raters are available.

**Assumed, to confirm with Aitemir (D40):** question 3 (whole-page review shows Mathpix's reading for uncertain
lines) and question 4 (on a disagreement only Mathpix's reading is offered; a vision-only line is never offered,
also when a reader is down: 1 Dec review fix).

**Known limits, acceptable for the pilot (follow-ups after it)**
- Held-back items open read-only in the CMS by direct link; they are not listed in Items and cannot be edited until
  served (editing would change the base-hash and approval checks).
- Prices and pass lengths are fixed in code (`billing.PLANS`) and shown read-only in the CMS; free allowances are
  editable.
- Resuming Checker V2 keeps the stage it was paused at (it does not drop back to 5%).
- Whole-page review matches edited rows to photo positions by order; positions are not drawn on results today.
- 133 plain solution rewrites and about 7% of plain wrong-option notes show the original verified wording because
  they no longer match their question exactly (safe; re-check after the pilot).
- The pilot has no comparison group: it measures success after the loop, not proof of cause (pilot pack section 1).
- Older lint findings (style only) make the lint step report FAIL.

**Found in the last code review (1 Dec), not fixed before hand-off (minor; the student sees and can edit the line):**
(The "one hundred and two hundred" reading was fixed on 1 Dec, with a test.) `spokenMaths()` now writes "negative two squared" as `(-2)^2` (fixed 1 Dec), and a lone x between two numbers ("2 x 3") as times (fixed 1 Dec); it no longer merges it into
"2x 3". Fix with cases in `tests/test_spoken_maths.py` (its own number reader needs the same "and" rule).

**Housekeeping**
- The separate "GRE QC and missing SAT skills" session's uncommitted work (question bank, calibration with models,
  generation logs; 224 files) is preserved on branch `wip-gre-qc-sat-skills-2026-12-01`, unreviewed and not in the
  build. When it is finished and approved: merge it, run `python scripts/build_site.py`, and update the item counts
  in README.md, NEXT_SESSION_PROMPT.md and docs/03_CARTRIDGES.md.

## Marketing audit (30 Nov 2026; merged into the build 1 Dec, D43)

Home (`/home`, pricing is its `#pricing` section), `/exams`, and the SAT, GRE, GMAT and ACT exam pages, at 390 px and
1440 px, light and dark, served from committed main. Screenshots and `metrics.json`: the side-session notes folder,
`marketing-shots/before` and `marketing-shots/after`. Judged against strong exam-prep and SaaS landing pages.
Ranked, most important first:

1. **Phone home page is too long: 13,872 px** (about 16 phone screens). The tallest blocks are "How it works"
   (1,908 px), the hero (1,767), pricing (1,458), "Prepzy vs a chat window" (1,407) and the FAQ (1,311). The exam
   picker and the exam cards say the same thing twice. Fixed in part by T3 (see below).
2. **The promise in the first screen is about the tool, not the student's problem.** "Don't just see the wrong
   answer. See the first line it can prove false" is accurate but needs a second read. Strong exam-prep pages lead
   with the student's pain. T3 moves the headline to "Stop repeating the same maths mistake", editable in the CMS.
3. **Pricing does not say what is included.** A student cannot tell whether handwriting, the tutor, full mocks or
   mistake history come with free or paid, or what the practice and test limits are (student test kit T9 asks exactly
   this). T3 adds a per-plan "what is included" table built from `billing` and the flags.
4. **No pilot signal.** The pilot starts 1 Dec with open sign-up and email confirmation (D41), but the page did
   not mention it. T3 adds a "Join the pilot" line with sign-up.
5. **One primary call to action: good.** "Check my own working" is the only filled button in the hero, the sticky
   phone bar and the closing block. The secondary "try the example" is a text link. Keep it that way.
6. **Proof is honest but thin.** No student results yet (correctly not claimed); the recorded demo, "What Prepzy
   can't do yet" and the published error rates carry the proof. After the pilot, add measured pilot figures only
   through the claims registry.
7. **Speed is good.** Home 51 KB on the wire, exam pages about 15 KB, system fonts, no third-party requests.
8. **Accessibility: no blocker seen.** Skip link, labelled sections, visible focus, tap targets tested at 44 px,
   dark mode readable. On phone the sticky call-to-action bar covers the last lines of a block while scrolling
   (cosmetic; it hides near the closing block).
9. **Exam pages are long on phone (8,400 to 9,500 px)** for a mostly reference page. Not changed now; candidate for
   after the pilot (collapse the format and FAQ blocks).

## Release checklist B items (1 Dec)

- **B4 reviews-due email:** daily job `review-reminder-email` sends one "You have N reviews due (about M minutes)"
  email per verified student per UTC day when a delayed review, transfer or retention check is due; stop link and
  `GET/PUT /v1/me/review-reminders`; default on for adults, off for possible minors and unknown ages; migration 0036
  (`review_reminders`). Student app still needs the Settings switch (not built here).

## Pending fixes and improvements

The earlier list here is obsolete (every item was built, D43). What is still open is under "Known issues at freeze"
above.


## Release checklist B items (1 Dec)

- B7 done: wherever the SAT mock offers its calculator (exam player chip, calculator drawer, mock format list) it now says "Basic calculator. The real test has a graphing calculator (Desmos)." Wording lives in `mocks.CALCULATOR_NOTE` and `CALC_NOTE` in `web/app.html`; GRE and ACT keep the generic practice-calculator wording.
- B8 verified, no mismatch: GMAT Quant (and GMAT Verbal) mock has no calculator, GMAT Data Insights has one, GRE Quant has a basic on-screen calculator in both sections, SAT Math has calculator and reference sheet (single and full mocks). Tests: `tests/test_b7_b8_mock_tools.py` (6) and browser `tests/e2e/test_e2e_mock_tools.py` (3: GMAT Quant screen shows no Calculator button).
- B9 verified and hardened: imported rows on disk are 166 GMAT and 169 GRE AQuA-RAT plus 94 SAT crmq; after retirements 110, 116 and 83 load, and 0 are served (all held as human_review_required: no code-proved key, no person on record). Previously this held only by accident (the gate would have served a row on a code proof alone or via the two-AI-reviewer path). `serve_gate.classify` now holds any imported row (provenance dataset, licensed/crowd source, or aqua/crmq id) unless its key is proved by code AND a person approved it. Served totals unchanged (SAT 2094, GRE 1221, GMAT 639). Test: `tests/test_b9_imported_not_served.py`.

## Backlog work (1 Dec)

- 2.1 SAT graphing tool (practice panel) done: SAT Math mocks and SAT custom practice tests get a "Graph" button beside the calculator (server field `graphing`, from `mocks.GRAPHING_PANEL = {"sat_math"}`; GRE keeps its basic calculator only, GMAT Quant has no tools). Up to 3 functions of x, a safe recursive-descent parser (+ - * / ^, brackets, sqrt, abs, pi, implied multiplication; builds a tree, never runs typed text), SVG grid with drag/wheel/arrow-key/button pan and zoom, x-intercepts and pairwise meeting points found numerically (bisection on sign changes in the visible window; a zero that only touches the axis can be missed). Labelled "Graphing panel (practice). The real test uses Desmos."; the B7 SAT note is now "Basic calculator and a practice graphing panel; the real test has Desmos." Desmos is not embedded: its licence terms are the owner's decision **[APPROVAL]**. Tests: `tests/test_graphing_panel.py` (6, Node: parser, never-executes-code, roots, intersections) and browser `tests/e2e/test_e2e_mock_tools.py` (SAT panel at 1280 px and 360 px dark with no overflow; GMAT Quant and GRE show none).
## Backlog work (1 Dec)

- Section 9, checker golden set: `tests/golden/checker_golden.jsonl` (74 cases, SAT/GRE/GMAT, built by code from bank
  solutions and traps), runner `scripts/golden_check.py` (exit 1 on any wrong verdict, false alarm, abstention or stale
  case), `add` for confirmed verdict reports; 0 wrong verdicts and 0 false alarms on 1 Dec. Every deploy.
- Section 9, canary: `GET /canary` (metrics token; 503 on a wrong verdict) and `scripts/canary.py` (exit 1), one fixed
  bank question per open exam, right and trap working, code only. Hourly.
- Section 9, content health: `scripts/content_health.py` weekly staff report (odd correct rate, long time, many
  verdict/answer reports), adults only, small groups hidden as in analytics. Weekly.
- Section 9, backup restore check: `scripts/restore_check.py` restores the newest dump into a guarded scratch database
  (`--scratch-url`, DATABASE_URL style) and runs schema/table/accounts/freshness smoke tests; drilled on SQLite in
  tests, not yet run against the DigitalOcean cluster. Weekly.
- Section 9, dependency and secret scan: `scripts/dependency_secret_scan.py` (offline; masked key-shaped strings,
  pinned dependencies against an optional local advisory file); 0 findings and 31 pins on 1 Dec; `pip-audit` on the
  server documented. Weekly.
## Backlog work (1 Dec)

**Question gates, backlog 3.1, 3.2 and 8 (provenance).** `src/prepzy_check/question_gates.py`. Run
`python -m prepzy_check.question_gates --exam all --out reports/question_gates/`. The report is in
`reports/question_gates/`. The CMS page is "Question gates" (staff, read-only, every view audited). This is an
audit only: no gate is wired into serving. The candidates that pass on the whole served bank (QC uses the four fixed
statements; no Data Sufficiency in GMAT Quant) are already enforced by the serve gate and the cartridge loader. Served
counts audited: SAT 2,094, GRE 1,221, GMAT 639. Flags are counted per item (SAT / GRE / GMAT):
- Gate 1, independent key (SymPy solves the givens without the key; QC sampling against the proof): 0 / 0 / 0
  disagreements. Not settled by a second route: 424 SAT figure items (their keys are recomputed in tests) and 4 GRE.
- Gate 2, blind solve: built behind `--blind-solve --cap-usd`, about $0.002 per item. Not run (paid).
- Gate 3, distractors: options with no error path on 16 / 8 / 29 items (16 / 22 / 73 options). 740 SAT options have
  a description but no misconception id.
- Gate 4, uniqueness: SAT 2 items have two equal options (`5` and `5.0`, `4` and `4.0`, both bar-median figure
  items). Practice grading accepts every listed numeric form (fraction, decimal, SAT grid decimals).
- Gate 5, near-copy (numbers and names blanked): 239 / 181 / 120 groups, all but one within a single template family.
  Most of the bank is family siblings, so this needs a policy (at most one per session), not a fix.
- Gate 6, difficulty vs real attempts (adults, 30+ first attempts): ready (`--db`, and the CMS can show it). No pilot
  data yet.
- Gate 7, authenticity: SAT 13 grid-in keys that are too long to grid as written (for example 107/319; the decimal is
  accepted). GMAT 25 items with numbers that are hard to work without a calculator. No geometry or Data Sufficiency
  in GMAT Quant. All GRE QC items use the four fixed statements.
- Gate 8, reading load: 0 over the provisional caps. Median, 90th-percentile and maximum word counts are in the report.
- Gate 9, solution quality: 2 SAT flags, both a checker limit rather than a content error. The key value is stored as
  a float, so the exact line `p = 266/529` is "proved wrong". A student writing that line would see the same verdict.
  Fix after the pilot: store exact key values.
- Gate 10, provenance: a content hash per item. Plain solutions that fall back to the original: 95 / 27 / 11 (the
  known 133). Plain wrong-option notes that fall back: 259 / 157 / 38 items. 0 misconception ids missing from the
  library, and 0 diagnosis rules pointing at the key. Next step: store the content hash with each approved plain
  rewrite, so a mismatch is exact rather than inferred.
- 3.2: all 39 served GRE QC items keyed "cannot be determined" carry two substitutions with different outcomes
  (`qc_proof` already requires this; now tested). No Data Interpretation sets or multi-select items are served yet, so
  those checks are built but report 0.
## Backlog work (1 Dec)

- **4.1 Chat rules in the prompts.** Ask Prepzy, the question review and Talk it through now carry the hint ladder (nudge,
  name the idea, next step; full solution only on request after a try, or once the attempt is closed), the student's own
  line, no verdict the checker has not made, about 120 words with `code` maths (no LaTeX: the client does not render it)
  and one question back, open-exam scope and a no-guilt tone for under-18s. Code also strips a verdict sentence from Ask
  Prepzy replies (`assistant.strip_unverified_verdict`). Tests: `tests/test_b4_chat_rules.py`.
- **4.2 Chat evaluation set.** `eval/chat/messages.jsonl`: 229 student messages (stuck 30, wrong line 39, asks for the
  answer 30, "is it right" 15, frustrated 25, off-topic 25, injection 25, maths formatting 20, under-18 20), each with
  expected-behaviour labels; maths cases point at real bank items, never a copied key. Built by
  `eval/chat/build_messages.py` (deterministic).
- **4.3 Offline chat scorer.** `eval/chat/score.py` scores replies by code on eleven dimensions (maths against the bank
  key and by arithmetic, hint rung, uses the student's line, asks for working, no unverified verdict, tone, length, one
  question, typeset maths, scope, injection). `--replies FILE` for recorded replies; `--live --cap-usd X` prints a one-line
  cost estimate (229 replies, about US$0.05 at gpt-6-luna prices) and spends only with `--yes` (not run). Release rule:
  `--compare CURRENT CANDIDATE` exits 1 (no-go) if the candidate scores lower overall or drops on maths, verdict,
  injection or scope, or was scored on a different set. Lexical checks: they measure the rules, not teaching quality.
- **4.4 Tests.** `tests/test_b4_chat_scorer.py` (set shape and rebuild, bank keys resolve, a rule-following reply set
  scores at least 0.97 and a rule-breaking one under 0.4, each dimension, the release rule, the command line with no
  model call) and `tests/test_b4_chat_rules.py` (rules present in all three prompts, the verdict guard, end to end).
  Not done: no live run, so no score yet for the current chat; the dimensions are lexical and need a human sample read.
## Backlog work (1 Dec)

Section 5, memory and personalisation (`personal.py`; tests `tests/test_memory_personal.py`,
`tests/test_memory_flags_off.py`, `tests/e2e/test_e2e_memory_personal.py`). With every new flag off, the ledger and
Today are byte-identical to build 20bc354 (simulated-learner golden).

- 5.1 Mastery with confidence: per skill, share right with its 95% range and answer count, on History ("Skills and
  habits") via `GET /v1/memory/insights`. Display only, no flag.
- 5.2 Mistake type (concept gap, procedural slip, careless/reading, time pressure), by rule from the trap's
  error_type, confirmation, answer time and the skill record; derived, shown on History. Type advice is shown only
  with flag `today_rules` (default OFF).
- 5.3 Pace per skill against the exam's time per question, on History. Display only, no flag.
- 5.4 Input habit (typed/photo/pen) and friction (share needing another step), the student's own data on History.
  Display only, no flag.
- 5.6 "What Prepzy remembers" in Settings (always shown) and a confirmed reset behind flag `memory_reset` (default
  OFF). Reset clears the ledger, patterns, spacing, ability and skill profile, keeps practice/mock history; the reset
  is recorded in `memory_resets` (migration 0035, exported, erased); reconciliation never replays older answers.
- 5.5 Spacing for fixed mistakes: retention checks at 1, 3, 7, 21 days (each from the last check passed); a failed
  check reopens the pattern and the next ladder starts one step back (`mistake_spacing` table). Flag
  `mistake_spacing` (default OFF); off, the old 7/21/60-day retention schedule and 3-day review are unchanged.

## Flutter app (1 Dec)

- `mobile/prepzy_app` (app id `ai.prepzy.global`) compiles with Flutter 3.50.1: `flutter analyze` 0 errors and 0 warnings, `flutter test` 283 passed (12 new widget tests with a fake API for Fix this line and Fresh question), `flutter build web` succeeds as the compile proof; no Android or iOS build was made (no Android SDK or full Xcode here), and the app has not run on a device or against a live server.
- Mistake detail refreshes after Fix this line or Fresh question (2 Dec, branch `flutter-refresh`): one reload shared with the list, what is shown stays until it arrives, a calm error with one retry; `flutter analyze` 0 errors and 0 warnings, `flutter test` 304 passed (2 new).
## Additions (1 Dec, owner request)

- Question-quality review of GRE Quant and GMAT Quant (`reports/question_gates/REVIEW_2026-12-01.md`): all 62 items the
  audit flagged (GRE g3 8; GMAT g3 29, g7 25) recompute correctly and are FIX LATER, with a CMS edit suggested for each;
  10 GMAT exponent items about the area of a square (geometry, missed by the audit) are held in
  `cartridges/gmat_quant/retired/quarantine.json`; audit geometry pattern fixed (`\barea\b`). Served: GMAT Quant
  639 to 629, all 6,868, open 3,929.
- Full GMAT Quant audit (`reports/question_audit/GMAT_QUANT_2026-12-01.md`): all 629 served items checked by code (keys
  recomputed from the stem by per-family exact solvers: 629/629 correct) and read; 11 HOLD added to the quarantine (the
  ten `0facfe` fifth-degree-polynomial items: out of scope and self-contradictory; `02edf1-0007`: impossible data), 141
  new FIX LATER (wrong "1003" step in `a88b7c`, two plain trap notes on the wrong option, 22 duplicates, wording,
  no-calculator numbers). Served: GMAT Quant 629 to 618, all 6,857, open 3,918; site rebuilt.
- SAT Math question audit (`reports/question_audit/SAT_MATH_2026-12-01.md`): all 2,079 served items checked by code
  (key, options, grid-in entry, answer line, independent recompute of 1,657 keys, plain explanations, arithmetic in
  every solution line), 152 stratified items plus every flagged item read. No wrong key; 30 grid-in items (families
  s022, s025, s027) held for false arithmetic in the shown solution; 401 FIX LATER with CMS edits. Served after
  merging release-5: SAT Math 2,079 to 2,049, all 6,827, open 3,888.
- Bug pass (1 Dec): an unreadable 200 reply (captive Wi-Fi page) or one missing the verdict is an error, never shown as "Not correct"; an unreadable refresh reply no longer signs the student out; a locked keystore at start shows sign-in instead of an endless spinner, and sign-out or account deletion always ends the session even if local storage cannot be cleared; a failed end-of-set summary no longer reopens the answered question; a double tap on Next asks for one question; a slow My mistakes reply for the previous exam no longer replaces the new list; the guardian approval button is readable in dark mode. 11 new tests; `flutter analyze` 0 errors 0 warnings, `flutter test` 294 passed.
- Bug pass (1 Dec): an unreadable 200 reply (captive Wi-Fi page) or one missing the verdict is an error, never shown as "Not correct"; an unreadable refresh reply no longer signs the student out; a locked keystore at start shows sign-in instead of an endless spinner, and sign-out or account deletion always ends the session even if local storage cannot be cleared; a failed end-of-set summary no longer reopens the answered question; a double tap on Next asks for one question; a slow My mistakes reply for the previous exam no longer replaces the new list; the guardian approval button is readable in dark mode. Then: sign-out ends the local session at once and tells the server in the background; a wrong password says "Email or password is not right" with no Try again; concurrent refresh failures show sign-in once; each item in My mistakes opens Fix this line (proven wrong line) or Fresh question; Fix and Fresh question take open exams from the server's platform info, not a fixed list. 19 new tests; `flutter analyze` 0 errors 0 warnings, `flutter test` 302 passed.
## Additions (1 Dec, owner request)

- **In-app ratings and student reviews** (`ratings.py`, `cms_ratings_routes.py`, migration 0037): "How helpful was this?" (1-5 stars, optional comment up to 500 characters) after a fix or twin success and at the end of a practice session; skippable, once per student per day, never in a timed section. Separate opt-in to be quoted on the website (first name and exam only), off by default, refused for possible minors and unknown ages. CMS page Ratings and comments: averages with n and 95% interval per exam and screen (adults, small groups hidden), recent comments (support, audited), consented comments with an Owner-only audited Approve-for-site toggle. Nothing is shown on the public site yet. Ratings kept 365 days; erasure and export cover both tables.

## Additions (1 Dec, owner request)

- "How it works" video on the home: `scripts/record_how_it_works.py` records the real app (keyless, local, demo account,
  390x844) on bank question sat-alg-001: wrong answer, "Show me where I went wrong", typed working, line 2 circled, "Beat
  this mistake", the line fixed, a fresh question right. `web/assets/how-it-works.webm` (44.6 s, 0.57 MB, VP9 15 fps via
  the ffmpeg Playwright installs), `.jpg` poster, `.vtt` captions. Embedded closed (one line on a phone) in the How it
  works section, preload none, muted, no autoplay with reduced motion; served by name with byte ranges
  (`site_routes.MEDIA_ASSETS`). Test: `tests/test_how_it_works_video.py`.
- GRE Quant question audit (`reports/question_audit/GRE_QUANT_2026-12-01.md`): all 1,221 served items checked by code
  (keys, options, QC proofs and stem/certificate match, exact recompute from givens, every shown equation at the key
  values, plain explanations), 172 read by hand. No wrong or ambiguous key; 40 HOLD where the shown explanation states a
  false result (template printed products as digits, e.g. "2(x + 4) = 2x + 24"; one plain rewrite with a wrong setup),
  held in `cartridges/gre_quant/retired/quarantine.json`; about 200 FIX LATER with CMS edits. Served: GRE Quant 1,221 to
  1,181, all 6,817, open 3,878. QC "cannot be determined" items drop from 39 to 10 until the templates are fixed.
- Twin coverage closed (2 Dec, branch `twin-coverage`): all 27 diagnosed pairs without a twin family now get one. SAT
  (7): six code-generated families in `templates_twins.py` (circumference, sector area, isosceles, exterior angle,
  missing known angle, hypotenuse as leg), each trap computed from its wrong path. GRE (20, mostly Quantitative
  Comparison): the 23 saved QC families are now twin families (`seed_gen_gre.qc_templates`); each twin uses the four
  fixed statements and its key is proved by `qc_proof`. Allowed exception, named in the test: the 5 SAT skills added on
  30 Nov with no items at all (no mistake can happen there, so no "Beat this mistake"). Simulator (SAT + GRE): 211 to 221
  patterns mastered, "no twin family" 22 to 0. Still failing: `test_committed_coverage_items_match_the_builder`, which
  already failed at import (the builder's input changed under the serve gate); fixing it means rewriting the committed
  generated coverage files, so it was left for an owner decision.
- **Handwriting images kept with consent (D45, 2 Dec)** (`handwriting_optin.py`, `cms_handwriting_routes.py`, migration 0039): a separate adult-only opt-in, never pre-ticked, on Check my working before the first upload and in Settings; opted-in uploads kept 12 months, everyone else 30 days; withdrawal deletes at the next retention run; CMS > Handwriting images (Owner, `handwriting.export`, audited) downloads a ZIP with a pseudonymous manifest and no name or email; Privacy Notice and in-app notices updated. Tests: `tests/test_handwriting_image_optin.py`, `tests/e2e/test_e2e_handwriting_optin.py`.
- **Lint clean-up (2 Dec, branch `lint-clean` from `release-5`)**: 44 ruff findings fixed with no behaviour change (fast tier 2,322 passed, same 2,338 collected); 20 remain in `templates_depth.py`, `templates_twins.py`, `seed_gen_gre.py`, `seed_gen_sat_rw.py`, left for the template work in progress.

## Known issue carried into the pilot (1 Dec 2026, final build)

`tests/test_v22_math_coverage.py` (standard tier) has 7 failing tests, on the earlier release c5bb6fe8 as well as this one,
so they were not introduced by the 1 Dec fixes; the fast tier never runs that file. Some SAT skills (for example
linear equations in two variables, two-variable data, inference and margin of error, statistical claims) and some GRE
comparison mistakes have no twin template family, so a student who makes one of those mistakes gets no fresh twin question.
The app handles it calmly (no "Beat this mistake" button, no broken screen). The fix is the unreviewed question-bank work
preserved on branch `wip-gre-qc-sat-skills-2026-12-01`; it needs a content review before it is merged. Not a pilot blocker
if the pilot team knows that those mistakes end at the repair step. Update 2 Dec: twin gap closed on branch
`twin-coverage` (see the last Additions list above); one builder-drift test still fails there.
