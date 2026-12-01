# Level audit (brief A2)

**Purpose:** measure, not assert, whether each maths item is at the level of the exam it is served for.
**Code:** `src/prepzy_check/level_audit.py` (rules version `level-2026-11-17.1`).
**Run:** `PYTHONPATH=src python -m prepzy_check.tools level-audit`. It exits 1 while any bank fails.
**Output:** `reports/level_audit/` contains `REPORT.md`, `summary.json`, one `<cartridge>.ndjson` with a `level_audit`
row per item (with provenance), and `baseline.json`. The audit never changes an item.

## What code measures per item

| Field | Rule |
|---|---|
| `steps` | Lines of the verified solution that do work (not the "Answer:" line, not a restatement of the stem). Reported only; since `level-2026-11-17.1` it no longer decides the flag or the band, because padding a solution with lines inflates it. |
| `operations` | The DISTINCT operations the work lines use, from a fixed tag list (`OPERATIONS` in `level_audit.py`): add, subtract, multiply, divide, power, root, factor/expand, substitute, eliminate, compare, percent, absolute value, counting, order, mean, median, mode, range, remainder, trigonometry. Implicit multiplication ("5(35)") counts, and a bare "x = 120" line after a line with a coefficient on x ("1.2x = 144") counts as a division. A work line using no tagged operation counts as one ("other"). `n_ops` is their number. Repeating an operation on more lines adds nothing. |
| `concepts` | Distinct concepts from a fixed tag list found in the stem and solution: linear, system, quadratic, exponent, root, percent, ratio/rate, probability, statistics, geometry, trigonometry, function, inequality, absolute value, counting, number properties, sets, data display. |
| `context` | Part of a data set or shared stimulus, or a stem of 18 or more words with real-world vocabulary (money, people, time, distance, organisations and similar). |
| `band` | Provisional 1-3 from `n_ops + (concepts - 1) + context`: up to 3 gives band 1, 4-5 gives band 2, 6 or more gives band 3. The bands map to the score ranges in `BLUEPRINTS.md` section 5.1. |
| `below_exam_level` | One distinct operation, unless the item models a context with two or more concepts (SAT "which function models..." items). Or at most two operations with one concept and no context: the bare drill, e.g. "What value of x satisfies 7x + 8 = 71?". |
| `hard_single_step` | Labelled "hard" with at most one distinct operation. |
| Wrong options | For choice items: wrong options, and how many map to a named misconception (a trap with a misconception, or a verified diagnosis-overlay rule). The rest are filler distractors (brief A5). |

These are proxies. They are documented, versioned and tested (`tests/test_v22_level_audit.py`). A rule change bumps
`RULES_VERSION`. A sampled model judgement may be added as further evidence (budget line in `OWNER_DECISIONS.md`). Code
still decides the flag.

## Gates

* **Target (brief A2):** at most 10% of a bank below exam level, and no "hard" item that is single-step. Tracked by a
  strict expected-failure test, which must be switched to a normal test the day every bank passes.
* **Ratchet (in force now):** below-level counts, hard single-step counts and SAT stems shared with GRE/GMAT may only fall
  from `reports/level_audit/baseline.json`. Lower the baseline when a bank improves; never raise it.

## Result on 16 Nov 2026 (after GSM8K was removed)

| Exam bank | Items | Below exam level | Hard but single-step | Band 1 / 2 / 3 | Wrong options tied to a misconception |
|---|---|---|---|---|---|
| SAT Math | 2,070 | 687 (33%) | 21 | 1,480 / 559 / 31 | 57% |
| GRE Quant | 1,661 | 850 (51%) | 61 | 1,375 / 245 / 41 | 21% |
| GMAT Quant | 942 | 497 (53%) | 0 | 747 / 191 / 4 | 30% |
| GMAT Data Insights | 338 | 131 (39%) | 0 | 233 / 79 / 26 | 58% |

Before GSM8K was removed, SAT and GRE also carried 400 grade-school items each.

**Findings**

1. Every maths bank fails. Most below-level items come from Prepzy's own template generators: SAT 663 of 687, GRE 764 of
   850, GMAT 447 of 497. They are one-concept drills such as "Solve for x: 7x + 8 = 71" and "(x^5)^4 × x^2 = x^p".
2. Band 3 is almost empty: 31 SAT, 41 GRE and 4 GMAT Quant items. The hardest score ranges have no practice.
3. Difficulty labels disagree with the measured band on most items, so adaptive selection and mock routing use wrong
   difficulties.
