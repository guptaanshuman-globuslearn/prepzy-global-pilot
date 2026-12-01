# Session 2 contract: close the learning loop (16 Nov 2026)

Owner decisions: Session 2 first; OpenAI spend cap US$75 for the session; independent confirmation by a different
GPT model; helper agents with file ownership; `gpt-6-luna` may be used. GPT drafts, **code decides**: a model never
sets a key, a verdict, a trap value or a score.

## Models (pinned)
| Role | Model | Price USD / 1M in, out | Note |
|---|---|---|---|
| Transfer-family drafter | `gpt-5.5-2026-04-23` | 5.00, 30.00 | dated |
| Independent confirmer | `gpt-6-luna` | 0.10, 0.50 | no dated snapshot exists; every call records the snapshot the API returns and a run stops if it changes |
| Diagnosis drafter (volume) | `gpt-6-luna` | 0.10, 0.50 | as above |
| Diagnosis label confirmer | `gpt-5.4-2026-03-05` | 2.50, 15.00 | dated |
Prices are list prices found on 16 Nov 2026 and marked [CONFIRM] in `ai_cost.DEFAULT_PRICES`.

## A. Spec families (lead: `src/prepzy_check/family_spec.py`, `src/prepzy_check/families/<cartridge>.json`,
`scripts/gen_transfer_families.py`)
A family is DATA, never code (no model output is executed). JSON spec:
```
{"name": "g_<slug>", "cartridge": "...", "skill": "...", "answer_format": "...", "misconceptions": ["..."],
 "params": {"a": {"int": [2, 12]}, "p": {"choice": [10, 20, 25]}},
 "derived": {"d": "a*x + b"}, "constraints": ["Mod(d + b, a) == 0"],
 "words": {"who": ["plumber", "tutor"]},
 "unknown": "h", "givens": ["{a}*h + {b} = {d}"], "key": "x",
 "question": "A {who} charges ...", "solution": ["{a}h + {b} = {d}", "..."], "faster": "...", "prefix": "$",
 "traps": [{"misconception": "...", "wrong_givens": ["{a}*h - {b} = {d}"], "why": "...", "corrected": "..."}],
 "provenance": {"source": "model-generated, code-verified", "drafter": "...", "drafter_snapshot": "...",
                "confirmer": "...", "confirmer_snapshot": "...", "confirmation_independent": true,
                "prompt_version": "...", "spec_sha256": "...", "verified_seeds": 200, "created": "..."}}
```
Code gates (all must pass on 200 seeds): expressions parse with the engine's safe parser and only the declared names;
constraints satisfiable; the key re-derived by solving `givens` for `unknown` equals `key`, is finite, rational and
unique; every trap value re-derived by solving its `wrong_givens` (the stated wrong rule) is distinct from the key and
the other traps; the built item loads (`item_to_question`), grades the key correct and each trap answer to its
misconception (`learning.sets_trap`); the solution lines check `correct` with the code-only checker; no unfilled
placeholder; the question shape differs from every other family and bank item of the skill; misconceptions are in the
library. Then the confirmer must agree that each wrong rule is the named misconception and that the question has one
defensible answer. Failing specs are logged and never loaded. Loaded families are transfer-only (not used for the bank
top-up) and items carry the provenance label above.

## B. Diagnosis overlay (helper B: `src/prepzy_check/diagnosis.py`, `src/prepzy_check/practice.py`)
`cartridges/<cid>/diagnosis/diagnosis_map.ndjson` (not `generated/`, whose .jsonl files are loaded as bank items), one JSON per line:
`{"item_id", "answer" (choice letter, or the numeric answer as written), "misconception", "rule" (the wrong equation),
"provenance": {...}}`. Written only by the lead's job after code re-derived the answer from the rule.
`diagnosis.lookup(item_id, response) -> str | None` (numeric answers compared by exact value: "0.5" == "1/2").
`practice.grade(q, response)`: when the answer is wrong and no trap matched, the overlay may name the misconception;
the grade records `diagnosed_by = "verified_rule"`. Such evidence is "suspected" until corroborated (unchanged policy).
Student-produced (typed numeric) answers match trap values by exact numeric value too.

## C. Simulator (helper B: `scripts/simulate_learners.py`, `tests/test_v22_simulator.py`)
For every (skill, misconception) pair the live maths cartridges can diagnose, a simulated learner goes detect, twin,
twin, review (clock + 3 days), transfer with an injected clock. Output: JSON report {pair: "mastered" | gap reason}.
Test: every pair with a targeted transfer (`learning_metrics.transfer_coverage`) reaches mastered; the rest are named.

## D. Fix loop quota and UX (helper A: `src/prepzy_check/billing.py`, the loop routes in
`src/prepzy_check/app_routes.py`, `viewNotebook`/`viewFix` in `web/app.html`, new tests)
Fix-loop answers never consume the free "practice" allowance; they use their own generous counter `remediation`
(free 200/day, paid unlimited). Cards name the skill, are grouped by skill, show one next action; unclassified
patterns offer "Check my working" and a targeted adaptive set, never a dead end.

