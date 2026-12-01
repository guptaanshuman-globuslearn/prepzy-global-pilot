# Handover: Prepzy Global v0.22.1-dev to a new session (Fable 5.2), 17 Nov 2026

You are taking over the Prepzy Global build (SAT, GRE and GMAT maths exam prep). The owner is Arun (GlobusLearn).
Read this file, then `NEXT_SESSION_PROMPT.md`, `docs/OWNER_DECISIONS.md`, `docs/VISION.md` (signed off, D18), `docs/59_CHECKER_V2.md` and `docs/inputs/PREPZY_ROUND4_BRIEF.md`.

## 0. Setting up
- The code is the zip `prepzy-global-v0.22.1-dev.zip` in the owner's folder `Desktop/prepzy-global/Claude outputs/`
  (latest commit `1a226a4`, with full git history). Unzip it into the session workspace and work there.
- **Keys are not in the zip and must never be.** Ask the owner to supply the OpenAI key and the two Mathpix values
  again, and store them only in a file outside the repo (for example `~/.secrets/prepzy.env`, mode 600). Load them
  inside the command (`set -a; . ~/.secrets/prepzy.env; set +a`). Never print, commit, zip or log them. The owner has
  been asked to rotate every key shared so far; use the new ones.
- `PYTHONPATH=src` is needed for scripts and `python -m prepzy_check...`; pytest finds `src` itself.

## 1. Standing rules (owner's, still in force)
1. Secret scan before every commit: `gitleaks protect --staged --redact --no-banner`, then
   `grep -rn "sk-proj" --exclude-dir=.git --exclude-dir=.data .` must print nothing; check any zip with
   `unzip -p <zip> | grep -c sk-proj` (0).
2. Commits: `git -c user.name="Deva Arun Reddy" -c user.email="arun.reddy@globuslearn.com" commit ...`, with no
   co-author or session lines. Push only to `origin` (D24), only after a clean full-history secret scan.
3. Student data may go to OpenAI and Mathpix only with the consent given at sign-up (D19); a possible minor also
   needs the guardian's approval. Build the versioned sign-up consent if it is missing.
4. Models draft, code decides. Label generated content "model-generated, code-verified", never human-verified.
5. Be economical (D20): the cheapest dated model that passes the task's evaluation. Dated model ids only (gpt-6-luna allowed, with the resolved id logged). Every paid job has its own cap (D12) and
   logs each call to `reports/generation/spend.jsonl`. Round 4 has US$352.39 left of US$400; the reserve has
   US$15.25 left. Per-job caps left: harder items and blueprint gaps US$120, canonicalisation and second families
   US$80, independent audit US$40, chat evaluation US$40, checker corpus US$57.14. Checker v2 evaluation is spent.
6. One AskUserQuestion batch per session; a fresh reviewer (a helper agent) at the end of each session; fix what it
   finds before reporting.
7. Honest claims: every number on the site and in the docs comes from code or a committed report; tests enforce
   this (`tests/test_v24_claims.py`, `tests/test_v23_doc_consistency.py`). Update the docs and `CHANGELOG.md` with
   every change.
8. At the end of each session: commit, re-zip (exclude .data, __pycache__, node_modules, *.pyc, .pytest_cache,
   .ruff_cache) as `prepzy-global-v0.22.1-dev.zip`, give it to the owner and write it to
   `Desktop/prepzy-global/Claude outputs/`. Remind the owner to rotate shared keys.
9. The owner prefers polished, formally structured outputs.

## 2. Work queue, in order of consequence (agreed with the owner, 17 Nov 2026)

### Task 1. Run the full test suite (do this first)
Last run 17 Nov 2026 on commit 7c8546f plus docs: 2,614 passed, 0 failed, 15 skipped, 2 xfailed, 1,801 s. Re-run it after
setting up. E2E: 54 passed, 1 skipped (after fixing a hard-coded feature count in tests/e2e/test_cms_ai_settings.py).
`python -m pytest -q -p no:cacheprovider -m "not e2e" tests` (about 27 minutes; run it in the background), then
`python -m pytest -q -p no:cacheprovider -m e2e tests/e2e`. It has not run since the last Session 4.1 fixes; the
138 targeted tests pass. With xdist (`-n 8`) some workers crash on memory; those files pass when run alone. Fix any
failure before anything else. Report the result and the duration.

