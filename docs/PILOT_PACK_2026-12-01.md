# Prepzy Global pilot pack (1 Dec 2026)

**The one document for the developers and the owner.** It covers why the pilot exists, what is in the build, how to
take it live, how the pilot runs day to day, what counts as success, what is honestly not proven, and what was
deliberately left out. Hosting detail is in `docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md` and
`docs/HOSTING_DIGITALOCEAN.md`; what is done and open is in `docs/PILOT_PROGRESS.md`. Where any older document
disagrees with this one, this one wins; `docs/VISION.md` wins over everything.

---

## 1. Why the pilot exists

**The one question:** after a student makes a mistake, does Prepzy measurably increase the chance they solve a
similar problem correctly next time?

The loop being tested: the student writes or types their working, Prepzy finds the first line it can prove wrong and
names the mistake, gives a fresh similar question, then a delayed review, then a different kind of question. A
mistake counts as fixed only after all three, answered without help.

Anything that does not help answer the question, or fix a bug that stops students reaching the loop, waits until
after the pilot.

**What the pilot can and cannot prove.** Prepzy measures, with a 95% range on every rate: the share of mistakes
answered correctly on the fresh similar question after the fix, on the delayed review and on a different kind of
question, and how often a fixed mistake comes back. There is **no comparison group** (students who make the same
mistake without Prepzy). So the pilot shows whether students succeed after the loop and how reliably; on its own it
does not prove that Prepzy caused the improvement. A randomised comparison would need new code and is not part of
this pilot. With fewer than about 20 testers, call results "early signal", never "proof".

## 2. Rules that never bend

1. **Code decides what is correct.** Models draft, read handwriting and explain; they never set an answer key or a
   verdict (`docs/DEVELOPER_RULES_AND_HOSTING.md`).
2. **Fail closed.** If the checker cannot prove a line is wrong, it says so ("take another look") and circles
   nothing. Never "fix" an abstention by guessing.
3. **No claim without a measurement.** Public copy goes through the claims guard (`marketing_copy.py`). No
   percentages, score gains, "guarantee", "official" or "best". Pilot results are published only once measured,
   with their ranges.
4. **Advertise only what is switched on.** Handwriting, Checker V2 and pen repair are always described as limited.
5. **Only SAT Math, GRE Quant and GMAT Quant are open.** Keep the three exams' data apart when reading results.
6. **Minors:** students aged 13 to 17 use AI features only with a guardian's consent recorded in CMS > Pilot
   consent (D38). Possible minors are never counted in the loop numbers.
7. **Secrets** live only in the server's `.env` (chmod 600). Never in git, chat or email.

## 3. Owner decisions in force

| Decision | What it means for you |
|---|---|
| D37 | Students read plain-language explanations; checks always use the verified originals |
| D38 | Minors: AI features only with recorded guardian consent |
| D40 | In-house pilot. The owner's one-line written risk acceptance replaces counsel sign-off. Two handwriting answers from Aitemir (questions 3 and 4) are **assumed**: uncertain lines show Mathpix's reading only, and a line only the vision model saw is not offered. To be confirmed with him |
| D41 | **No site password for anyone.** No Caddy `basic_auth`. Anyone with the address can sign up after confirming an email |
| D42 | **The OpenAI and Mathpix keys are not rotated, now or later.** They were pasted into chat sessions, so treat them as exposed; the owner accepts that risk. You set provider-side spend limits and alerts |
| D43 | **The whole freeze brief is built before the pilot**, with the 1 Dec code-review fixes. The freeze tag points at that completed build. Nothing from the brief was left out; what remains needs people (section 7) |

All decisions in full: `docs/OWNER_DECISIONS.md`.

## 4. What you deploy

- **Build:** tag `pilot-freeze-2026-11-30` on `main`: the completed build of 1 Dec (D43). Use the single final export
  `prepzy-global-pilot-20261201-<sha>.zip`, or the `.bundle` of the same name (`git clone <bundle> prepzy-global`;
  it carries full history, the tag, and the preserved branch `wip-gre-qc-sat-skills-2026-12-01`, which is not part
  of the build).
- **Checked on 1 Dec** on a clean copy of the completed build: the full fast test tier and every browser test pass
  (section 7 has the exact numbers and what was not run).
