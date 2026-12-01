# Prepzy Global – next build (FINAL): close Round 5, prove the first-wrong-step promise, start real-student testing

## Where we are (v0.22.1-dev, 18 Nov 2026 working tree)
Built: continuous baseline, first win, Today next action, My Learning, one pricing decision, server-owned
onboarding, demo pack in the site build (failing closed), demo hand-off, funnel events and CMS commercial view,
landing prototype v2, student-test kit (docs/68), thresholds sheet (docs/69, blank), Checker V2 .15 (flag OFF).
Not earned: Round 5 acceptance (fast stage 3 failed / 1648 passed; no full suite or browser E2E on file), landing
approval, a push to GitHub, any real-student evidence, and the owner decisions at the end.

Key finding (from `reports/checker_eval/v2_15_strong.md`): Checker V2 is good at deciding whether typed working is
wrong but weak at locating where. It found the first wrong line in 27.3% of wrong working it judged (828/3,029) and
26.2% of all wrong working with abstentions counted as misses (828/3,166); it named the misconception correctly in
19.3% of labelled cases. When it names a line, precision is about 98%. These are different populations, not a
contradiction (the 10.6% abstention figure covers all typed in-scope submissions, correct and wrong, not only wrong
working); the metric dictionary below makes every denominator explicit. All figures are from synthetic,
model-written workings: a regression measure, not proof of real-world reliability.

Purpose of this build: (1) fix and prove Round 5, (2) measure first-wrong-step identification properly and improve
it without loosening any safeguard, (3) get independent human labels and real students. No exam or content expansion.