### Task 2. Retire below-level GRE items and harden the level check
- The level audit (`src/prepzy_check/level_audit.py`, `python -m prepzy_check.tools level-audit`) flags 72 GRE
  Quant items, 3 SAT and 1 GMAT Quant as below exam level. Retire them through the reviewable overlay
  (`bank_gen --retire`, `cartridges/<cid>/retired/level.json`), keeping at least 40 items per skill (MIN_PER_SKILL);
  where a skill would drop below that, list it as a generation gap.
- Close the known weakness: the band is measured from solution lines, so padding inflates it and most items land in
  band 3. Count distinct operations and concepts instead, re-baseline `reports/level_audit/baseline.json`, and keep
  the ratchet test.

### Task 2b. Checker V2 correctness fixes (P0 of the owner's external review, 17 Nov 2026; small, do before Task 3)
Checker V2 is off, so these do not reach students yet, but both are confirmed defects in `checker_v2.py`:
1. **Multiple roots.** `solve_model` skips negative solutions when there are several ("prefer the non-negative
   physical one"). For "x squared is 4" a student answering -2 would be told the answer is wrong. Never drop a root;
   apply a domain restriction only when the question states it (a constraints field the formaliser fills and code
   applies); when more than one value survives, abstain (the question is under-specified for a single key). Tests:
   two roots, a repeated root, a stated domain, absolute value, inequalities, max/min, insufficient constraints.
2. **Repeated numbers.** The parse check compares SETS of numbers, so "2 + 2 = 4" parsed as "2 + 4 = 4" passes and a
   true line is shown as wrong. Use counts (`collections.Counter`): every number must appear in the parse at least as
   often as on the line, and the parse may add no number the line lacks (a restated value, "base_angle = 22", may
   repeat a number). Prefer an equivalence check where possible: the parsed relation, evaluated, must give the same
   result as the student's own expression read by code. Tests: repeated numbers and variables, negatives, fractions,
   exponents, coefficients, a changed operator, reordered terms, formatting variants, one OCR-changed symbol.
Re-score from the reply cache (nearly free) and update `docs/59_CHECKER_V2.md`.

### Task 3. Independent level audit (brief A8 / Session 4.3), budget US$40
The owner asked: "are we sure all the questions in the bank are of SAT, GRE and GMAT level?" The honest answer
today is no: the code audit is a proxy, and a fresh reviewer who solved 53 items by hand found about 9% below or
borderline. Do this:
- Draw a stratified random sample of about 300 served items (SAT Math, GRE Quant, GMAT Quant; by skill and
  difficulty; generated, template and older imported items alike).
- A fresh reviewer agent solves each by hand and judges the level against `docs/content/BLUEPRINTS.md`. A dated
  model may give a second judgement; code compares the two. Record per item: key right, level (below, at, above),
  ambiguity, grammar.
- Report the share below level with a 95% bound per bank in a new `docs/60_LEVEL_AUDIT.md`. Retire or regenerate
  every failing family. Apply the D14 difficulty mix (hard at least 30%, easy at most 25% per skill) and report it.
- GRE quantitative comparison items are the older ones; say how they fare.

### Task 4. Server-side Terms acceptance for SSO sign-up
An SSO sign-up creates an account without a `legal_acceptance` record; acceptance is enforced only by the in-app
prompt (docs/57 review table). Make the server require it (the stale-terms gate `install_legal_gate` in
`consent.py` is the pattern), add the SSO acceptance step, and test it.

### Task 5. Session 4.2: remediation integrity (budget US$80)
Transfer coverage is SAT 80/156, GRE 92/207, GMAT 31/133 (`learning_metrics.transfer_coverage`). Almost every gap is
a generated `gen.*` misconception that exists in one family only. In order: canonicalise duplicate generated
misconceptions (code similarity, then confirmation by a different dated model); add second families so at least 95%
of patterns have a transfer check; where none exists, say "no transfer check" to the student instead of implying
mastery; add ledger property tests and a simulator sensitivity table. See the brief, Session 4.2.

### Task 6. Checker V2 hardening and integration (owner's external review, P1 and P2)
Do this together with Task 5, which overlaps. Never trade the 0-error bar for coverage or localisation.
- **Diagnosis in production:** `Checker._check_v2` does not call `checker_v2.diagnose`. Add it, keep a proven error
  separate from a suspected misconception (with confidence and evidence), and create a misconception record only
  when code reproduces the student's wrong answer.
- **Learning evidence for off-bank checks:** off-bank checks have no bank id and do not reach `_learn_from_check`.
  Add an off-bank evidence record (canonical attempt id, idempotent on retry, input mode, question text under the
  consent and retention rules, checker and rule versions, the proven error, the diagnosis) for typed, photo,
  confirmed transcription and writing pad alike. Weak skill mappings must not raise mastery; guided or hinted work is
  never independent evidence.
- **Remediation:** a confirmed misconception gets a fresh question from a different family that sets the same trap,
  then transfer and delayed retention as for bank items; with no such family, tell the student that independent
  confirmation is not available.
- **First-error localisation (24% today):** check transitions between consecutive lines, keep structure across
  lines, separate OCR or transcription changes from the student's error, return the violated relation as evidence.
  No model reasoning decides correctness.
- **Five separate outputs:** answer correct; each transformation valid; first provably wrong step; possible
  misconception; diagnosis confidence.
- **Evaluation:** keep the synthetic corpus for regression; build an independently labelled set (real consented
  student working when available) split into calibration and a held-out test that is not tuned against. Report
  coverage overall, by exam and by skill, wrong verdicts (false proof), false alarms, abstention, localisation,
  diagnosis, typed vs photo, familiar vs unfamiliar, each with n and a 95% interval. Never present coverage as
  localisation.
- **Real model routing:** a small, capped integration run through `/v1/check` with the routed models, logging
  resolved model ids, prompt and rule versions and validation failures; a timeout or malformed reply must abstain,
  never fall back to an unverified verdict.
- **Activation:** the flag stays off until the P0 fixes, these integrations, a clean expanded regression run and a
  rollback test are done. Then 5%, 25%, 100% as for transcription V2.
  **Built (docs/59 section 9):** staged rollout, reviewed-outcome audit (migration 0028), automatic kill switch, stage gates and
  a rollback test. The flag is still off; the rollout has not started (owner decision D27 and a reviewer are needed first).
- **Acceptance test (the owner's):** a student submits an unfamiliar solution; Prepzy finds the first error it can
  prove, explains the misconception when the evidence supports it, gives a genuinely different question on that
  misconception, and later checks independent success. Demonstrate it end to end and report what is not done.

### Task 6a. Checker v2 coverage (off by default, safe)
Typed coverage is 81.9% (version .14, docs/59 section 4i; it was 75.5% at .13) against the 95% floor (D13), with 0 wrong verdicts and 0 false alarms. Code alone cannot close the rest without trading the safety bar; the next step needs an owner decision (D27). The next steps are in
`docs/59_CHECKER_V2.md` section 4. Its evaluation budget is spent, so ask the owner before any paid re-scoring.
Never trade the 0-error bar for coverage.

### Task 7. Sessions 4.4 to 4.8 per the brief
Marketing chat (D16), practice sessions and the writing pad, CMS, tests and CI, delight and growth.

## 3. Owner decisions since this file was first written (D18-D23 in OWNER_DECISIONS.md)
- VISION.md is signed off. The owner owns all licences. The owner wants every task completed (all of section 2).
- GitHub: `https://github.com/arunreddy1989/Prepzy-Global-Exams` (remote `origin` is set in the zip's git). Ask for
  push access, run the secret scans on the whole history (`gitleaks detect --log-opts="--all"`), then push and turn
  on CI (`.github/workflows`).
- UI kit: `Desktop/prepzy-global/Claude outputs/Prepzy_Previous_UI_Kit.zip`. Earlier copies were truncated; stage it
  and check it opens before using the logo folder (O2/O3).
- Release blocker: 9 of 20 in-scope benchmark slices fail on abstention (above 15%). The fix is engineering (a
  key for more off-bank cases, using Checker v2 with the keys), not a lower gate; the owner has been asked for a
  spend cap for it.