- **Database:** migrations 0001 to 0034 run with the normal `migrate` step. New since 30 Nov: 0031 daily check
  counts, 0032 "this verdict looks wrong" reports, 0033 CMS override approvals, 0034 counts per exam. Nothing manual.
- **Freeze:** from here only changes the owner approves go into `main`. Everything else goes on a branch and waits.

## 5. What is in the build (every freeze-brief item, verified in the code)

| Item | State |
|---|---|
| M1 pen pad: eraser, undo/redo, finger scrolls and stylus draws, autosave | Done; stylus fix tested with simulated events only |
| M2 a line only one handwriting reader saw is never accepted silently, also when a reader is down | Done (D40 assumption) |
| M3 Pilot metrics: handwriting friction, outcomes by input mode and exam, the loop; adults only; each group under 5 students hidden unless the Owner turns on the pilot setting | Done |
| M4 "This verdict looks wrong" on every check result, listed in Pilot monitor | Done |
| S1 shorter first run (about 6 screens to the first caught mistake), resend email link, new-tab verify | Done |
| S2 no double send to the checker; cost of unparseable replies; Mathpix cost per student | Done |
| S3 phone tabs Today, Practice, Mistakes, Me with "Check my working" in the middle; Mistakes is one page (To fix, What I learned, History); old links still work | Done |
| S4 maths formatting in Ask Prepzy replies | Done |
| S5 Today says why, which skill, current mastery (or "no answers yet") and what is at stake; no promised gains | Done |
| S6 whole-page handwriting review (Mathpix reading, one confirm; a blank unread line cannot be silently dropped) | Done (D40 assumption) |
| T1 CMS: override approvals in the database; maths, figures and tables in preview; held-back items open read-only with the reason; Commercial settings and Checker V2 screens (Owner, audited) | Done (limits in section 7) |
| T2 next question weighs recent errors, mistake frequency, repairs, delayed reviews, spacing | Done |
| T3 marketing: shorter phone home page, headline "Stop repeating the same maths mistake.", "Join the pilot" line with sign-up, what each plan includes | Done |
| T4 pen sizes, zoom, page thumbnails, lined/grid/plain paper; raw strokes unchanged | Done |
| T5 IELTS/TOEFL Speaking mic waits for AI consent (exams stay "coming soon"); spoken maths ("x squared" to x^2) with a faithfulness test | Done |
| Q1 human difficulty calibration: sample packets, rating form, compare script (no paid calls) | Done; human ratings are optional extra evidence (D39) |
| Q2 content gaps: skills students keep failing and thin coverage listed as "Needed generation" in the CMS; Generate only opens a review batch | Done |
| Abstention by exam and input mode, with ranges | Done |
| Plain explanations shown only while they fit the live item (no stale answer after a CMS edit) | Done |

## 6. Go-live steps (developer), in order