4. 172 stems appear in SAT and in GRE or GMAT, which breaks exam separation (brief A7). 169 stems shared between
   exams carry different difficulty labels.
5. Most GRE and GMAT wrong options are filler numbers that diagnose nothing (brief A5).

**What fixes it:** generation to the approved blueprint (A4), which needs owner approval D10. Then retire the
below-level template families and relabel difficulty (A3), then replace distractors (A5). The ratchet stops new
below-level content from arriving in the meantime.

## Result on 17 Nov 2026 (after round 3 generation and retirement)

SAT Math 3 of 2,296 below level (0.1%), GRE Quant 72 of 1,746 (4%, including 38 kept so no skill falls below 40 items), GMAT Quant 1 of 914 (0.1%): all three passed under the line-count rules `level-2026-11-16.1`. Later the same day 34 more below-level items were retired (see `docs/60_LEVEL_AUDIT.md`), and the rules changed (below).
No "hard" single-step item; no stem shared between SAT and GRE/GMAT. GMAT Data Insights (131 of 338, 39%) still
fails: its formats need a spec extension. Details: `docs/57_ROUND3_EXAM_LEVEL.md` and `reports/level_audit/REPORT.md`.

## Rules change on 17 Nov 2026 (`level-2026-11-17.1`): distinct operations, not solution lines

**Why.** The band and the flag were measured from the number of solution lines. A solution written over more lines
(restating a result, splitting one calculation) scored higher without more reasoning, so most items landed in band 3.
`BLUEPRINTS.md` section 5.1 defines the bands by reasoning steps and concepts, and a step there is a new thing done,
not another line of working. The audit now counts the set of distinct operations the work lines use. Concepts were
already a set of tags (a concept found twice counts once), so that half is unchanged. The cut-offs are unchanged
(flag at one operation, or two operations with one concept and no context; band 1 up to a score of 3, band 2 up to 5,
band 3 above): they were not adjusted to reach any count.

**Checks made while building it.** Two under-detections were found by reading flagged samples and fixed as measurement
errors, before the numbers below: implicit multiplication such as "5(35)", and an unstated division when a line "P = 120"
follows "1.2P = 144". The tagger is a plain symbol and verb list: it does not see an implicit square root ("d = 51"
after "d^2 = 2601") or other unstated steps, so it can under-count work and over-flag. It was not tuned further.

**Result on the same served bank (after the 76 retirements below), old measure against new:**

| Bank | Items | Band 1 / 2 / 3 before | Band 1 / 2 / 3 after | Below level before | Below level after | Hard single-operation before / after |
|---|---|---|---|---|---|---|
| SAT Math | 2,296 | 796 / 652 / 848 | 1,257 / 616 / 423 | 3 (0.1%) | 529 (23.0%) | 0 / 0 |
| GRE Quant | 1,712 | 530 / 460 / 722 | 798 / 605 / 309 | 38 (2.2%) | 221 (12.9%) | 0 / 31 |
| GMAT Quant | 913 | 208 / 291 / 414 | 424 / 339 / 150 | 0 | 30 (3.3%) | 0 / 1 |
| GMAT Data Insights | 338 | 233 / 79 / 26 | 260 / 39 / 39 | 131 (38.8%) | 252 (74.6%) | 0 / 81 |

Band 3 falls from 37% (SAT), 42% (GRE) and 45% (GMAT Quant) of items to 18%, 18% and 16%. Most of the newly flagged items are the
generator families `ineq`, `pct`, `markup`, `pyth`, `absval`, `combine` (SAT), `tri`, `qc` and the GRE data-set
template (GRE). Reading samples, most are genuine short drills; a few are over-flagged because of the unseen implicit
steps above. SAT and GRE Quant therefore no longer meet the 10% threshold under the stricter measure. That is a finding,
not a regression: the items were always this short, but the line count hid it. They await regeneration or retirement.
The ratchet baseline was re-recorded on the new measure (the old baseline is kept in the file under `previous`).

## Current state (regenerated 18 Nov 2026)

SAT Math 2,296 (529 below level, 23%), GRE Quant 1,832 (221, 12%; 31 hard single-step), GMAT Quant 993 (20, 2%; 1 hard
single-step), GMAT Data Insights 338 (252, 75%; hidden, D15), all under `level-2026-11-17.1`. The tables above are
dated snapshots; the live numbers are in `reports/level_audit/REPORT.md` and `docs/60_LEVEL_AUDIT.md`. The audit is the
project's own heuristic, not an expert certification of exam level.