## E. Metrics (lead)
Admin Learning loop shows transfer coverage (target 100% of diagnosed pairs); a test fails below target once the
generation run is complete.

## Results (16 Nov 2026)

| Brief item | Shipped | Evidence |
|---|---|---|
| 2.2 transfer coverage | 52 model-drafted, code-verified, independently confirmed transfer families (`families/*.json`). Targeted transfer: SAT Math 61/64, GRE Quant 54/59, GMAT Quant 23/23, GMAT Data Insights 3/9 (141/155 pairs; it was 13/155 before the dev(7) round and 43/155 at the start of this session). The 14 remaining gaps are named, with reasons, in `tests/test_v22_math_coverage.py` (NAMED_GAPS); a new gap fails the build. | `test_v22_math_coverage.py`, `test_v22_generation_gates.py` |
| 2.3 simulator | `scripts/simulate_learners.py`: 141/155 pairs reach "mastered" with an injected clock; every other pair is a named gap (8 no targeted transfer, 6 no twin family). Report: `reports/simulator.json`. | `test_v22_simulator.py` |
| 2.1 diagnosis | Propose-and-verify overlay (`diagnosis_gen.py`, `diagnosis.py`): a model proposes the wrong rule, code reproduces the answer from stated numbers only and rejects restated numbers, a different model confirms the label. After the review's stricter gates 6 entries survive of 141 first accepted: most unlabelled options in the bank are filler numbers, not misconceptions (see gaps). Typed numeric answers match traps by exact value. Diagnoses are "suspected" until corroborated. | `test_v22_diagnosis.py` |
| 2.4 quota | Fix-loop answers use their own `remediation` counter (free 200/day, paid unlimited, CMS-configurable); a refused or replayed answer costs nothing. | `test_v22_fix_quota.py` |
| 2.5 Fix UX | Every card names its skill, cards are grouped by skill, one primary action; unclassified patterns offer "Practise this skill" and "Check my working". | `e2e/test_e2e_fix_ux.py` |

**Independent review** (a fresh helper): 1 blocker, 5 major, 7 minor, all fixed. Blocker: spec-family items were
labelled "original_template" (now `source: model_generated`, label "model-generated, code-verified"). Majors: two
denial-of-service paths in the spec engine (value size and equation degree now capped, a per-seed time limit in
verify), a test that stopped testing, mislabelled diagnosis entries (dropped), and transfer families that were the
same calculation re-worded (now a required "different kind" judgement by the independent model; 26 families removed
and redrafted). Its independent key check found 0 wrong keys in 3,056 items.

**Spend:** US$21.68 of the US$75 cap (drafting with gpt-5.5-2026-04-23 about US$20.9; confirmation with gpt-6-luna
and gpt-5.4-2026-03-05 under US$1), logged per call in `reports/generation/spend.jsonl` (the first US$12.21 is one
reconciled line covering runs before the ledger existed). Every decision is in `reports/generation/decisions.jsonl`
and `diagnosis_decisions.jsonl`.

**Gaps found** (queued, not fixed this session):
1. The spec format cannot express inequalities, quantitative comparison or data tables: needed for the remaining
   gaps and the GMAT multi-source patterns.
2. Most multiple-choice distractors in the generated bank are filler numbers (key + 1, 2 x key), so they diagnose
   nothing: a Session 3 job should replace them with misconception-based distractors and close `unmapped_trap`.
3. A student who fails a transfer question with ANOTHER trap of the same new family starts a pattern whose origin is
   that family; it then has no third family and stops short of mastery (honest, but a gap).
4. Students do not yet see the "model-generated, code-verified" label in the app (Session 10.6 source line).
5. `gpt-6-luna` has no dated snapshot; the jobs record the alias and the system fingerprint, which cannot prove the
   model did not change.
6. Spec families solve equations at build time (median 4.5 ms, slowest 79 ms); twin builds are now cached.
7. **Release benchmark gate** (`tools benchmark --per-template 150`, report `reports/v022_session2_benchmark.md`):
   every slice has 0 wrong verdicts and 0 false alarms, all 27 bank slices and the ACT/LSAT/DI off-bank slices PASS,
   but 9 off-bank SAT/GRE/GMAT slices FAIL on abstention (up to 57%, gate 15%). Measured on the commit before this
   session (dff202d), the same slices abstain the same way (GRE Algebra released 232 of 564), so this predates
   Session 2: the off-bank rule extractors were never written for the v0.22 coverage families' wording. It fails safe
   ("take another look", never an accusation) but blocks a release under the gate. Transfer-only g_* families are
   excluded from the off-bank slice by design (declined off-bank, measured in the bank slice). Queued: extractors for
   the v0.22 families, or an owner decision on the off-bank scope.