1. Clone the bundle and run it locally once (handover section 2).
2. Host per handover section 3 (DigitalOcean path A, `docs/HOSTING_DIGITALOCEAN.md`), including Caddy and HTTPS
   with **no** `basic_auth` (D41). Start `.env` from `.env.example`. Use the existing OpenAI and Mathpix keys (D42);
   keep `PREPZY_SIGNUP_MODE=verify`; set `PREPZY_AI_DAILY_CAP_USD` and `PREPZY_AI_MONTHLY_CAP_USD` with the owner.
   AiSensy/WhatsApp phone verification is **not needed for the pilot** (leave `PREPZY_REQUIRE_PHONE_VERIFY=0`). In
   `HOSTING_DIGITALOCEAN.md`, skip the WhatsApp/AiSensy parts (the AiSensy key in section 4, the `AISENSY_*` row in
   step 7, checklist row 12), any key-rotation steps (D42: set provider spend limits and alerts instead) and the
   counsel sign-off in checklist row 13 (D40: the owner's risk acceptance replaces it for the pilot).
3. In the OpenAI and Mathpix dashboards, set a monthly spend limit and usage alerts close to the app's own caps.
4. Run `python -m prepzy_check.config check` with the real `.env` until it is clean. It exits 0 even when it prints
   "N problem(s): not ready", so read the output: it is clean only when it reports no problems.
5. Run `scripts/regression.sh full` on the server with `PREPZY_TEST_POSTGRES_URL` set. Anything failing that is not
   explained in `docs/PILOT_PROGRESS.md`: stop and tell the owner.
6. Mail end to end: sign up a test account, open the link, try "Send the link again".
7. Turn the pilot features on (handover section 4, in its order): in `.env` set the model lines
   (`PREPZY_LLM=openai`, `PREPZY_LLM_MODEL=gpt-6-luna`, `PREPZY_UNPINNED_MODEL_ALLOW=gpt-6-luna`, the OpenAI and
   Mathpix keys). Run `scripts/pilot_enable.py` as a dry run, then with `--apply` (handwriting and pad on at 100%
   staged, automatic pause kept, tutor try on). Then set `PREPZY_TRANSCRIPTION_V2=1` in `.env`, restart `app`, and
   run `scripts/verify_providers.py`: it must PASS for both providers. Pilot features use `gpt-6-luna` by the owner's instruction of 30 Nov; this departs
   from the dated-model rule of D5/D20, which still applies to content-generation jobs.
8. Real-device test, about 30 minutes: iPad with Pencil, an Android phone with a stylus, an iPhone camera. On each:
   write on screen, switch the pad to "Finger: scroll" and scroll, erase, submit, get a diagnosis, beat the mistake
   on a fresh question. Send the owner what failed.
9. Two staff accounts with a second factor; one backup restore drill; an uptime check on `/healthz`.
10. As a test student, check that site chat is off (`PREPZY_SITE_CHAT_ENABLED=0`) and the tutor try appears after a
    wrong answer.
11. Tell the owner it is live. Testers are invited only after that.

**Owner, before testers sign up:** the one-line written, dated risk acceptance (D40); guardian consent recorded for
any tester aged 13 to 17.

## 7. Honest status: what is not proven and what could go wrong

None of this blocks the pilot; none of it should surprise anyone.

- **Tests on 1 Dec (Arun's Mac, SQLite):** full fast tier (2,128 passed) and every browser test (193 passed) pass
  on a clean copy of the completed build; details in `docs/PILOT_PROGRESS.md`. Older lint findings (style only) make the lint step say FAIL.
- **Not run on PostgreSQL or Linux** (step 5 is the first run). **Mail not proven end to end** from the server
  (step 6). **Not tested on real devices** (step 8): pen pad, stylus, camera, "Speak a line".
- **The API keys are exposed and not rotated (D42).** Provider spend limits and alerts are the only protection.
- **The site is open to anyone (D41).** AI spending is capped and sign-up needs a confirmed email, but unknown
  sign-ups are possible.
- **Two handwriting decisions are assumptions (D40)**, not yet confirmed by the tester who raised them.
- **Human difficulty ratings are optional (D39):** model calibration replaces the human rating step; the Q1 packet
  (`docs/CALIBRATION_PROCESS.md`) can add extra evidence if raters are available. It is not pending work.
- **Known limits:** held-back items are read-only in the CMS (not listed, not editable until served); prices and
  pass lengths are fixed in code; resuming Checker V2 keeps its paused stage; whole-page review matches edited rows to
  photo positions by order.
- **Some plain explanations show the original wording** (133 solutions, about 7% of wrong-option notes) because they
  no longer match their question exactly. Safe, less friendly.
- **Some tests are timing-sensitive** under heavy parallel load; they pass alone. A failure that repeats alone is real.
- **Not in this build:** the separate question-bank session's unreviewed work (branch
  `wip-gre-qc-sat-skills-2026-12-01`). The build serves 6,893 questions, 3,954 in the three open exams.

## 8. How the pilot runs: testers and length

- **Testers:** adults where possible, SAT Math, GRE Quant or GMAT Quant only. At least 20 active testers, and at least
  5 per exam you want to read separately (smaller groups are hidden unless the Owner turns on Settings > "Pilot: show
  groups smaller than 5").
- **Length:** at least 2 weeks, 3 or more sessions per tester of about 20 minutes. Delayed reviews come due after about
  3 days and the "different kind of question" after that, so a shorter pilot cannot show the full loop.
- **Access:** share the address directly; there is no password (D41).

**What testers do:** sign up (email link), choose the exam, set a goal (optional), start the short baseline. Each
session, open Today and do what it says first. When an answer is wrong, use "Check my working" (type, photo or write
on screen), read the finding, then "Beat this mistake". Come back when a review is due. Tap "This verdict looks
wrong" whenever a verdict seems wrong.

**Moderated sessions** (recommended for the first 5 to 8 testers): `docs/68_STUDENT_TEST_KIT.md` (tasks T1 to T9,
observation sheet, closing questions). Do not teach the product during a session.

## 9. What we watch, and who

| When | Who | Where | What |
|---|---|---|---|
| Daily, week 1 | Developer | CMS > Pilot monitor | New sign-ups (unknown accounts?), "Says wrong" reports, checks the checker could not decide, AI cost per student |
| Daily, week 1 | Developer | OpenAI and Mathpix dashboards | Provider spend matches the app's AI cost page |
| Daily, week 1 | Owner or delegate | CMS > Pilot monitor | Read every "Says wrong" report the same day: real false-wrong, or a misunderstanding? |
| Twice a week | Owner | CMS > Pilot metrics | "Take another look" by exam and input mode; handwriting confirmations, corrections, abandonment; the loop |
| End of weeks 1 and 2 | Owner and developer | Pilot metrics and reports | The readout (section 11) |

**If a correct line is called wrong** (confirmed false-wrong): capture the question, working and verdict from the
report, add a regression test, fix on a branch; the owner approves the fix into `main`. No more testers are invited
until it is fixed. If handwriting misreads repeat, use the automatic pause or pause it by hand (CMS > Feature flags >
row `transcription_v2` > tick "Paused" > Save) rather than changing thresholds.

**Do not change during the pilot** without the owner's written approval: checker thresholds, prompts, models, the
question bank, the marketing site. Note any approved change with its date in `docs/PILOT_PROGRESS.md` so the numbers
before and after can be read separately.

## 10. What counts as success (owner to confirm before the first readout)

Written down now so the result is not judged after the fact:

1. **False-wrong:** zero confirmed cases.
2. **The loop works:** of mistakes taken through a fix, the share answered correctly on the fresh similar question
   without a hint has a 95% range whose lower end is clearly above chance for that question type, and the delayed
   review keeps most of that success.
3. **Fixes last:** few mastered mistakes come back ("returns" in the loop), read with its range.
4. **Students reach the loop:** most testers who make a mistake start a fix, and handwriting abandonment is not the
   reason they stop.
5. **Trust:** "take another look" is not so frequent in any exam or input mode that students give up.

## 11. The readout (end of weeks 1 and 2)

One page: testers active; checks by exam and input mode; each "Says wrong" report and what it turned out to be; the
loop funnel with ranges; returns; abstention by exam and input mode; AI cost per active student; the top three
problems students hit; and a recommendation: continue, fix then continue, or stop. Apply the honesty rule in
section 1.

## 12. Decisions still waiting on the owner

1. Confirm or adjust the success rules in section 10.
2. Confirm Aitemir's questions 3 and 4 (D40).
3. The separate session's question-bank work (branch `wip-gre-qc-sat-skills-2026-12-01`): add it after the pilot or
   between readouts, with the owner's approval and its own tests; then rebuild the site counts.

## 13. Nothing from the freeze brief was left out (D43)

Every item of the 30 Nov freeze brief is in the build (section 5). What remains needs people or the server:
the real-device test, the server test run and configuration check, mail, the owner's
risk acceptance and the success rules.

## 14. After the pilot (follow-ups, in priority order)

1. Whatever the readouts and "Says wrong" reports show first.
2. CMS: list held-back items in Items and allow editing them through the revision and approval flow; edit prices in
   the CMS instead of code.
3. Re-check the plain explanations that show the original wording.
4. Merge the separate session's question-bank work once reviewed.
5. A randomised comparison, if the owner wants proof of cause rather than signal.
6. App store builds, when the owner decides.

## 15. Where things are

| Need | Read |
|---|---|
| Hosting and go-live detail | `docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md`, `docs/HOSTING_DIGITALOCEAN.md` |
| Code rules (checking, chat, handwriting, consent) | `docs/DEVELOPER_RULES_AND_HOSTING.md` |
| What is done, known issues | `docs/PILOT_PROGRESS.md` |
| Product purpose and non-goals | `docs/VISION.md` |
| Owner decisions | `docs/OWNER_DECISIONS.md` |
| Moderated sessions | `docs/68_STUDENT_TEST_KIT.md` |
| Where student data lives | `docs/DATA_MAP.md` |