## Read first
docs/67, docs/68, docs/69, docs/OWNER_DECISIONS.md (D24–D27a), docs/SESSION_STATE.md, docs/59,
reports/checker_eval/v2_15_strong.md and `_rows.jsonl`, reports/round5/*, reports/level_audit/.
Marketing HTML is generated (scripts/build_site.py, site_home.py, site_content.py): edit the generator and claims
registry, never the output.

## Guardrails (unchanged)
- Open sections only: SAT Math, GRE Quant, GMAT Quant. GMAT Data Insights stays hidden, "coming soon" (D15).
  No new exams or categories. Content freeze: no English-section, verbal, DI or seed work and no new English spend
  in this build.
- Do NOT loosen correctness safeguards to raise coverage or recall. Code decides verdicts; the checker abstains
  when it cannot establish what happened. No mastery or evidence-integrity changes.
- Checker V2, Transcription V2, Mathpix and the tutor trial stay OFF and unadvertised.
- No internal terms or file paths in public or student copy. No anonymous pre-signup tracking.
- New student tables need erasure, retention, export, migration and guardian-gate tests.

## Work order (do in this order; each step must finish or be reported blocked before the next)
1. **Fix the three failing tests at the root (do not weaken them).** The Round 5 test that every demo sample belongs
   to the site build; `test_every_env_var_the_code_reads_is_registered`; `test_no_orphan_generated_english_files`
   (register `cartridges/sat_rw/generated/seedgen2026.jsonl` with the builder or move it out; record, don't delete).
2. **Full suite and browser E2E.** Run the full test suite and browser E2E at 360, 390, 430, 768, 1024 and 1440 on
   CI. Report results and durations per stage. No acceptance claim from the fast stage or targeted runs. Also:
   commit or archive the uncommitted files in the seedsat, seedgre, seedgmat, t5 and r5app worktrees; review and
   merge r5b; keep engsgre and enggmat on hold; prove the demo journey on the production build (demo, hand-off,
   sign-up and consent, onboarding pre-selected, no repeated diagnostic, same pricing decision, failing-closed case).
3. **Baseline for the live checker.** Checker V2 is off, so the pilot meets the current typed checker. Produce the
   full metric set below for that path first, then for V2 for comparison. This must exist before the pilot.
4. **No-line-found experience (P0 for trust).** When the checker can say the working is wrong but cannot locate the
   line, show the verdict it can prove, say plainly "I can't pin down the line", then useful next steps (compare
   your lines with the worked steps, try a similar question, ask the tutor). Never a dead end; log the event.
   Mirror it in the demo with the "can't prove this one" sample. In the same step, make claims conditional: audit
   hero, FAQ, demo, app and pricing copy for "finds the first wrong step" and "names the mistake"; use "the first
   line it can prove false"; publish measured rates and their limits on How-we-verify; demo stays "recorded example".
5. **Critical consent, accessibility and mobile UX.** Demo card progressive reveal (one stage at a time, stable
   height; the save-and-consent panel appears only after "Save this as my first attempt"); contrast, tap targets
   (44 px) and reduced motion in light and dark at 360 and 390 for the landing page and student screens already
   captured; confirm the sticky-nav overlap in the 1440 capture is a screenshot artefact or fix it; viewport
   screenshots (not stitched) at the six widths for the approval pack.
6. **Visual polish (last).** A small handwriting-style font or inline SVG for "Here it goes wrong." (about 20 KB or
   less, `font-display: swap`, re-measure Core Web Vitals); investigate reducing page length (about 11,850 px at
   1440, 16,800 px at 390). A roughly 25% cut is a usability target to investigate, not an acceptance criterion.

## First-wrong-step benchmark and metrics

### Metric dictionary (use these exact definitions everywhere)
| Metric | Definition |
|---|---|
| First-line recall | Correctly identified first errors / all eligible actual first errors |
| First-line precision | Correctly identified first errors / all first errors predicted |
| Misconception accuracy | Correctly named misconceptions / adjudicated misconception predictions |
| Abstention rate | Abstentions / all eligible submissions |
| Verdict accuracy | Correct verdicts / all submissions with a verifiable verdict |
Always state the numerator, denominator and eligible set. Report two views side by side: (a) end-to-end across ALL
wrong submissions, unreadable and unsupported cases included (abstentions count as misses); (b) the "supported,
readable" subset where line identification is possible. Never quietly drop unreadable or unsupported cases from (a).
Freeze the definition of "supported" before evaluation and report what share of all wrong working it covers, so the
subset cannot be shrunk to flatter the result.

### Error taxonomy (four levels, applied to every case where the first wrong line was not found)
1. Input problem: unreadable, transcription error, incomplete working, typed vs handwritten.
2. Mathematical error: arithmetic, sign, transposition, distribution, conceptual, wrong formula, logical reasoning.
3. Checker outcome: correct line, WRONG line identified, no line identified, abstained, incorrect verdict. "Wrong
   line identified" is its own outcome, separate from "no line found".
4. Misconception identification: correct, incorrect, none identified.
Split by exam, family and input type. Report only at first; no checker changes until the baseline is complete.

### Targeted improvement (after the baseline)
Only where code can prove the line. Acceptance bar for any change: zero observed wrong verdicts and false alarms with
the same or tighter upper bounds; first-line precision stays at or above about 98%; abstention preserved whenever
verification is insufficient. Never trade precision for recall.

### Initial release gates for first-wrong-step claims (proposed product thresholds, not industry standards)
| Metric | Minimum |
|---|---|
| First-line precision | 98% |
| First-line recall, supported and readable wrong working | 80% (aim for 90% over time) |
| Recall per exam | 75% |
| Recall in each major supported error category | 70% |
| Incorrect accusations in the validation set | none observed, with confidence bounds reported |
| Abstention | preserved whenever verification is insufficient |
These gate public first-wrong-step claims and any wider release, not the closed pilot. Current typed recall is about
27%, so the gap is large. Decision rule: if the gates cannot be met without loosening safeguards, narrow the public
claim (for example "we pinpoint the line when we can prove it") or change the product framing; never loosen safeguards.
Report sample sizes and confidence intervals, not just point estimates.

### Human gold set and the permanent benchmark
1. **Phase 1 (200–300 samples):** two independent human tutors, a written annotation rubric, adjudication of
   disagreements, and reported inter-rater agreement. Include correct workings as well as incorrect (false-positive
   behaviour), correct final answers reached by incorrect reasoning, multiple simultaneous errors, incomplete and
   ambiguous working. SAT, GRE and GMAT represented across families and error types; typed and handwritten evaluated
   separately. Separate training, calibration and held-out data. Relabel the 90-row model-written calibration set.
2. Phase 1 is not certification: even zero errors in 300 independent cases does not establish a 0.5% error bound;
   roughly 600 zero-error independent cases are needed (rule of three). Plan a larger held-out round after Phase 1.
3. **Prepzy First-Wrong-Step Benchmark:** a permanent, versioned, locked suite built from this data. Every checker
   version is scored on the same locked benchmark, plus a newly collected holdout each cycle to detect overfitting.
   The locked set is never used for tuning or prompts. Owner decides budget and labellers.

## Other evidence and content work
- **Production routing for Checker V2.** The best .15 pair (gpt-5.4 + gpt-5.5, 89.4% typed coverage) differs from the
  documented recommendation (mini + gpt-5.4) and from the production model catalogue and docs/59. Prepare a decision
  sheet (cost per check for the strong pair, a mini-first cascade, the cheap pair at 80.0%). Change configuration
  and docs only after the owner decides. Flag stays OFF.
- **Regenerate all level-audit and bank reports** from the current banks (SAT 2,296; GRE 1,832; GMAT Quant 993; GMAT
  generated 590) so no static report shows stale counts; state that audits are the project's own heuristic, not
  expert certification. SAT below-level (about 23%) still needs calibration; add no categories.
- **GMAT subject-matter review** of the 90 new hard questions (nine families). Until reviewed, do not describe
  them to students as exam-level; "hard" and "band 3" are internal labels. Keep formats aligned with the official
  sections.

## Pilot launch (owner recruits and runs; Claude prepares and measures)
Closed, moderated pilot on the live checker, started alongside, not after, the benchmark work, provided steps 1–5 of
the work order are done and consent is in place (guardian handling for under-18s before any SAT session). Tell
students plainly that the system will sometimes be unable to identify the first wrong line. Dry-run docs/68 on
fixture data first; confirm the ten funnel events and the abstention report on real sessions. Run 12–15 sessions
(SAT, GRE, GMAT) against thresholds signed in docs/69; feed consented sessions into the gold set. Measure repair
success, fresh-twin success, delayed retention and day-7 return separately from engagement. Stop and review if
students repeatedly hit a dead end.

## Ship path
Local gitleaks full-history scan first; never write tokens into files or the remote URL. Push the base branch to the
D24 repository, then the helpers to be merged; separate environment-only CI failures from real ones; branch
protection (lint, fast, standard, postgres, e2e, audit, docker); staged deploy with all flags off; rotate shared keys.

## Owner decisions needed
1. D26 English spend: no new English spend in this build. Handle the already-recorded US$25.45 separately
   (accept or reject retrospectively); total spend so far is US$258.18 of the US$400 D12 pool.
2. D27/D27a: confirm the 99.5% reading (accuracy bar, not typed coverage); cascade costing; whether a right final
   answer with unread lines may count as correct. Recommendation: not before the pilot; if ever built, show it as
   unverified, never as fully checked.
3. Production routing decision for Checker V2.
4. Budget and labellers for the gold set; an independent GMAT reviewer.
5. Confirm or adjust the proposed release gates; fill in and sign docs/69; approve the landing prototype;
   beachhead audience and traffic channels.

## Done means
- Failing tests fixed; full suite and browser E2E pass at six widths with results and durations attached; no work
  left on no branch; demo journey proven on the production build including failing closed.
- Live-checker baseline and V2 comparison reported with the metric dictionary, both views, and the four-level
  taxonomy; any improvement meets the safeguard bar; claims match measured numbers; no-line-found state shipped.
- Gold-set Phase 1 plan with rubric, labellers and inter-rater method approved; benchmark structure defined and
  locked; routing decision recorded; level-audit and bank reports regenerated.
- Approval pack delivered; owner decisions recorded; repository pushed with a green first CI run (or
  environment-only failures listed); keys rotated; pilot dry-run complete and sessions scheduled.
- Remaining limitations listed.

## Non-goals
New exams or categories, English-section or seed work, GMAT DI or verbal expansion, enabling Checker V2,
Transcription V2, Mathpix or the tutor trial, handwriting repair on the pad, cross-device drafts, splitting
app.html, leaderboards, anonymous pre-signup tracking.

## Questions for OpenAI
1. Are the proposed recall gates reachable without loosening safeguards, and is the "narrow the claim" decision
   rule acceptable?
2. Is freezing the definition of "supported, readable" before evaluation enough to prevent subset gaming?
3. Anything missing from the benchmark design or the work order?
