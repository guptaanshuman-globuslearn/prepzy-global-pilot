# Next session: start here (updated 1 Dec 2026)

> **Frozen, completed build (1 Dec 2026, tag `pilot-freeze-2026-11-30`; every brief item built, D43).** Owner-approved
> changes only. Start from "Known issues at freeze" in `docs/PILOT_PROGRESS.md`. Developer document:
> `docs/PILOT_PACK_2026-12-01.md`. No site password (D41); API keys not rotated (D42). Unreviewed question-bank work:
> branch `wip-gre-qc-sat-skills-2026-12-01`.

**Read only these, in order (they supersede the older notes further down):**
1. `docs/PILOT_PROGRESS.md`: what is done and "Known issues at freeze".
2. `docs/PILOT_PACK_2026-12-01.md`, then `docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md`: how the developer hosts the pilot.
3. `docs/OWNER_DECISIONS.md` D37 to D43 (30 Nov and 1 Dec) when the task touches explanations, minors, calibration,
   the freeze assumptions, sign-up, keys or the completed build.

**Working efficiently (owner's request: usage must be lean):**
- Setup is done: `.venv` (Python 3.12), Playwright Chromium installed, git on `main`. Do not re-explore the repo.
- Run only the tests for what you change: `PYTHONPATH=src .venv/bin/python -m pytest -q -p no:cacheprovider -n 6 <files>`;
  browser tests `-m e2e tests/e2e/<file>`; the full fast tier only before an export
  (`PYTHON=.venv/bin/python bash scripts/regression.sh fast`). Node is installed, so the markdown tests run.
- Commit after every finished change; update `docs/PILOT_PROGRESS.md` in the same commit.
- Export for the developer at the end (delete older `~/Downloads/prepzy-global-pilot-*` first):
  `git archive --format=zip -o ~/Downloads/prepzy-global-pilot-<date>-<sha>.zip HEAD` and
  `git bundle create ~/Downloads/prepzy-global-pilot-<date>-<sha>.bundle main`.
- API keys: only as an environment variable on the one command that needs them; never in a file. Paid runs: a
  one-line cost estimate first and a hard `--cap-usd`.
- Prefer one targeted change per turn over broad exploration; use subagents only for wide searches.

**Parallel work:** the separate session "GRE Quantitative Comparison and missing SAT skills" left its unreviewed work on
branch `wip-gre-qc-sat-skills-2026-12-01`; it is not part of the build.

**Next best items:** the real-device test of pen, camera and voice (pilot pack section 6), then the pilot readouts
(pilot pack section 11).

---

# Prompt for the next Claude session (paste everything below the line)

> **19 Nov 2026: start with `docs/inputs/PREPZY_AUTONOMOUS_LIVE_2026-11-19.md`** (owner directives D32 to D36: 95% held-out checker coverage, transcription confirm-before-check, live without a human in the loop), then `docs/inputs/PREPZY_NEXT_5H_OVERRIDE_2026-11-19.md`, `docs/inputs/GO_LIVE_PACK_2026-11-19.md` and `docs/inputs/prepzy_next_5h_claude_instruction_2026-11-19.md`. Where they differ from the Round 4 text below, the 19 Nov files win.

> **New session? Start with `docs/HANDOVER_FABLE.md`** (setup, standing rules, prioritised work queue).

---

You are continuing development of **Prepzy Global** (v0.22.1-dev, branch `feature/content-review-hardening` on top of
`feature/math-transcription`), an exam-prep platform open for SAT Math, GRE Quant and GMAT Quant (`catalog.LIVE`; GMAT Data Insights (D15), ACT, LSAT, IELTS, TOEFL and the English sections are coming soon). Vision, goals and
non-goals: `docs/VISION.md` (D17). Stack: Python 3.11+, FastAPI, SQLite/PostgreSQL, student app `web/app.html`, staff
CMS `web/cms.html`, operator page `web/admin.html`, generated marketing site. Live bank: 6,893 items served in 13
cartridges, 3,954 in the open sections (30 Nov 2026; count with `load_all`).

## Set up (do this yourself)
1. Code: the remote `origin` is the owner's GitHub repository (O1 in `docs/OWNER_DECISIONS.md`); it has not been pushed to. Do not push until the owner gives push access and the local branch is reconciled with it.
2. Read `docs/00_START_HERE.md` (index), `docs/56_SHIP_READINESS.md`, `docs/58_DATASETS_IN_USE.md` (datasets and the
   automatic content review) and `docs/54_MATH_TRANSCRIPTION.md`. Open other current docs only for the area you change.
3. `pip install -r requirements.txt && bash scripts/regression.sh smoke` (20 s). Do not run the full suite at the start.
4. Git: every commit authored by Deva Arun Reddy <arun.reddy@globuslearn.com>, no co-author or session lines.

## Current state (17 Nov 2026, after round 3 of PREPZY_NEXT_STEPS_BRIEF.md)
- Read `docs/57_ROUND3_EXAM_LEVEL.md` (what shipped and the named gaps), `docs/OWNER_DECISIONS.md` (D1-D17) and
  `docs/inputs/PREPZY_ROUND4_BRIEF.md`, which replaces the priorities below for Round 4.
- Release benchmark (`reports/v022_round3_benchmark.md`, 17 Nov 2026): 11 of 20 in-scope slices pass; 9 fail on
  abstention (full table with ACT and LSAT: 27 of 36). Engine `1.0.32-satgre-ref` (`release_record.json`).
- SAT Math, GRE Quant and GMAT Quant banks pass the level audit (`tools level-audit`; ratchet in
  `reports/level_audit/baseline.json`): 233 exam-level families (`src/prepzy_check/families/bank/`) drafted by
  `gpt-5.5-2026-04-23`, verified by code, confirmed by `gpt-5.4-2026-03-05`; below-level items retired by the overlay
  `cartridges/<cid>/retired/level.json` (`python -m prepzy_check.bank_gen --retire`); GSM8K removed.
- Content jobs call dated models only (D5): drafter `gpt-5.5-2026-04-23`, confirmer `gpt-5.4-2026-03-05`, diagnosis
  proposer `gpt-5.4-mini-2026-03-17`. Spend so far: Session 2 US$21.68; round 3 US$116.12 of US$150.
- Consent at sign-up, research-consent export gate, guardian text v2, approved role table, assistant allowance as a
  usage limit, feature flags with the transcription V2 staged rollout and automatic pause, retention checks after
  mastery, replay on a repeated answer, resume of unfinished sets, noisy-learner simulator.
- Learning engine phases 1a and 1b and Session 2 are done; 141 of 155 Session 2 pairs reach mastered (14 named gaps);
  generated misconceptions (`gen.*`) have one family each and stop at "fixed on fresh questions".

## Working efficiently (usage is limited)
- **One theme per session.** Pick one numbered priority below; do not add scope mid-session. New ideas go to the bottom of this file.
- **Full suite once, at the end** (about 10 minutes). During work run only the test files for the code touched; `scripts/regression.sh smoke` between steps.
- **Helpers only for independent work** with a file list each, at most three at a time, each told to commit after every step, to run targeted tests only, and never to run the full suite. The lead merges and runs the full suite once.
- **Write the contract first** (a short section in the relevant doc) before any helper starts; helpers that build against a written contract do not need to read each other's code.
- **Do not re-read large files** (`web/app.html`, `mocks.py`, `app_routes.py`): search for the function, read that part.
- Benchmark gate (`tools benchmark --per-template 150`, 9 minutes) only when `src/engine`, the checker or maths cartridges changed; otherwise CI runs it on main.
- Push to GitHub when a remote exists, so CI does the heavy checks instead of the session.

## Rules that do not bend
Code decides keys, verdicts and scores; models read, explain and converse; fail closed. Every estimate has a range and every rate its bound; no official-score or affiliation claims. Original content, one defensible answer, validators and audit at 0 errors. Consent gate and AI budget on every model call. Nothing reaches students without an author and a different approver. Every new student table goes into `erasure.py`, `retention.py`, the export, a migration and `tests/test_guardian_gates.py`. UI: 360 to 1280 px, keyboard and screen reader, light and dark, reduced motion, one icon family.

## Priorities, in order (Round 4, `docs/inputs/PREPZY_ROUND4_BRIEF.md`; owner decisions D12-D17)
Session 4.0 (blockers) is done and was reviewed; its review fixes are in. Spend cap for Round 4: US$400 (D12).
1. **Session 4.1, Checker v2 (P0).** Corpus builder `eval/checker/build.py` and scorer `eval/checker/score.py`
   (`--v2`). Checker v2 is `src/prepzy_check/checker_v2.py`: two models formalise the question, a model parses the
   lines, code proves each line, otherwise it abstains. Build the full corpus (at least 1,500 working per exam),
   publish the baseline and v2 tables in `reports/checker_eval/`, iterate v2 toward the owner's 95% typed coverage
   (D13) with 0 wrong verdicts and 0 false alarms, then wire v2 into `checker.py` for off-bank questions behind a
   flag, bump the engine version, re-run the release benchmark.
2. **Session 4.2, remediation integrity (P0).** Canonicalise the 345 `gen.*` misconceptions first, then second
   families for transfer-eligible ones (95% per exam); "no transfer check yet" wording; property tests on the
   ledger; noisy-simulator sensitivity table.
3. **Session 4.3, difficulty and audit.** Hard at least 30%, easy at most 25% (D14); blueprint gaps; GRE QC and
   data-interpretation formats; GMAT DI five types (coming soon until it passes, D15); retire or rewrite AQuA;
   independent audit of at least 300 items per exam; second (model) level estimate.
4. **Session 4.4, chat** (stuck-mode hint ladder, learning-state context, chat events, marketing chat per D16,
   evaluation harness). 4.5 history, server-side drafts, writing pad. 4.6 CMS control room and content tooling.
   4.7 test split and CI. 4.8 delight and growth.
Owner still to do: sign off `docs/VISION.md` (D17), send the GitHub URL (O1) and re-send the logo folder (O2).

## Done means
Full tests green; content audit 0 errors; benchmark gate PASS when the engine changed; release notes written (update docs/52 for a patch, docs/53 for a new minor version) and docs/00_START_HERE.md kept accurate; CHANGELOG, version and release_record (with benchmark fingerprint) updated; committed as Deva Arun Reddy and pushed, or a bundle and zip saved in the folder. Then a short note: what shipped, what needs the owner's action, the next 3 priorities.

## Resume point (17 Nov 2026, end of Session 4.1)
- Done: checker corpus (`eval/checker/`), v1 false-alarm fixes (same-question rule, off-bank hold), Checker v2 behind
  the `checker_v2` flag (off), independent review and its fixes. Report: `docs/59_CHECKER_V2.md`.
- D13 not met: typed coverage 77.8% vs 95%, with 0 wrong verdicts and 0 false alarms. Next steps are listed in
  docs/59 section 4 (key helpers for counting/median/primes, named quantities in the parse, a second parser,
  constraints, relabelling noisy rows, the handwriting slice).
- Spend: Checker v2 evaluation US$44.75 of US$40 (reserve draw); `score.py --job-cap-usd` enforces the job cap.
  Re-scoring from the reply cache is nearly free; any prompt change re-calls the models.
- Full suite not re-run after the final edits (weekly usage limit); targeted suites pass. Run
  `python -m pytest -q -p no:cacheprovider -m "not e2e" tests` first (about 27 minutes).
- Then Session 4.2 (misconception canonicalisation, second families, "no transfer check" wording, ledger property
  tests, simulator sensitivity table). Transfer coverage today: SAT 80/156, GRE 92/207, GMAT 31/133.
