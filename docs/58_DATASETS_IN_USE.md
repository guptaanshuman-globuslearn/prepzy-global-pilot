# 58 · Public datasets in use (v0.22.1-dev, 16 Nov 2026)

Three datasets were reviewed (the review package and its reports live outside the repository). What each one does for
the product, measured, and what changed in code because of it.

| Dataset | Licence (register id) | Used for | Result |
|---|---|---|---|
| College Readiness Math Questions (The Learning Agency) | CC BY 4.0 (`crmq`) | skill attribution test set; 289 reviewed SAT items in the review queue | attribution precision 0.44 → 0.82 on held-out questions |
| Digitized Student Examination Papers (Mendeley sf3kvjwknt), anonymised | CC BY 4.0 (`exam_papers_anon`) | page-ingest evaluation on 177 real scanned pages | 0 false quality flags; new `red_marks` flag |
| Handwritten equations (60 PNG, origin unknown) | unknown (`hw_equations_60`, refused by `gate`) | reader evaluation only, outside the repo | 52/59 labels confirmed by the app's readers, 0 silent alterations |

## 1. Skill attribution for off-bank SAT questions (`offbank.suggest_skill`)

Measured on the 289 recommended items, tuned on half and reported on the other half
(`scripts/dataset_eval/crmq_skills.py`, `tests/test_v22_dataset_skill_attribution.py`):

| | precision (attributed skill acceptable) | correct coverage |
|---|---|---|
| before (any "=" → linear equation) | 0.44 held-out / 0.49 tuning | 0.22 / 0.24 |
| after | **0.82** held-out / 0.93 tuning | **0.63** / 0.70 |

New SAT rules: probability, trigonometry, circles, lines/angles, centre/spread, ratios/units, exponential, quadratic,
absolute-value/rational, inequalities, equivalent expressions, linear models. Topics the cartridge has no skill for
(surveys and studies, scatterplots, area and volume) now get **no** skill instead of a wrong one. Other cartridges'
rules are unchanged.

The off-bank resolver's rule extractor understood 0 of 289 real SAT questions (273 "no extractor understood the
question"); off-bank checking of real SAT wording depends on the model extractor. That is a finding, not a fix.

## 2. SAT content: reviewed by the app, not by a person

`import-dataset --dataset crmq` queues 289 reviewed items as drafts in `cartridges/sat_math/review/crmq.jsonl`;
`tools auto-review --exam sat_math` then decides every one with no human step (section 4). Result: **121 approved and
served** (verified by code, `provenance.verified_by = "code"`), 167 held (never served), 0 rejected; after the
hardened re-audit (section 4) **94 are served**, 195 held. Held items are
mostly interpretation questions ("what does the slope represent"), questions that depend on a figure, and items where
the translations disagree. The served SAT bank is mostly generated items; these are real SAT-style items whose key
code computed from a translation that a confirmation pass reproduced (not an independent reader, section 4).

## 3. Page ingest on real scans (`transcribe/ingest.py`)

`scripts/dataset_eval/exam_pages_ingest.py` over 177 anonymised pages: **no** `low_resolution`, `may_be_blurry` or
`too_dark` flags (sharpness ratio 1.59–18.5 against the 1.08 threshold), so the v0.22.1 heuristics do not fire on
real bleed-through, pencil or light-pen pages.

New flag `red_marks` (share of strongly red pixels > 0.05%): a teacher's ticks and scores must never be read as the
student's working, so every line on such a page goes to the student (`page_quality`). Measured with the teacher's
vector strokes laid over the clean scans: 167 of 177 marked pages flagged (94%); 0 of 177 unmarked pages and 0 of 59
equation photos flagged. A student writing in red pen is asked too.

Blank pages: an ink-fraction rule cannot separate bleed-through blank backs (up to 0.26% ink) from real light-pencil
pages (from 0.065%), and the pipeline already treats an empty reading as unreadable and asks the student, so no
blank-page flag was added.

## 4. Automatic review: the app decides (`auto_review.py`, `tools auto-review`)

Goal: no manual checker. Every queued item ends **approved** (served), **rejected** or **held** (never served). This
is a SEPARATE publishing path from the CMS's two-person workflow (docs/48 section 9): its items are labelled
code-approved (`provenance.approval.kind = "code"`, `human_verified: false`, `sme_reviewed: false`), never human- or
SME-verified, and the CMS dashboard shows them in their own panel (`GET /v1/cms/auto-review`).

1. The key must be exactly one of the item's choice letters (`datasets.valid_choice_key`); anything else is
   excluded at import and refused at approval.
2. The exact-arithmetic solvers (review.py) run first and decide alone; only they may reject.
3. **Semantic gate (code):** hold wording with more than one defensible reading ("an additional 5 percent"), a
   figure or table that is not supplied, "could/must be true" questions, and over-long text. Hold any item an
   earlier recorded review (`content/qa/*verdicts*.jsonl`) did not confirm. Gates can only hold.
4. Otherwise a model **translates** the question (equations for a value, or the target expression). The question
   is sent as a JSON data field (`untrusted_question`), never inside the instructions; the reply must match a strict
   schema (known fields, at most 4 statements of at most 200 characters) or it is discarded and retried. The
   translation must also list `ambiguities`; any entry holds the item.
