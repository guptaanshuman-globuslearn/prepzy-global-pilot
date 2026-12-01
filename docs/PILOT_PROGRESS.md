# Pilot readiness: progress log

> **FROZEN, completed build (1 Dec 2026): tag `pilot-freeze-2026-11-30`.** The owner had every remaining freeze-brief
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

## Pending fixes and improvements

The earlier list here is obsolete (every item was built, D43). What is still open is under "Known issues at freeze"
above.