5. Code checks the translation: numbers stated in the question, number words, and a conversion constant only when
   the wording (question or choices) names that unit (60 needs minutes/hours, 12 months/inches/feet, 1000 litres,
   grams or km...). An unknown may never be set to an unstated number. When the choices use a unit the question
   never mentions, the translation must show the conversion. SymPy solves; exactly one choice must match.
6. A **confirmation pass** must lead code to the same choice. By default it is the same provider and model at high
   reasoning effort: a diversity check, **not an independent reader**. `PREPZY_REVIEW_CONFIRM_PROVIDER` /
   `_MODEL` select another model; each approval records both readers (provider, model, effort, prompt version)
   and `confirmation_independent`.
7. Approve only when that choice is the item's key. A translation pointing to another choice holds, never rejects.

Translations are cached per provider, model, reasoning effort, prompt version and normalised question
(`.data/auto_review/`, schema 2, atomic writes). Errors, timeouts and malformed replies are retried and never
cached; an old or corrupt cache is moved aside (`*.quarantined`). Every run appends to `review/runs.ndjson` (stats,
hold reasons, readers, cache hits/misses/errors, commit, gates version).

### Calibration: wrong-key challenge (`tools auto-review-challenge`)

Every queued or auto-approved item is re-verified once with EACH wrong letter (bank unchanged; result appended to
`review/calibration.ndjson`). Final run, 16 Nov 2026, gates `2026-11-16.2`, gpt-6-luna (low) + confirmation (high):

| | wrong-key cases | false approvals | 95% upper bound |
|---|---|---|---|
| SAT (CRMQ, 289 items) | 867 | 0 | 0.44% |
| GRE quant (AQuA, 492) | 1,968 | 0 | 0.20% |
| GMAT quant (AQuA, 492) | 1,968 | 0 | 0.20% |

A bound is evidence, not a guarantee: the app does not claim it can never serve a wrong key. History:

* The first v0.22.1 calibration (one shifted key per item) approved 1 of 493 AQuA wrong keys: the pumpkin question,
  "an additional 5 percent" (40% vs 41.75%). It was never served (held in production) and is now held by the
  semantic gate under either reading (permanent test).
* Before the unit gate, the full challenge approved 3 GRE cases. Two were **dataset key errors**, not false
  approvals: aqua-00095 (6 + 8 defective of 200 = 7.0%, key says 7.5%) and aqua-00174 (12 students went, key says
  the planned 16), recorded in `review/key_errors.json`; both stay held. The third was real: a tank of
  8 m × 6 m × 2.5 m matched "120 litres" (both passes forgot × 1000). The unit-conversion gate now holds it.
* What the challenge cannot measure: an ill-posed question whose key happens to match a translation. The re-audit
  found one (aqua-00495, an age puzzle v0.14 could not model); it is withdrawn and the prior-review gate holds it.
  Wording problems in items without a prior review are only caught by the semantic gate and the `ambiguities` list.

### Production state after the re-audit (`tools auto-review-reaudit`)

The 520 items approved earlier on 16 Nov were re-checked under the hardened gates and prompts (new translations,
since the prompt changed). Items that no longer pass are **withdrawn**: removed from `imported/`, returned to the
queue as drafts, logged as `withdrawn` in `decisions.jsonl` (append-only; reversible by a later run).

| Exam | Served (code-approved) | Withdrawn by re-audit | Held | Rejected (exact solver) |
|---|---|---|---|---|
| SAT | 94 | 36 | 195 | 0 |
| GRE quant | 162 | 53 | 330 | 1 |
| GMAT quant | 159 | 51 | 333 | 1 |

415 served in total (was 520). The new gates also approved some held items (SAT 9, GRE 14, GMAT 12, two of
them items withdrawn earlier the same day); the GRE/GMAT served counts also exclude the 7 v0.14 approvals each. Main hold reasons: the translation reports an ambiguity, unstated numbers, nothing to
compute (interpretation questions), unusable translations, no unique matching choice. Every served AQuA item agrees
with the separate v0.14 per-item verdicts (test_aqua_verdicts_v014).

What made the rules what they are: a single translation repeated the very error behind a wrong key (arc length from
a 60° tangent angle), so a confirmation pass is required; two agreeing passes still mis-converted units, so model
translations may not reject and conversions must be shown; a "keep the positive root" shortcut rejected a correct
fourth-quadrant answer and was removed.

## 5. Equation labels checked by the app (`scripts/dataset_eval/equations_labels.py`)

The 59 usable images went through the production two-reader pipeline: 52 labels confirmed (both readers read the
label), 7 undecided (the readers disagreed: 81 read as 31, × as x, 5.5 as 5·5, 50 as 5⁰), **0 contradicted**,
0 lines accepted without the student (every page is flagged low-resolution), 0 silent alterations. 10 of the 11
corrected labels were confirmed. It also exposed a consensus bug: `÷` and `\div` were different tokens, so two
readers writing division differently "disagreed"; fixed in `reading_key`.
