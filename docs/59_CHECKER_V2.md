# Session 4.1: the labelled checker corpus and Checker v2 (17 Nov 2026)

Round 4 brief, Session 4.1. Owner decision D13: Checker v2 must judge **95% of typed in-scope working** on questions
that are not in the bank, with **0 wrong verdicts and 0 false alarms** (95% upper bound under 1%). Pushback recorded
with D13: the safety bar wins when the two conflict, and the gap is reported with its causes. This document is that
report.

## 1. The corpus (Session 4.1a)

`eval/checker/` holds 6,650 pieces of working on **questions that are not in Prepzy's bank** (SAT 2,057, GRE 2,808,
GMAT Quant 1,785). Method (`eval/checker/README.md`):

| Step | Who | Check |
|---|---|---|
| Question and its formal key | `gpt-5.4-2026-03-05` drafts | SymPy computes the key in a child process (10 s limit); a cold re-solve by `gpt-5.4-mini-2026-03-17` must agree |
| Working, correct and with one error at a known line | `gpt-6-luna` writes | the label (verdict, first wrong line, misconception) comes from the injection, not from a model's opinion |
| OCR-noise copies | code | a fixed transform (spacing, superscripts, `×`) |

Typed: 4,938 rows. Typed with OCR noise: 1,712 rows. All of it is synthetic and model-written; it is not student
data. Spend: the corpus job's ledger is in `reports/generation/spend.jsonl` (task prefix `checker-corpus`).

**Label noise found.** Some working labelled "correct" contains a false line that still reaches the right answer, for
example `3^4 / 3^2 = √(3^(4-2))` or `(2×4×3×2)/(3×2×1) = 24/6`. Both checkers flag such lines; Checker v2 abstains on
them (`answer_right_but_a_line_is_false`, 15 rows in the final run). These rows are counted as abstentions, which
understates coverage slightly; relabelling them is queued (section 6).

## 2. Baseline: the current checker (v1) on unfamiliar questions

`reports/checker_eval/baseline.md`, before and after the two fixes in section 3:

| | Coverage | Wrong verdicts | False alarms (judged correct working) |
|---|---|---|---|
| v1 as shipped | 14.3% | 0 / 868 | **67 / 81 (82.7%)** |
| v1 + same-question rule | 12.9% | 0 / 819 | 25 / 39 (64.1%), of which 7 are label noise |
| v1 + same-question rule + off-bank hold | judged only with a key | 0 | 0 off-bank verdicts released |

**Root cause 1 (search match).** "A circle has a radius of 6. What is the length of its diameter?" was matched to the
bank item "A circle has a diameter of 6. What is its area?" (similarity 0.74, threshold 0.6). Both contain only the
number 6, so the existing same-numbers check passed and correct working was judged against the wrong key. This was a
live production risk for any typed question close to a bank stem.

**Root cause 2 (no key).** Without a key, v1's own reading of unfamiliar notation (fourth roots, degrees, "25% of $80",
"12,000", a value given in the question, `f(x) ≥ -4`) called correct working wrong in 18 of 39 judged cases.

## 3. Fixes to the shipped checker

| Fix | Where | Test |
|---|---|---|
| A search match is accepted only when the stem is near-identical (word-level similarity ≥ 0.9, after case, spacing, punctuation and LaTeX wrappers) | `checker.near_identical`, `find_question` | `test_search_match_must_be_the_same_question` |
| Without a key, a line v1 reads as false is shown as "take another look" and the result is held (`needs_review`); it is never released as "incorrect" | `checker.check` | `test_question_not_in_the_cartridge_is_checked_without_a_key` (contract changed) |

## 4. Checker v2 (Session 4.1c)

`src/prepzy_check/checker_v2.py`, version `checker-v2-2026-11-18.16` (cascade and code-side proofs in section 4l; .14 was .13 plus the code-side coverage work in section 4i; .13 was .12 plus the Task 6 changes in section 4d). Models parse; code proves; otherwise abstain.

1. **Formalise.** Two different models (`gpt-5.4-2026-03-05` and `gpt-6-luna`; resolved ids are logged) each turn the
   question into variables, equations and a target. SymPy solves each system exactly. The key is accepted only when
   both give the same unique rational value. A key must be computed from the question's own numbers (in digits or
   words); a key written as a bare number is refused.
2. **Parse.** `gpt-5.4-mini-2026-03-17` rewrites each line as SymPy relations. The parse may use only numbers the
   student wrote, so a model cannot quietly correct the student's arithmetic. A line starting with "=" continues the
   line before.
3. **Prove.** Each relation is checked exactly, with the question's solved values substituted before any function
   runs. Expressions go through a whitelisted parser with empty builtins; no model output is executed.
4. **Verdict.** `correct` needs the key's answer, no false line and more proven lines than unread ones; `incorrect`
   needs a wrong answer (located at the first false line when there is one); everything else abstains with a reason.
5. **Diagnosis.** A model proposes a misconception; code must reproduce the student's wrong answer from the
   question's numbers.

### Defects the corpus found in v2 (all fixed, all with tests)

| Defect | Effect | Fix |
|---|---|---|
| `gcd(a, b)` on symbols is 1 in SymPy | a correct line proven false | values substituted before functions run |
| `lcm(2, 3, 5)` is 6 in SymPy (the third argument is read as a generator) | both models agreed on a wrong key; 6 false alarms | gcd and lcm fold their arguments |
| A model wrote the answer ("3", "1+1+1+1") instead of a calculation | 2 false alarms | a pure calculation must use the question's numbers |
| Parallel scoring raced on one cache file | crash | unique temporary file per thread (`family_gen.py`) |

### Results on all 6,650 rows (version .11, before the Task 2b fixes; the current figures are in section 4c)

`reports/checker_eval/v2.md`; per-row results in `reports/checker_eval/v2_rows.jsonl`.

| Slice | Working | Coverage | Wrong verdicts | False alarms | Line shown as wrong is not the labelled line | First wrong line found | Misconception named |
|---|---|---|---|---|---|---|---|
| All | 6,650 | **76.2%** (5,065) | **0 / 3,439** (upper 0.1%) | **0 / 1,626** (upper 0.2%) | 16 / 850 (1.9%) | 24.2% | 19.7% |
| SAT Math | 2,057 | 73.2% | 0 / 1,049 | 0 / 456 | 0 / 187 | 17.8% | 24.9% |
| GRE Quant | 2,808 | 73.6% | 0 / 1,401 | 0 / 665 | 9 / 301 | 20.8% | 19.1% |
| GMAT Quant | 1,785 | 83.7% | 0 / 989 | 0 / 505 | 7 / 362 | 35.9% | 15.2% |
| Typed (all exams) | 4,938 | **77.8%** (3,840) | 0 | 0 | | | |

Bounds are exact 95% (Clopper-Pearson). Of the 16 flagged lines that are not the labelled line, 6 come before it (a
line shown as wrong that may be true, or label noise; not yet hand-checked) and 10 after it (a later line that carries
the error). An "incorrect" verdict with no proven line says so: "We could not pin down the line where the working
went wrong".

Progress across iterations (all rows):

| Version | Coverage | Wrong verdicts | False alarms | Note |
|---|---|---|---|---|
| .6 | 79.5% | 0 | 0 | first full run |
| .7 | 86.4% | 0 | **8** | lcm(2,3,5) = 6 in SymPy; a model wrote the answer as the key |
| .9 | 84.3% | 0 | 0 | fixes above |
| .10 | 75.1% | 0 | **6** | an unevaluated parse made SymPy's floor() drop itself (floor(100/14) = 50/7); line-level metric added: 19.8% of flagged lines were not the labelled line |
| .11 | 76.2% | 0 | 0 | evaluated parse with text-level size bounds; a line false only through a model-mapped variable is "unchecked", not wrong; mixed numbers |

Coverage fell from 84.3% to 76.2% because the review fixes trade coverage for safety: the parse must carry every
number on the line, answers are read only from a plain "Answer:" value, rounding questions abstain, keys written as a
bare number are refused, and variable-only falsity is no longer proof.

### D13: not met

Typed in-scope coverage is **77.8% (3,840 of 4,938) against the 95% floor**. The safety bar holds: 0 wrong verdicts
and 0 false alarms (upper bounds 0.1% and 0.2%). Abstentions, all rows:

| Cause | Rows |
|---|---|
| Could not map the question (bare-number keys refused, several roots, functions of unknowns, models disagree, rounding asked, names outside the whitelist) | 778 |
| No proof: the answer is right but too few lines could be mapped and proven | 646 |
| No plain final answer (several values, a percentage, no "Answer:" line) | 136 |
| Answer right but a line is false (mostly label noise, section 1) | 15 |
| The parse could not be read | 10 |

What would close the gap, in order of expected gain:
1. **Keys for counting, probability, median and prime questions.** Models often write these keys as a bare number,
   which is now refused. Next: whitelisted functions (median, primefactors, a small counting helper) so the key is a
   calculation code runs.
2. **No proof.** Let the parse declare named quantities ("greatest value"), proven only when the formalisation
   defines them; add a second parser that must agree (brief 4.1c, not done).
3. **Several roots, inequalities, trigonometry.** Code now applies a `constraints` field (section 4c); the formaliser prompt must be changed to fill it (needs a new scoring run). Inequalities and `tan` etc. remain.
4. **Label noise.** Relabel the "correct" rows that contain a false line after a hand check.
5. **Handwriting.** Not measured: the simulated handwriting slice (Mathpix) was not built. Photo input is Session 4.5
   work behind transcription V2 and its consent gate.

## 4b. Independent review of this session (fresh helper, 17 Nov 2026)

| # | Finding | Status |
|---|---|---|
| 1 | Blocker: `near_identical` (similarity 0.9) still matched one-word-different stems (radius/diameter, area/perimeter, mean/median) | **fixed**: identical words required (articles, case, spacing, punctuation aside); tests |
| 2 | Blocker: the parse check was a subset test, so a parse could drop a number and make a true line look false | **fixed**: the parse's numbers must equal the line's numbers (list labels removed); test |
| 3 | Blocker: `9**9**9` and huge factorials were evaluated without limit | **fixed**: powers, exponents, numbers and function arguments bounded in the text before parsing; test. A child-process time limit is not added |
| 4 | No metric for a wrong line shown inside an "incorrect" verdict | **fixed**: "line shown as wrong is not the labelled line"; per-row results committed |
| 5 | "Your working and your answer check out" when some lines were unchecked; note overclaimed "proved by code" | **fixed**: separate headline; note reworded |
| 6 | Production parsed with model A, the evaluation with a third model | **fixed**: third routing feature `checker_v2_parse` (defaults to A) |
| 7 | Bare-answer rule was weak; equations could carry the answer | **fixed**: bare numbers refused; equations must use the question's numbers; "one" no longer counts |
| 8 | `_answer` misread "4 or -2", "...answer is 3, check: 3*4 = 12" | **fixed**: strict "Answer:" value; several values and % give no answer; rounding questions abstain |
| 9, 10 | Attribute access through "."; "(2,3)" read as 23 | **fixed** |
| 11, 12 | Overrun figure and abstention counts inconsistent | **fixed** in this document |
| 13 | Handwriting slice and second parser not done | stated as not done (above) |
| 14 | No API test for the flag path | **fixed**: `tests/test_v24_checker_v2_api.py` |

The review fixes themselves exposed one more defect (unevaluated `floor`, version .10), fixed in .11.

## 4c. Task 2b: two correctness defects fixed (`checker-v2-2026-11-17.12`, 17 Nov 2026)

An external review found two defects in `checker_v2.py` (the checker is off, so no student was affected).

| Defect | Effect | Fix | Tests |
|---|---|---|---|
| `solve_model` dropped a negative root when several solutions existed ("prefer the non-negative physical one") | for "x squared is 4" a student answering -2 would be told wrong | No root is dropped. A restriction applies only when the question's wording states one (a `constraints` entry such as `"x > 0"`, applied by code; one comparison each; an undecidable constraint is an error). More than one surviving value of the target, or none, abstains. A solution that leaves the target depending on a free unknown now abstains instead of being skipped. Symbols are real so `Abs` solves. | `test_v2_never_drops_a_root...`, `..._same_for_every_root...`, `..._repeated_root...`, `..._stated_domain...`, `..._absolute_value...`, `..._inequalities...max_min...`, `..._insufficient_constraints...` |
| The parse check compared sets of numbers, so "2 + 2 = 4" read as "2 + 4 = 4" passed and a true line was shown as wrong | a false line from a parse the student never wrote | Counts (`Counter`): each number on the line must appear in the parse at least as often, and the parse adds no number the line lacks (a restated value may repeat one). When the line is plain arithmetic, code reads it itself and the parse's number-only sides must evaluate to the same values (catches a changed operator, a lost sign, an OCR-changed symbol, moved sides). Reordering and formatting variants (`×`, `·`, `^`, `²`, `12,000`, unicode minus) pass. | `test_v2_repeated_numbers_are_counted...`, `..._equivalence_catches...`, `..._equivalence_accepts...`, `..._true_line_with_repeated_numbers...` |

**Not done: the formaliser is not yet asked to fill `constraints`.** Changing `FORMAL_SYSTEM` changes the model-call
cache key, so re-scoring would have needed new paid calls; none were made. The code accepts and applies a `constraints`
field if a formaliser returns one, but today's prompt never asks for it, so a question with a stated domain ("x is a
positive number") abstains where a domain-aware key would have been possible. Adding the field to the prompt, with a
fresh scoring run, is queued.

**Re-scored from the reply cache only (0 cache misses, no model calls, no spend).** The model replies are the same as
for version .11; only code changed. Coverage fell, and the fall is the cost of the fixes:

| All 6,650 rows | .11 (before) | .12 (after) |
|---|---|---|
| Coverage | 76.2% (5,065) | **73.2% (4,868)** |
| Typed coverage (4,938 rows; D13 floor 95%) | 77.8% (3,840) | **74.6% (3,685)** |
| SAT Math / GRE Quant / GMAT Quant | 73.2% / 73.6% / 83.7% | 66.0% / 72.5% / 82.5% |
| Wrong verdicts | 0 / 3,439 (upper 0.1%) | **0 / 3,367 (upper 0.1%)** |
| False alarms | 0 / 1,626 (upper 0.2%) | **0 / 1,501 (upper 0.3%)** |
| Line shown as wrong is not the labelled line | 16 / 850 | 17 / 794 |
| First wrong line found / misconception named | 24.2% / 19.7% | 23.1% / 19.9% |

Coverage dropped by 197 rows (3.0 points; D13 is now further away, not closer). Of the rows that stopped being judged:
94 are multiple-root or free-unknown keys (70 were "incorrect" verdicts, 24 "correct") that are now abstentions, and
85 correct-answer rows lost proof because a parse no longer passes the stricter number check. Abstentions by cause
(all rows): could not map the question 932 (was 778), no proof 705 (was 646), no plain answer 120 (was 136), answer
right but a line false 15, parse unreadable 10. The 0-wrong and 0-false-alarm bar holds on the same corpus; the rows
that dropped out were verdicts that rested on the defects.

## 4d. Task 6: hardening and integration (`checker-v2-2026-11-17.13`, 17 Nov 2026)

Everything here is behind the same flag (off). Nothing was turned on. Never trade the 0-wrong-verdict / 0-false-alarm
bar for coverage or localisation: every change below was measured on all 6,650 rows from the stored model replies
(`eval/checker/score.py --v2 --cache-only`: no model call is possible, US$0), and none moved either figure off 0.

**What changed in the checker (code only; no prompt changed, so the reply cache still applies)**

| Change | Why | Test |
|---|---|---|
| Code reads the student's own line (`read_line`): plain arithmetic or one-letter algebra, straight from the text, no model | a model can no longer change what a line says; lines the parse could not carry (85 "mismatch" rows in .12) are now proved or refuted by code. A parse and code that disagree prove nothing | `test_code_reads_the_students_own_line_without_a_model` |
| A decimal is not a list label | **Bug found while adding the above and also present in the .12 parse check:** "0.25 x 80 = 20" lost its "0." as if it were the label "0." and read 4 x 80 = 20 (false). The label rule now needs a space after the dot | `test_a_decimal_is_not_a_list_label` |
| Trusted letters (`trusted_letters`): a one-letter variable both formalisations solve to the same value and the question uses as a symbol ("3a = 18"; the article "A" is not one). A line in that letter, read by code and false under the solved value, is a proven false line. Before this, such a line was "unchecked" because a parse might have mapped the wrong variable | the largest source of unlocated errors that are provable | `test_a_false_line_in_the_questions_own_letter...`, `..._only_one_formalisation_declares...`, `..._article_a...` |
| A rounding ("1/3 = 0.33") is not a false relation | would otherwise be a false alarm | `test_a_rounding_is_not_a_false_line` |
| Self-contradiction (`self_contradiction`): two lines the student wrote that cannot both be true ("A = 10 x 24 / 2" then "A = 100"). Reported as an invalid transformation with the relation; it does **not** say which line is wrong and is not a located step | the student's own text, no question or model involved | `test_two_lines_that_cannot_both_be_true...` |
| Photo / pad readings (`reading="transcribed"`): a false line that one confusable character (1/7/l, 0/6/O, 5/6/S ...) would make true is `reading_doubt`, not the student's error | separate a transcription change from a student error. Not measured on the corpus (its OCR-noise rows are typed) | `test_a_possible_misreading_of_a_photo...` |
| A reply that is not a JSON object is an empty reply | a malformed reply abstains instead of raising | `test_a_timeout_or_a_malformed_reply_abstains...` |

**Diagnosis in production.** `Checker._check_v2` now calls `checker_v2.diagnose_detail` for an `incorrect` verdict, with the
cartridge's misconception library as the options and the (cheap) parse model. A misconception is offered only when
code reproduces the student's exact wrong answer from numbers in the question (plus a few standard constants). It is
always `evidence: "suspected"`. The proven error stays separate: `result.misconception` and
`first_wrong_step.misconception` stay empty (nothing is "confirmed" by a model), and the student is told "That is a
possible explanation, not a proven one". When no question family sets that trap she is also told that independent
confirmation is not available yet.

**The five outputs** (`CheckResult.v2`, only for a check Checker v2 judged):

| Output | Field | Meaning |
|---|---|---|
| 1. Answer correct | `answer_correct` | proved against a key two models agreed on and code solved |
| 2. Each transformation valid | `transformations[]` | per line: `valid`, `invalid` (proof, or contradicts an earlier line), `unchecked`, `reading_doubt`, with the basis and the evidence |
| 3. First provably wrong step | `first_wrong_step` | line, text and the **violated relation** in words ("a = 15 is not true: the left side is 6 and the right side is 15 (with a = 6)"); null when none is proved |
| 4. Possible misconception | `possible_misconception` | id, name, the rule, the answer it reproduces, `evidence: suspected`; null unless code reproduced the answer |
| 5. Diagnosis confidence | `diagnosis_confidence` | `none` or `suspected`, the basis, and whether an error was also proven |

It also records the resolved model id of every call, the prompt version (hash of the three prompts), the checker
version, the validation failures, and tokens. A timeout, a provider error, a malformed reply or an internal error makes
Checker v2 abstain; `/v1/check` then returns the v1 result, which holds anything it cannot prove without a key
(`needs_review`). It never falls back to an unverified verdict.

### First-error localisation: what moved and why it cannot move much more

| All 6,650 rows | .12 | .13 |
|---|---|---|
| Located a wrong line | 794 | 872 |
| ... and it is the labelled line | 777 | 852 |
| Line named is not the labelled line | 17 / 794 | 20 / 872 (2.3%; 95% 1.4%-3.5%) |
| First wrong line found, of judged wrong working | 23.1% | **25.3%** (852 / 3,367; 95% 23.8%-26.8%) |
| First wrong line found, of ALL wrong working (an abstention is a miss) | | **21.2%** (852 / 4,011; 95% 20.0%-22.5%) |

2,495 of the 3,367 judged-wrong rows have **no** line that code can prove false: each line is true arithmetic and the
error is in what the line means (a wrong formula, a misread number, a wrong rule; in the .12 typed answer-only rows, 1,069 of 1,938 were injected misconceptions and 343 misread numbers). A line like "diameter = 2 x 5 = 10" for a
radius of 6 is false only through the quantity "diameter" that a model mapped to a variable, and that is exactly
what a model may not decide. Transitions between lines add no proof here: a line that is true in isolation and
follows from nothing is a leap, not an error. To locate more, the quantity mapping itself has to be agreed by two
different parsers (queued; it needs a paid evaluation and was not attempted). Localisation is therefore reported
beside, never inside, coverage.

## 4e. Learning evidence for checks that are not in the bank (migration 0026)

An off-bank check has no bank item id, so it never reached `_learn_from_check` and left no learning record. Every
judged off-bank check (verdict correct or incorrect; typed, photo, confirmed transcription and writing pad alike, since
all go through `remember`) now writes one `offbank_evidence` row (`Learning.observe_offbank`):

| Field | Rule |
|---|---|
| `attempt_id` | `ob:` + hash of the canonical question and working: a retry, a repeat, or the same working typed and then photographed is ONE attempt (unique per student); a second request returns the first record |
| `input_mode`, `checker_version`, `prompt_version`, `rule_version` | which input and which versions judged it (`rule_version` is the learning rules' version, `le-2026-11-16.5`) |
| `question_hash` | always; `question_text` and `error_line_text` are kept for 30 days (`retention.OFFBANK_TEXT_DAYS`) then set to NULL; the record itself lives with the account like `learning_events`; never in the research export |
| `proven_error` | line, basis and the violated relation; separate from |
| `diagnosis` | the possible misconception, evidence `suspected` |
| `skill`, `skill_source`, `mapping` | a **weak** mapping from the misconception library's skill; used only to name the pattern for remediation. The skill profile is not touched (an off-bank result has no skill), so a weak mapping cannot raise mastery. An existing record is not reopened or promoted by it |
| `independent`, `assisted_by` | 0 for guided or hinted modes: never independent evidence |
| `mistake_id` | a `mistakes` record only when code reproduced the student's wrong answer: `suspected`, state `detected`, no origin item. The ordinary remediation ladder then serves a fresh question from the bank's families that set the same trap (the twin) and, later, transfer and retention |

Student data: the table is in `erasure.COVERAGE` (delete), the export (schema-driven, JSON columns decoded),
`retention.POLICY` and the text-blanking rule, `tests/test_erasure.py` and `tests/test_guardian_gates.py` (nothing is
written for an account the consent gate refuses). The owner's acceptance test is `test_acceptance_unfamiliar_solution_...`
in `tests/test_v24_offbank_evidence.py`: an off-bank solution gets a proven wrong answer, a suspected (never confirmed)
misconception, a fresh different question on the same trap, and an independent correct answer recorded as independent.

## 4f. Evaluation of `.13` (all 6,650 rows, from the reply cache; `reports/checker_eval/v2_13.md`, per-row `v2_13_rows.jsonl`)

All figures with exact 95% intervals. Corpus: synthetic, model-written, unfamiliar questions only (no familiar bank
slice, no real students, no handwriting). It was tuned against in earlier sessions, so it is the **regression** set,
not a held-out test.

| Slice | Working | Coverage | Abstention | Wrong verdicts | False alarms | First wrong line (judged wrong) | Misconception named correctly (labelled) |
|---|---|---|---|---|---|---|---|
| All | 6,650 | 74.2% (73.1-75.3) | 25.8% | **0 / 3,367 (upper 0.1%)** | **0 / 1,568 (upper 0.2%)** | 25.3% (23.8-26.8) | 19.9% (17.9-21.9) |
| Typed | 4,938 | **75.5%** (74.3-76.7) | 24.5% | 0 / 2,662 (upper 0.1%) | 0 / 1,068 (upper 0.3%) | 28.9% (27.2-30.7) | 20.2% (18.0-22.6) |
| Typed with OCR-like noise | 1,712 | 70.4% (68.2-72.5) | 29.6% | 0 / 705 (upper 0.5%) | 0 / 500 (upper 0.7%) | 11.6% (9.4-14.2) | 18.7% (14.7-23.2) |
| SAT Math | 2,057 | 67.1% (65.1-69.2) | 32.9% | 0 / 977 | 0 / 404 | 19.9% | 25.9% |
| GRE Quant | 2,808 | 73.2% (71.5-74.8) | 26.8% | 0 / 1,401 | 0 / 654 | 22.1% | 19.1% |
| GMAT Quant | 1,785 | 84.0% (82.2-85.7) | 16.0% | 0 / 989 | 0 / 510 | 35.2% | 15.2% |

The 16 by-skill rows per exam are in `v2_13.md`. When a misconception is named, it is the injected one in 32.1% (310
of 966; 95% 29.1-35.1%): many rules reproduce the same wrong number, which is why it is only ever "suspected".
Typed coverage rose from 74.6% (.12) to 75.5%; **D13's 95% floor is still not met** (gap 19.5 points; causes in
section 4: formalisation 932 rows, no proof 636). 15 rows that were "correct" with a false line (label noise) are now
17 abstentions "answer right but a line is false" (two rows that were correctly-labelled "correct" are now abstentions).
Not reported because not measured: photo vs typed (no photo data here; that is the other helper's pilot), familiar vs
unfamiliar (the corpus is all unfamiliar), real consented student working (none yet).

## 4g. Routed-model pilot through `/v1/check` (owner-approved, US$10 cap, this pilot only)

`eval/checker/pilot.py`: the FastAPI test client against an in-memory database with the production consent gate,
billing, hook and evidence record; the flag is on only in that throwaway database. Models through the existing
`family_gen.Client` / `Spend` (cache, snapshot pinning, cap, ledger `reports/generation/spend_checker_pilot.jsonl`).
Per D20 the cheapest first: formalise, parse and diagnose with `gpt-5.4-mini-2026-03-17`; second formalisation with
`gpt-5.4-nano-2026-03-17` (the two formalisations must differ). Nano's list price is confirmed (19 Nov 2026, OpenAI's model page: US$0.20 input / US$1.25 output per 1M tokens, batch half); the ledger meters it at the
mini price, so cost can only be overstated. Sample: 150 typed items, seed 20261117, stratified exam x label (25 each),
at least a third of each cell in an unconventional or step-skipping style, chosen by label only.

| Result (150 items, 0 HTTP errors) | |
|---|---|
| Resolved model ids seen | `gpt-5.4-mini-2026-03-17` (primary, parse, diagnose), `gpt-5.4-nano-2026-03-17` (second); resolved id = requested id on every call |
| Prompt / checker version | prompt `e436144de777`, `checker-v2-2026-11-17.13` |
| Wrong verdicts | **0 / 50** judged-wrong working (95% upper 7.1%) |
| False alarms | **0 / 35** judged-correct working (95% upper 10.0%) |
| 0-error bar | **met on this sample** (n is too small to show the 0.1% bound; the corpus run above does) |
| Coverage | 56.7% (85 / 150; 95% 48.3-64.7): correct work 46.7%, wrong work 66.7%; unfamiliar-style 59.5% vs standard 54.0% |
| Abstentions | 65: could not map the question 52 (the cheap formalisers wrote bare answers, left a free variable or used none of the question's numbers: both failed 13, only nano 19, only mini 16; the two disagreed on 4), no proof 12, no answer 1 |
| First wrong line (judged wrong) | 13 / 50 (26.0%; 14.6-40.3); line named was never not the labelled line (0 / 13) |
| Misconception named | 16; the injected one in 5 (31.3%) |
| Validation failures (timeout, malformed reply) | 0 real ones; fault injection through `/v1/check` (timeout, provider error, malformed reply) abstained safely 3 / 3 with no evidence row |
| Evidence rows written / records created | 85 / 16 mistake records, all `suspected` |
| Cost | **US$0.336** for 150 items (US$0.00224 per item, US$0.00396 per judged check); the pilot ledger total including the 4-item smoke run is US$0.347 of the US$10 cap |

Decision under D20: mini+nano passes the 0-error gate, so `gpt-5.4-2026-03-05` was not escalated to. It does not pass
the coverage floor: cheaper formalisers map fewer questions than the corpus run's `gpt-5.4` + `gpt-6-luna` (74%), and
nothing here approaches 95%. The safety layers did their job: every cheap-model formalisation failure was an
abstention, none a verdict. Whether to pay for a stronger second formaliser to recover coverage is an owner decision
(one `gpt-5.4` formalisation cost about US$0.0015 in the corpus ledger, so the second call is not what drives cost).

## 4h. Pilot 2: a stronger second formaliser (owner-approved, US$15 cap; ledger `spend_checker_pilot2.jsonl`)

Same harness, same like-for-like sample (seed 20261117, 150 typed items), then a second, disjoint sample (seed
20261118, 150 items, none of the first). Pair: `gpt-5.4-mini-2026-03-17` (formalise, parse, diagnose) +
`gpt-5.4-2026-03-05` (second formalisation); resolved ids equal the requested ids on every call. A fresh reply cache
was used, so costs are real. Flag on only in the throwaway test database. Prompt `e436144de777`, checker `.13`.

| | mini + nano (pilot 1, sample A) | mini + gpt-5.4, sample A | mini + gpt-5.4, sample B (disjoint) | mini + gpt-5.4, A + B |
|---|---|---|---|---|
| Items / HTTP errors | 150 / 0 | 150 / 0 | 150 / 0 | 300 / 0 |
| Coverage | 56.7% (48.3-64.7) | **71.3%** (63.4-78.4) | **73.3%** (65.5-80.2) | **72.3%** (217 / 300; 95% 66.9-77.3) |
| Wrong verdicts | 0 / 50 (upper 7.1%) | 0 / 62 (upper 5.8%) | 0 / 61 (upper 5.9%) | **0 / 123 (upper 3.0%)** |
| False alarms | 0 / 35 (upper 10.0%) | 0 / 45 (upper 7.9%) | 0 / 49 (upper 7.3%) | **0 / 94 (upper 3.9%)** |
| Abstentions: could not map / no proof / no answer | 52 / 12 / 1 | 27 / 14 / 2 | 24 / 13 / 3 | 51 / 27 / 5 |
| First wrong line (judged wrong) | 13 / 50 | 19 / 62 (30.6%) | 16 / 61 (26.2%) | 35 / 123 (28.5%) |
| Validation failures | 0 | 0 | 0 | 0 (fault injection: timeout, provider error, malformed reply abstained 3 / 3) |
| Cost | US$0.336 | US$0.532 | US$0.456 | US$0.988 of the US$15 cap |
| Cost per judged check | US$0.00396 | US$0.00497 | US$0.00415 | **US$0.00455** |

By exam (sample A / B coverage): SAT 64% / 58%, GRE 68% / 80%, GMAT 82% / 82%. The stronger second formaliser cut
"could not map the question" abstentions from 52 to 27 and 24; every remaining abstention is still an abstention, never
a verdict. Coverage improved by about 16 points and generalised to the disjoint sample; the 0-error bar held on all 300
items. Intervals on 300 items cannot show the 0.1% bound (upper 3.0% and 3.9%); the 6,650-row corpus run (4f) is the
stronger evidence, and this pilot is an integration check, not a replacement for it.

**Routing recommendation (D20, cheapest pair that passes).** Both pairs pass the 0-error gate on every sample. The
cheaper pair is not cheaper per judged check (US$0.0040 vs US$0.0046) because it judges far fewer checks, and it
leaves 16 more points of students on `needs_review`. Recommend **mini + gpt-5.4** as the routed pair for
`checker_v2_primary` (mini) and `checker_v2_second` (gpt-5.4), with `checker_v2_parse` = mini, when the flag is later
staged. D13's 95% typed-coverage floor remains unmet at about 72%; the rollout steps and rollback test are still open.

## 4i. Typed-coverage plan for the D13 floor, and what code alone could do (`checker-v2-2026-11-18.14`, 18 Nov 2026)

**Rule for this work.** The model only formalises; code decides; abstain on doubt. Each change below adds proof that code
runs on the student's own text or on the question's own numbers. None lowers a gate (the key still needs two different
formalisations and exact agreement; "correct" still needs at least as many proven lines as unread ones). The
0-wrong-verdict / 0-false-alarm bar is not traded for coverage: every change was measured on all 6,650 rows, and three
hazards the measurement exposed were fixed first (below).

**Measured, not assumed.** The reply cache gives zero-cost re-scoring (`score.py --v2 --cache-only`; 0 cache misses in the
final run). The prompts are unchanged, so the cache still applies. Paid calls: 54, **US$0.088** (ledger
`reports/generation/spend_checker_v2_coverage.jsonl`, own job, cap US$1; the parse calls for 37 rows whose question now
maps). Models: `gpt-5.4-mini-2026-03-17` only. No other spend; the US$10 cap was not approached.

### Where the abstentions were (typed rows, 4,938; version .13)

| Cause | Rows | Share of typed | What it is |
|---|---|---|---|
| Could not map the question | 691 | 14.0% | 61 of the 423 distinct typed questions; every row of such a question abstains. Bare-number keys (a model wrote the answer) 24 questions; "a calculation that uses none of the question's numbers" (the model did a prime factorisation or a count by hand) 12; target left free 11; two values for the target 6; functions of unknowns 4; other 4 |
| No proof (answer right, too few lines proven) | 410 | 8.3% | all of them correct working. 276 unproven lines were one-letter algebra (`n = 9k + 4`), 474 had words with digits (`Divide by 3: 27/3 = 9`), 63 used function notation (`f(4) = ...`) |
| No plain final answer | 85 | 1.7% | 53 are `Answer: N%`; `-$7`; "so Answer: N" |
| Answer right but a line is false | 14 | 0.3% | label noise (a line really is false, section 1) |
| Parse unreadable | 8 | 0.2% | |

The corpus has **423 distinct typed questions**; a question-level failure costs all its rows (about 11 each). That is also
why coverage gains from mapping are lumpy and why a corpus of this size cannot be tuned against further without
overfitting it: it is the regression set, not a held-out test.

### What was implemented (all code, all covered by `tests/test_v24_checker_v2_coverage.py`)

| Change | Gain mechanism | Why it cannot add a wrong verdict | Must-still-refuse case (tested) |
|---|---|---|---|
| A percentage answer ("25%") is read | 53+ no-answer rows | `25%` matches a key of 1/4 (it is the quantity 0.25) or a key of 25 only when the question asks for a percent; otherwise "unclear" abstains. "20% decrease", "25% more", "4 or -2" are still not read | a percentage never turns a wrong answer right; ambiguous unit abstains |
| "-$7", "so Answer: 2", an answer after a line break | a few rows | same plain-number rule | several values, direction words |
| A quotient of two numbers the question gives is a calculation (`36/4`) | mapping | code runs the division on the question's own numbers | `2/6` (the model counted 2 itself), `3/8` (8 not given), a bare `9` |
| "Equivalent to mx + n" / "for all x": code matches coefficients | mapping | only when the question says so; every candidate variable must give the same single value | "equals ... when x = 2" is not an identity |
| A negative root is dropped for "what is the length of ..." when the target is that one quantity | mapping | the wording rules out a negative; one surviving value still required | "if x^2 = 4, what is x?" keeps both roots and abstains |
| Lower-case `min`/`max` are `Min`/`Max`; `gcd`/`lcm` of powers allowed | mapping | the same functions; towers and factor-based functions of big numbers still refused | `2**5**3` |
| Code reads a name on the left (`Mean = 36/5 = 7.2`, `f(4) = ...`), a prose lead-in (`Divide by 3: ...`), `LCM(8,12)`, `C(5,3)`, a congruence | no-proof rows | only the arithmetic to the right is judged; exact | `The least common multiple = 24` (words) is not read |
| Relations with a letter of unknown value are skipped, the arithmetic beside them is judged | no-proof rows | skipping can only withhold a verdict on that relation | |
| A letter relation that follows from the student's own earlier lines (ideal membership, polynomial, at most 10 premises, never from contradictory premises) is a valid step | no-proof rows (the largest single gain) | proves the STEP is valid; it never produces a false line, and a step that does not follow stays "no proof" | `5n = 45k + 21` after `n = 9k + 4`; a leap; no earlier line |

**Hazards the measurement exposed, fixed before the numbers above (each with a test).** (1) A line with a percent sign
(`20/80 x 100 = 25%`) was proven false because `%` was read as "divide by 100": a percent sign is never proof of a false
line now. (2) `100/12 = 8` (groups that fit) was shown as a false line before the labelled error: a whole number beside a
non-whole quotient (floor or ceiling) is not judged. (3) `(4√16)^3` is a fourth root cubed (8), not 4 x 4 cubed; a true
line was shown as false by the code reader **and** by the model parse (also present in .13): a digit before a root sign
is never read, and a parse cannot settle it.

### Result (all 6,650 rows, from the reply cache; `reports/checker_eval/v2_14.md`, rows `v2_14_rows.jsonl`)

| | .13 | .14 |
|---|---|---|
| **Typed coverage (4,938; D13 floor 95%)** | 75.5% (3,730) | **81.9%** (4,042; 95% 80.8-82.9) |
| All rows coverage | 74.2% | **80.5%** (5,352; 79.5-81.4) |
| Typed with OCR-like noise (1,712) | 70.4% | 76.5% |
| Wrong verdicts (said correct, working wrong) | 0 / 3,367 | **0 / 3,573** (95% upper 0.1%) |
| False alarms (said incorrect, working right) | 0 / 1,568 | **0 / 1,779** (95% upper 0.2%) |
| Line named is not the labelled line | 20 / 872 (2.3%) | 27 / 887 (3.0%): 23 after the labelled line (it carries the error), 4 before it (6 in .13); all 4 are lines that are false arithmetic, i.e. label noise (`48/6 = 24/6`, `2^5 x 3^3 = 2^3 x 3^2 x 2^2`), none is a true line |
| First wrong line found (judged wrong working) | 25.3% | 24.1% (more answer-only verdicts enter the denominator) |
| Typed by exam: SAT / GRE / GMAT | 69.0 / 74.3 / 84.9 | 78.4 / 79.4 / 89.6 |

Typed abstentions now (all 896): could not map the question 502 (bare-number key 225, "uses none of the question's
numbers" 154, functions of unknowns 48, target left free 36, rounding asked 12, two formalisations disagree 19, two
values 8), no proof 360, parse unreadable 8 (30 before the paid fill of the 37 new parse calls), no plain answer 15, answer
right but a line is false 11.

**D13 is still not met: 81.9% against 95%, a gap of 13.1 points.** Be plain about the remaining gap:

| Remaining cause | Rows | Closed by code alone? |
|---|---|---|
| Keys that are bare numbers, counts, primes, probabilities (the model did the number theory or the counting) | about 380 (225 + 154) | **No.** A bare number is the model answering; accepting it would trade the safety bar for coverage. Needs a prompt change so the model writes a calculation (whitelisted `primefactors`, `median`, `mode`, a small counting helper) |
| A formaliser fails while the other succeeds (38 distinct questions) | included above | No: the key needs two |
| Lines that state a meaning (`Range = largest - smallest`, a formula in words) | most of 360 | No: a meaning is not arithmetic; the gate (proven >= unread) stays |
| Label noise | 11 | Relabel after a hand check |

**Cost of the next step (run in 4j; the text below is the plan as written before it).** Asking the formaliser for those whitelisted functions changes `FORMAL_SYSTEM`, so the
cache no longer applies: 423 questions x 2 formalisers (about US$1.3) and a re-parse of every row whose variables change
(up to about US$11 for the typed rows at the pilot's US$0.0022 per item). It would exceed the US$10 cap if every typed row
were re-parsed, so it is an owner decision (below), not something done here. Expected effect: it can recover most of the
380 rows only if both models then agree; it cannot reach 95% alone (the no-proof rows remain). **Honest conclusion:** with
a safe checker the typed floor of 95% is not reachable on this corpus by code, and probably not by prompts; the
evidence supports about 82% now and a ceiling in the high 80s. The decision on D13's number belongs to the owner.

## 4j. Typed coverage with a prompt change, helpers and a typed re-score (`checker-v2-2026-11-18.15`, 18 Nov 2026; owner cap US$40, stop at US$38)

**Rule, unchanged.** Models formalise and parse; code decides every verdict; any doubt abstains; a model's bare answer is never
accepted. Nothing was switched on: `checker_v2` stays OFF, at 0%, in `NEVER_ADVERTISED`. All figures are on the synthetic corpus
(4,938 typed rows, 423 distinct questions), the regression set that the checker was tuned against, not a held-out test.

**What changed (all code-run; tests `tests/test_v24_checker_v2_helpers.py`, `..._coverage.py`, `..._calibration.py`).**

| Change | What the model writes | What code does | Must still refuse (tested) |
|---|---|---|---|
| Formaliser prompt (`FORMAL_SYSTEM`) | a calculation from the question's numbers, never the answer; `median`, `mode`, `mean`, `count_primes`, `count_multiples`, `sum_distinct_prime_factors`, `greatest_prime_factor`, `dice_ways`; `Mod(n, m) = r` for remainders; `search` for "least / greatest integer that satisfies" | runs the helpers (bounded, whole numbers only, one mode only), runs **every residue class** of a remainder problem (a polynomial of k mod m repeats with period m, so the whole period is a proof; accepted only if one value), searches the integers -500 to 500 for the least or greatest solution of the transcribed conditions | `5/36` or `7` (a bare answer), a tie for mode, a remainder that depends on the residue, an unbounded search, conditions that use none of the question's numbers; helpers are not available to a student's line or a parse |
| Percent forms | n/a | `20%` also counts as 0.2, 1.2, 0.8 among "the question's own numbers" (so `0.8*1.25` is a calculation) | a bare `0.37` |
| Chain proofs | n/a | a line that only rewrites the line before is a valid step: a bare expression (or a name equal to one) that expands to the same polynomial; an inequality with the same solution set as the one before or as one the question writes | a changed expression or a flipped inequality is not proved (never proves a false line) |
| Code reads more | n/a | `15% of 240 = ...`, a lead-in with a percent sign, `pi`, a bare cube root sign | `4√16`, a lead-in with arithmetic, `3∛27` stay unread |
| Guards found by the corpus | n/a | `3 parts = 18 cups` (a correspondence) and `120° = 2π/3` (an angle unit change) are never proof of a false line | plain arithmetic is still judged false |
| Second line parser (built) | a second model parses the same lines | a line whose proof leans on a question variable the first parser mapped needs the second parser to give the same status; otherwise nothing is proved from the mapping (a timeout or a malformed reply abstains) | disagreement or no reply |

**Formalisation probe (`eval/checker/formalise_probe.py`; every distinct question, key compared with the corpus key, which comes from a
SymPy formulation).** Dated snapshots only; resolved ids equal requested ids on every call.

| Pair (current prompt) | Questions with an agreed key (of 423) | Agreed and right | Agreed and WRONG | Disagree | A formaliser failed |
|---|---|---|---|---|---|
| `gpt-5.4-2026-03-05` + `gpt-5.5-2026-04-23` | 406 (96.0%) | 406 | **0** | 0 | 17 |
| `gpt-5.4-2026-03-05` + `gpt-5.4-mini-2026-03-17` | 372 (87.9%) | 369 | **0** | 3 | 51 |
| mini + nano (first prompt draft) | 298 | 296 | 2 | 8 | 117 |

The first prompt draft produced **one pair that agreed on a wrong key** (`least integer value of x that satisfies both 2x - 7 < 9
and 5x + 1 >= 16`: `ceiling(8/2)` and `ceiling(16/5)` both give 4; the key is 3). Two models agreeing is not proof when both estimate; the `search` field
(code tries the integers) removed that case, and the corpus found it only because its keys do not come from a model. Single
formalisers still make wrong keys (mini 9 then 4 of 423, nano 10, before the pair rule): the second model is what stops them.

**Typed re-score of all 4,938 typed rows on dated models** (reply cache, then paid calls only for what the cache lacked; resolved ids in
`reports/checker_eval/v2_15*.models.json`). Parse and diagnose: `gpt-5.4-mini-2026-03-17` throughout.

| Typed (4,938) | .14 (gpt-5.4 + undated gpt-6-luna) | .15 routed: gpt-5.4 + **mini** | .15 strong: gpt-5.4 + **gpt-5.5** (final code) |
|---|---|---|---|
| **Coverage (D13 floor 95%)** | 81.9% (80.8-82.9) | 80.0% (78.9-81.2) | **89.4%** (4,413; 95% 88.5-90.2) |
| SAT / GRE / GMAT | 78.4 / 79.4 / 89.6 | 71.7 / 79.7 / 90.1 | **86.1 / 88.2 / 94.9** |
| Wrong verdicts | 0 / 2,819 (upper 0.1%) | 0 / 2,760 (0.13%) | **0 / 3,029 (upper 0.12%)** |
| False alarms | 0 / 1,223 (upper 0.3%) | 0 / 1,193 (0.31%) | **0 / 1,384 (upper 0.27%)** |
| Line named is not the labelled line | 22 / 807 | 18 / 784 | 17 / 845 (2.0%; all are corpus lines that are themselves false arithmetic) |
| Abstained: could not map / no proof / no plain answer / line false / parse unreadable | 502 / 360 / 15 / 11 / 8 | 616 / 332 / 17 / 12 / 8 | 181 / 307 / 17 / 12 / 8 |

All 6,650 rows with the final code and pair (`reports/checker_eval/v2_15.md`): coverage **88.0%** (5,850; 95% 87.2-88.7), wrong verdicts
**0 / 3,835** (upper 0.1%), false alarms **0 / 2,015** (upper 0.2%); typed with OCR-like noise 83.9% (1,437 / 1,712), also 0 and 0.
Second parser on typed (`v2_15_parse2.md`): asked for 683 rows (the lines that lean on a mapped variable), disagreed on 81 lines in 68
rows, coverage unchanged at 89.4% (two rows gained, two lost), 0 wrong verdicts, 0 false alarms; it is a safety layer at no coverage cost,
not a coverage gain.

**Calibration set (`eval/checker/calibration/`).** 90 distinct typed rows, all judged by the checker (30 called correct, 30 called
incorrect with a named first wrong line, 30 incorrect from the answer alone), 10 per exam per kind, seeded. Each was solved and read by hand
by the helper (a model, not a human examiner). Result: **90 / 90 verdicts agree**: wrong verdicts 0 / 60 working-wrong (95% upper 6.0%),
false alarms 0 / 30 working-right (upper 11.6%), named first wrong line 30 / 30 correct (a line that was the first false one; upper bound on
a wrong line 11.6%), any error 0 / 90 (upper 4.0%). These are sanity bounds only: model-written working from the corpus the checker was
tuned on, reviewed by a model. The 0.1% bound that D13 asks for comes from the 6,650-row corpus run and still needs real, consented
student working labelled by a human (section 9, step 0).

**Spend.** Ledger `reports/generation/spend_checker_v2_coverage.jsonl` (own job): **US$10.48** in total (US$0.09 before this work): `gpt-5.4-2026-03-05`
US$3.90, `gpt-5.5-2026-04-23` US$3.81, `gpt-5.4-mini-2026-03-17` US$2.41, `gpt-5.4-nano-2026-03-17` US$0.36 (metered at the mini price, so overstated). The
owner's US$40 cap counts the earlier US$10 as spent: US$20.5 counted, US$17.5 below the US$38 stop. Most of it was the formalisation
probes (three prompt drafts over 423 questions and up to three models); the re-scores re-used the parse cache wherever the first formaliser's
variables were unchanged (US$1.15 for the strong re-score, US$0.02 for the routed one, US$1.49 for the second parser). Per-check cost rises with
the stronger pair because every check pays for a `gpt-5.5` formalisation; measure it before staging.

**Where the 11% abstention is now (typed, 525 rows).** No proof 307 (6.2%): correct working whose lines state a meaning (`Favorable outcomes =
5`, `Range = largest - smallest`, a formula in words, trig ratios with an unknown side, counts like `2 appears 3 times`); could not map 181 (3.7%):
17 questions (trig with `sin`/`tan` of an angle, a rounded answer is asked, the greatest product of two primes, the least number with 12 factors,
percent-concentration problems that leave a quantity free); no plain answer 17; line false 12 (label noise); parse unreadable 8.

**Honest ceiling and the 95% floor (D13 is NOT met).** Typed coverage is **89.4%** against 95%, a gap of 5.6 points, with the zero-error bar
held. What more code could still add: trig helpers and a few counting helpers (at most about 3.7 points if every unmapped question were
recovered, which two agreeing models will not do), more reading of meaning lines (the 307 no-proof rows are the other 6.2 points, and most
are meaning, not arithmetic). A realistic ceiling with the safety rule kept is **about 91-93% on this corpus**, and the corpus cannot show
that figure holds on real students. **A route to a paper 95% exists and was NOT taken:** accept "correct" whenever the final answer equals the
key and no line is proven false, regardless of how many lines are unread. That would judge the 307 no-proof rows (about 95.6% typed) but it
would let a right final answer cover a wrong unread line, which the corpus cannot measure (a row whose answer still matches the key is
labelled correct by construction, section 1). It trades the safety bar for coverage, so it is a decision for the owner (D27), not a
helper's tuning. The floor was not lowered.

**Not done.** Real consented working and a human reviewer for the calibration set; a held-out question set; trig and a counting helper for
the 17 unmapped questions; photo and pad checks (unchanged, v1); a student-facing report button and reviewer queue (section 9). The
routed pair recommendation changes: gpt-5.4 + mini now scores below the corpus run it replaced; gpt-5.4 + gpt-5.5 is the pair that
raises coverage (owner decision on cost, D27).

## 4k. First-wrong-step baseline: the live typed checker (V1) and Checker V2 .15, same corpus (18 Nov 2026; docs/70 step 3)

**All figures are synthetic, model-written working on questions that are not in the bank: a regression measure on a set the checkers were
tuned against, not evidence of real-world reliability.** No checker code was changed. Full tables, both views, exact 95% intervals, the four-level
taxonomy by exam, family and input type: `reports/checker_eval/first_wrong_step_baseline.md` (and `.json`). Everything is recomputed from stored rows
by `scripts/first_wrong_step_baseline.py` (library `src/prepzy_check/first_wrong_step.py`); `tests/test_v25_first_wrong_step.py` pins the definitions.

**Frozen before computing.** "Supported and readable" is defined in `eval/checker/SUPPORTED_DEFINITION.md` (version `fws-supported-2026-11-18.1`, hash pinned
by the test, committed before any figure existed). It reads only the corpus row (key verified by code, an answer line, and every line up to the labelled
first wrong line contains an equation with an operand on both sides). No checker output enters it. It covers **70.2% of typed wrong working (2,223 of
3,166; 95% 68.6-71.8)**. The rest (prose or "meaning" lines such as `Favorable outcomes = 5`, no answer line) stays in view (a).

**Which paths.** *V1 live, code only*: `Checker` with the off-bank resolver (`RuleExtractor`), no model (what `api.py` builds with no model key). *V1 live, with a
model*: the same plus `LLMExtractor` and the step judge on one model; only the cheapest dated snapshot was used, `gpt-5.4-nano-2026-03-17`, typed rows only
(US$7.82 of the US$8 cap, ledger `reports/generation/spend_v1_baseline.jsonl`, metered at the mini price (US$0.75 / US$4.50 per 1M) although nano lists at US$0.20 / US$1.25, so the spend is overstated, not understated).
Production's configured model (`gpt-6-luna`, undated) cannot be used under D5, so the with-model V1 figures describe the cheapest dated model, not production
exactly. *V2 .15*: `reports/checker_eval/v2_15_rows.jsonl`, final code, gpt-5.4 + gpt-5.5, parse mini.

**Reconciliation.** `v2_15_strong_rows.jsonl` / `v2_15_strong.md` (814 lines found of 3,166; 87.3% coverage) is an earlier snapshot, before the last .15 code commit ("a unit
correspondence or an angle unit change is never proof"). The figures in docs/70 and section 4j (828 of 3,166; 89.4%) are `v2_15_rows.jsonl`. This section uses the final rows;
the strong snapshot is kept in the report for comparison (814/3,166 = 25.7%).

**Typed working (4,938 submissions: 3,166 wrong, 1,772 right), view (a) all wrong working with abstentions as misses | view (b) supported and readable:**

| Metric | V1 live, code only (a) | (b) | V1 live, nano model (a) | (b) | V2 .15 (a) | (b) |
|---|---|---|---|---|---|---|
| First-line recall | 2.4% (75/3,166) | 3.3% (73/2,223) | 7.7% (244/3,166) | 8.5% (190/2,223) | 26.2% (828/3,166; 24.6-27.7) | 32.4% (721/2,223; 30.5-34.4) |
| First-line precision | 77.3% (75/97) | 76.8% (73/95) | 52.5% (244/465) | 51.8% (190/367) | 98.0% (828/845; 96.8-98.8) | 97.8% (721/737; 96.5-98.8) |
| Misconception accuracy | 8.3% (1/12) | 10.0% (1/10) | 8.3% (1/12) | 10.0% (1/10) | 31.4% (269/858) | 25.6% (148/579) |
| Abstention rate | 94.7% (4,676/4,938) | 93.0% (3,302/3,549) | 80.3% (3,964/4,938) | 76.7% (2,722/3,549) | 10.6% (525/4,938) | 7.2% (257/3,549) |
| Verdict accuracy, end to end | 4.0% (199/4,938) | 5.3% (187/3,549) | 15.7% (776/4,938) | 18.1% (643/3,549) | 89.4% (4,413/4,938) | 92.8% (3,292/3,549) |
| Verdict accuracy, of judged | 76.0% (199/262) | 75.7% (187/247) | 79.7% (776/974) | 77.8% (643/827) | 100.0% (4,413/4,413) | 100.0% (3,292/3,292) |
| Wrong verdicts, of judged wrong | 1/158 | 1/147 | 21.4% (111/519; 17.9-25.2) | 26.0% (109/420) | 0/3,029 (upper 0.12%) | 0/2,139 |
| False alarms, of judged right | 59.6% (62/104; 49.5-69.1) | 59.0% (59/100) | 19.1% (87/455; 15.6-23.0) | 18.4% (75/407) | 0/1,384 (upper 0.27%) | 0/1,153 |

(The metric dictionary, with numerator, denominator and eligible set for each row, is in section 1 of the report. A line counts as found only when the released verdict is
*incorrect* and the line is the labelled one; a "take another look" line on a held result is not a verdict and is reported apart.) Per exam, V2 recall (a) is GMAT 36.1%,
GRE 24.0%, SAT 20.2% (supported subset 44.7 / 29.4 / 24.5); V1 recall is 0% on GMAT in both paths. V2 recall by error category (supported subset): arithmetic 77.8%, sign 92.9%,
transposition 85.7%, conceptual 14.9%, wrong formula 15.6%, misread a question number 3.6%. Typed with OCR-like noise (1,712): V2 recall 9.1% (a), 12.3% (b), precision 97.5%, 0 wrong verdicts, 0 false alarms.

**What the V1 baseline shows.**

1. V1 is mostly silent here: with no bank match and no extracted key it holds the result (`needs_review`) on 94.7% of typed submissions (code only) and 80.3% (with the nano model). It does show a "take
   another look" line on held results: counting any line shown to the student, recall is 27.2% at 92.4% precision (code only) and 57.6% at 57.9% (nano). Those are hints, not proofs, and the nano figures depend on the cheapest model.
2. **V1 releases wrong verdicts and false alarms on this corpus.** Key audit: of the 22 distinct questions where the rule extractor resolved a key (code only), **13 keys were wrong** (corpus keys come from a SymPy formulation checked by a second model); every
   false alarm but one came from a wrong key (62 of 62 code only; 86 of 87 with the model, where 6 of 36 model-extracted keys were also wrong). With no key, V1 calls working correct when the engine proves every line, so wrong working made of internally consistent lines
   (a misread number, a wrong formula) is called correct: 111 of 519 judged wrong working with the nano judge.
3. **A crash.** `OffBankResolver._verify` raises `TypeError: Cannot convert expression to float` on a question whose solved value still has a free symbol (`4x^2 - 12x + k = 0 ... exactly one real solution`): 22 typed rows (2 distinct questions) and 8 noisy rows
   have no result; counted as abstentions. Not fixed here (no checker changes); it needs a test and a guard.

**Four-level taxonomy** (every wrong submission; "wrong line identified" is its own outcome; V2 typed, 3,166 wrong): correct line 828, **wrong line 17**, no line identified 2,184 (an *incorrect* verdict from the final answer with no line proven), abstained 137,
incorrect verdict 0. By level 2 the no-line cases are conceptual (1,239), wrong formula (345) and misread a question number (387); arithmetic, sign and copying slips are located 71% to 93% of the time. By level 1, 924 wrong submissions have a prose or meaning line (11% located), 19 have no answer
line, and 2,223 are readable (32% located), so unreadability explains only part of the gap. Level 4: of the 2,184 no-line cases V2 named a misconception for 767, correctly for 257. V1 (code only): 75 / 4 / 78 / 3,008 / 1. Split by exam, family and input type: report sections 5.

**Gaps.** (1) The corpus is synthetic and was tuned against; the gates need the human gold set (docs/70). (2) Handwriting is absent. (3) V1 with the production model was not measured (undated model, D5), and V1 with a model was not run on noisy rows. (4) "Family" is the corpus skill; the bank's question families are not in this corpus.
(5) The supported subset is a structural test; a line that passes can still be unprovable. (6) Labels come from construction: 51 correct-by-luck rows are labelled right although a line is false, and 17 lines V2 names are corpus lines that are themselves false (counted as wrong lines by the strict rule). (7) V1 key
extraction and the crash above are open defects found by the measurement.

## 4l. Approval-criteria work: cascade, code-side proof, measurement (`checker-v2-2026-11-18.16`, 18 Nov 2026; helper job R7 check; ledger `spend_checker_r7chk.jsonl`, US$7.67 of a US$15 cap)

**Rule, unchanged.** Models formalise and parse; code decides every verdict; any doubt abstains; a model's bare answer is never accepted; no gate moved
(two different formalisers must agree on the key, "correct" still needs proven lines >= unread lines). "A right final answer with unread lines counts as
correct" was NOT built (D27a (3) still needs its guard and the owner's go). Flag `checker_v2` stays OFF, 0%, never advertised; no routing, config or default
changed (the routing decision sheet is another job). All figures: 4,938 typed rows, 423 distinct questions, synthetic, the regression set the checker was tuned
against, dated snapshots only (resolved ids equal requested ids on every call: `reports/checker_eval/probe_r7_16.json`).

**1. The cascade (`checker_v2.check_cascade`, `eval/checker/cascade.py`).** First pass: `gpt-5.4-2026-03-05` + `gpt-5.4-mini-2026-03-17` (cheap pair). A verdict from it is
final (it passed exactly the gates of `check`). Only when it abstains does `gpt-5.5-2026-04-23` replace the mini as second formaliser; that pair passes the same gates, so an
abstention stays one. Identical calls (first formaliser, parse) are made once. Options: `escalate="mapping"` (only when the question could not be mapped, the only abstention a
second formaliser can change), `dissent_abstains` (the strong model may not overrule a cheap formaliser that wrote a different key). Cost per check = the metered cost of the
distinct calls a check made, taken from the ledgers (each reply stores its cost); the misconception diagnosis is not included.

| Typed, 4,938 rows, current code and prompt | Coverage (95%) | Wrong verdicts | False alarms | First wrong line named / line is the labelled one | Cost per check mean (median, p95) |
|---|---|---|---|---|---|
| Cheap pair (gpt-5.4 + mini) | 83.5% (4,125) | 0 / 2,789 (upper 0.13%) | 0 / 1,336 (0.28%) | 776 / 792 | US$0.0056 (0.0055, 0.0064) |
| Strong pair (gpt-5.4 + gpt-5.5) | **91.9%** (4,536; 91.1-92.6) | 0 / 3,071 (0.12%) | 0 / 1,465 (0.25%) | 833 / 854 | US$0.0152 (0.0145, 0.0209) |
| **Cascade, abstain escalates** | **91.9%** (4,536) | 0 / 3,071 (0.12%) | 0 / 1,465 (0.25%) | 833 / 854 | **US$0.0077** (0.0056, 0.0198); 813 rows (16.5%) escalated, 411 judged by the strong pair |
| Cascade, mapping failures only escalate | 91.9% (4,536) | same | same | same | **US$0.0072** (0.0056, 0.0194); 567 escalated |
| Cascade, dissent abstains (stricter) | 90.5% (4,468) | 0 / 3,029 | 0 / 1,439 | 826 / 847 | US$0.0075 |

The cascade matches the strong pair's coverage and every error count at **51% (abstain) to 53% (mapping-only) lower cost**. Where both pairs judged (before this code, 4,038 rows)
they never differed in verdict, key or named line. A cheap-pair verdict is the one place the cascade trusts a weaker second model; the key rule (two models agree, 0
agreed-wrong keys: formalisation probe below) is what protects it, and the dissent option closes the remaining case at a cost of 1.4 points. Earlier code on the same rows (old prompt, reply cache, zero spend): cheap 81.9%, strong 89.4%, cascade
89.5% at US$0.0063 (US$0.0058 mapping-only). The documented 80.0% for the cheap pair in 4j was scored before the last code changes; the same pair on the .15 code is 81.9%.

**2. Formalisation probe with the new prompt (all 423 questions).** Agreed keys, all right, none wrong: gpt-5.4 + gpt-5.5 413 (97.6%; 1 disagree, 9 a formaliser failed); gpt-5.4 + mini 373 (88.2%; 7 disagree, 43
failed); mini + gpt-5.5 378. Single models: gpt-5.4 413 right / 1 wrong, mini 378 / 7 wrong, gpt-5.5 421 / 1 wrong. A single model still writes a wrong key
(8 times across the three); the second model is what stops it.

**3. Code-side additions (each helps code prove; each has a must-still-refuse test in `tests/test_v24_checker_v2_cascade.py`).**

| Change | Gain | Must still refuse |
|---|---|---|
| Remainder period is the lcm of the Mod moduli, not of the coefficients (3n + 5 mod 7 had period 105, over the 400 cap); the target must be one `Mod(...)` with numeric moduli | 12 rows of one question | a remainder that depends on the residue; `n*Mod(n,7)` |
| `sind/cosd/tand` (degrees, exact; formaliser and student lines), `least_prime_factor`; a counting bound one away from a given number inside `count_primes/count_multiples` ("less than 30" is `count_primes(1, 29)`) | trig, prime and counting questions | an irrational ratio (no rounded keys); a bare `10`; `29 - 19` |
| `search` over two unknowns on the integers or the primes, `goal` least / greatest / only (one objective value on every solution); `divisor_count(x)` evaluated per candidate | "two primes with sum 30, greatest product", "product 77, their sum", "smallest integer with 12 factors" | best solution at the end of the range, several objective values, no solution, conditions using none of the question's numbers |
| Arithmetic written inside a sentence (`read_embedded`), unit words after the last number | meaning-style lines that hold checkable arithmetic | proves TRUE only, never a false line; `3 parts = 18 cups`, `x + 2 = 2`, `50% of 20 = 20`, `2 + 3 = 5 plus 4 = 9` are not read as true |
| A line naming a statistic or a count of the question's own list (`Median = 11`, `Largest value = 19`, `5 appears 2 times`) is proved against the list code reads from the question | data questions | proves TRUE only; two lists or no list: not read |
| Degree trig in a student's line is exact (`sin(30°) = 0.5`); a quotient of letters ("1/2 = 5/h") follows from the student's own earlier line after clearing the denominator | trig setups | a wrong step (`h = 11`) is not proved |

Code-only effect (old prompt, reply cache, zero spend): strong pair 89.4% to 91.5%, 0 wrong verdicts, 0 false alarms. With the new prompt (4 above) 91.9%. Of the 307 no-proof rows of
4j, 69 were recovered by code alone; 254 typed rows still abstain as "no proof" (5.1%), by analysis lines that state a meaning (`Favorable outcomes = 2`, `Area = 12 x 7`, `V = (1/3)(3)(6^2)(4)`, `The middle number
is 9`): arithmetic code can run is already run; the meaning is not arithmetic. Unmapped: 112 rows (2.3%): rounding asked (37 degrees to the nearest integer), "least positive integer dividing a product of three consecutive integers", cube-root counting, `sin(theta) = 5/13`
(sign of a root), questions where one formaliser still writes the answer.

**4. Criteria, honestly.**

| Criterion | Measured (strong pair or cascade, typed) | Met? |
|---|---|---|
| Wrong verdicts and false alarms <= 0.5% by 95% upper bound, 0 observed | 0 / 3,071 (upper 0.12%); 0 / 1,465 (0.25%); also 0 / 2,789 and 0 / 1,336 for the cheap pair | **Yes on this corpus** (synthetic, tuned against, not independent: not a certificate) |
| Typed coverage 95% | 91.9% (91.1-92.6); gap 3.1 points = 254 no-proof + 112 unmapped + 36 other | **No** |
| First-line precision about 98% | 833 / 854 = 97.5% (95% 96.2-98.4). Of the 21 not equal to the labelled line, 18 name a later line that is truly false (the labelled line is not provably false by code) and 3 name an earlier line that is itself false arithmetic in the corpus (label noise: `(2x4x3x2)/(3x2x1) = 24/6 = 4`); none is a true line, 0 on correct working | **Marginal** (just under, all named lines are real false lines) |
| Abstention preserved when verification is insufficient | every new proof is true-only or code-run; no gate moved; 0 errors | Yes |
| Code decides verdicts | models only formalise and parse; the cascade chooses a model, never a verdict | Yes |

Reaching 95% would need the 254 meaning-level rows judged. The only route found is the one that was not taken (a right final answer with unread lines counts as correct); a ceiling with the safety rule kept is about 92-93%
on this corpus. Real consented working with human labels (section 9 step 0) is still the missing evidence.

**Not done.** Rounded keys (kept out on purpose); word-name symbols (`Greatest integer - 3 = 20`); question-defined functions; the independent calibration and held-out sets;
photo and pad routing; production routing, which is another job's decision sheet. A fix on the live V1 path: `OffBankResolver._verify` raised `TypeError` when a solved value still had a free symbol (22 typed rows, 2 distinct questions, found by the first-wrong-step baseline); it now abstains with a
reason (`tests/test_offbank_shapes.py`). **V1 safeguard concern (reported, not changed):** the baseline found V1's rule-extracted keys wrong for 13 of 22 questions, the cause of all 62 code-only false alarms; V1 key extraction was not touched beyond the abstain fix.

## 5. Production wiring (off by default)

| Piece | Where |
|---|---|
| Feature flag `checker_v2` (off, 0%; stages 5/25/100% by a stable hash of the student, one stage at a time, like transcription V2). Automatic kill switch and stage gates: section 9 | `flags.py`, `checker_rollout.py`, migration 0028 |
| Three AI routing features, `checker_v2_primary`, `checker_v2_second` (must differ from primary) and `checker_v2_parse` (defaults to primary), metered under `check` | `ai_routing.py` |
| `/v1/check` sets `offbank_v2` only when the flag is on for the student, a model is configured and the two models differ; the existing external-check consent gate still applies | `api.py` |
| A v2 verdict is returned only when code proved it; an abstention, timeout or malformed reply falls back to v1, which holds anything it cannot prove without a key; a possible misconception and the five outputs are attached (4d) | `checker.Checker._check_v2` |
| Every judged off-bank check writes an `offbank_evidence` record (4e), in `remember()` for typed, photo, confirmed transcription and writing pad | `api.py` `_learn_offbank`, `learning.observe_offbank` |
| Tests | `tests/test_v24_checker_eval.py`, `tests/test_v24_checker_v2_coverage.py`, `tests/test_v24_checker_v2_rollout.py` |

Typed working is student data: v2 sends it to the configured model only for a student whose consent covers external
checking (`require_external_check_consent`), as the v1 model path already did. Nothing is cached on disk in
production; the evaluation cache in `reports/generation/cache` holds synthetic corpus text only.

## 6. Spend (D12)

| Job | Cap | Spent |
|---|---|---|
| Checker corpus | US$60 | US$2.86 |
| Checker v2 evaluation | US$40 | US$44.75 |
| First-wrong-step baseline, V1 with a model (18 Nov 2026; `gpt-5.4-nano-2026-03-17`, typed rows, ledger `spend_v1_baseline.jsonl`) | US$8 | US$7.82 (metered at the mini price) |
| Checker v2 coverage re-score (18 Nov 2026; 54 `gpt-5.4-mini-2026-03-17` calls, own ledger `spend_checker_v2_coverage.jsonl`) | US$1 | US$0.09 |

The evaluation went over its job cap by US$4.75: each run had its own cap, but the job total was not enforced across
runs. The overrun is drawn from the US$20 reserve. Fix: `score.py` now reads the job's total from the ledger and
refuses to start a run that could pass the job cap.

## 7. Queued

- Close the D13 gap (section 4, 4i): the next step is a formaliser prompt change for whitelisted counting, primes, median and mode helpers (owner decision on spend); relabel noisy rows; GMAT Data Insights and GRE QC formats are out of this corpus.
- ~~Re-run the corpus scoring with the flag path end to end through `/v1/check`~~ done for 150 items (section 4g); the
  full corpus through the route would cost about US$30 with the cheap pair and was not run.
- Not done in Task 6: a second parser that must agree on quantity mapping (the only route to locating more
  meaning-level errors); an independently labelled calibration / held-out set from real consented working (none exists;
  the synthetic corpus is regression only); photo and writing-pad checks routed to v2 (only typed is; their evidence
  record is written for every input); ~~the flag rollout (5% / 25% / 100%) and the rollback test~~ (machinery and test done, section 9; the rollout itself is not started); the Task 5
  second families for patterns with no confirming family (the student is told confirmation is unavailable).
- A fresh reviewer for Session 4.1.

## 8. Release benchmark after this session
`python -m prepzy_check.tools benchmark --per-template 150` was re-run on 17 Nov 2026 after both v1 fixes. Every slice
gives the same result as `reports/v022_round3_benchmark.md` (27 of 36 slices; the in-scope headline is unchanged):
the benchmark's off-bank cases are resolved to a key by the off-bank resolver, so the new hold does not apply to them,
and none of its stems is a near-but-different match. The abstention blocker is unchanged.

## 9. Rollout runbook and kill switch (built; the flag is OFF and nothing here turns it on)

**Status.** `checker_v2` is off, at 0%, and in `upgrade.NEVER_ADVERTISED`: no page, prompt, plan line or email may
mention it. This section is how it would be switched on later. Turning it on is an owner decision (D13 is not met, see
4i); the machinery exists so that, if the owner decides to stage it, the first student is already protected.

**Staging (flags.py).** Stages 0 -> 5 -> 25 -> 100, one at a time (`percent` must be an approved stage; skipping one is
refused; stepping down is always allowed). A student is in the cohort when a stable hash of (`checker_v2`, student id)
falls under the percent, so raising the stage keeps everyone who already had it, and one student never flips between
paths. The flag also needs a configured model pair that differs (`checker_v2_primary` != `checker_v2_second`; the
recommended routed pair is mini + `gpt-5.4`, section 4h) and the student's external-check consent. Typed working only;
photo and pad checks stay on v1.

**Reviewed outcomes (migration 0029, `checker_rollout.py`).** Production has no ground truth, so counters come from
review. A staff reviewer (or a staff-confirmed student report) records, for an `offbank_evidence` row judged by Checker v2:

| Outcome | Meaning | Effect |
|---|---|---|
| `wrong_verdict` | said "incorrect" and the working was right, or the line it named is true | **rolls the rollout back at once** |
| `false_alarm` | said "correct" and the working was wrong | **rolls the rollout back at once** |
| `confirmed` | the reviewer agrees | counted only |

`python -m prepzy_check.checker_rollout status | record --evidence ID --outcome ... --reviewer NAME --note TEXT | resolve --audit ID --reviewer NAME --note "cause and fix"`.
The audit table has no student column (an opaque evidence id only), so it is not student data and survives an erasure.

**Kill switch.** The bar is zero (D13), so there is no rate to stay under. Recording either error calls
`Flags.check_checker_v2()` before the command returns: the flag is **paused** (`paused_reason`, `rolled_back_from`,
`updated_by: automation:checker_v2_monitor`), which serves nobody; `/v1/check` then takes the v1 path, which holds
anything it cannot prove without a key (`needs_review`) and never releases an unverified off-bank verdict. A daily job
(`checker-v2-kill-switch` in `scripts/daily_jobs.py`, `python -m prepzy_check.flags --check-checker-v2`) repeats the check
for any unresolved row that arrived another way. A flag that is off is left alone. The flag cache refreshes within 5
seconds. Tests: `tests/test_v24_checker_v2_rollout.py` (rollback restores the old path: same verdict and decision trace as
before the flag was on, no model call; a wrong verdict and a false alarm each halt; a confirmed review does not).

**Gates enforced in code (a staff action that breaks them is refused with the reason).** While any wrong verdict or false
alarm is unresolved: the stage cannot be raised, the flag cannot be resumed, and it cannot be turned on. Resolving needs a
note with the cause and the fix. Resuming after a resolve is a separate, audited flag change.

**Steps (owner and staff).**

| Step | Before it | Do | Stop and roll back if |
|---|---|---|---|
| 0. Preconditions | D13 decision recorded; an independently labelled calibration set exists (real consented working, not the synthetic corpus; the 90-row hand-checked set in section 4j is model-written and reviewed by a model, so it does not count); `status` shows 0 unresolved; model pair routed; spend cap set | nothing is switched on yet | any precondition is missing |
| 1. 5% | a clean regression run (section 4i) on the version being staged; staff reviewer named | set `on` and `percent` 5 in the CMS | any `wrong_verdict` or `false_alarm`; a validation-failure spike; AI spend over the cap |
| 2. Review 5% | at least 50 judged checks reviewed (`next_stage_needs_judged`), every judged check that named a first wrong line looked at, 0 unresolved | raise to 25 | as above |
| 3. 25% | at least 200 judged checks reviewed, 0 unresolved, abstention within the evaluated range | raise to 100 | as above |
| 4. 100% | same, plus the owner's sign-off on the figures with intervals | keep monitoring; the daily job stays on | as above |

A roll back is: the flag pauses by itself; staff may also set `on` false or step the percent down. After a roll back,
fix the cause in code with a test, re-run the regression, `resolve` the audit row with the cause and the fix, then
resume at the stage below the one that failed. A review of "confirmed" never substitutes for the zero bar.

**What this does not do (open).** There is no student-facing "this check is wrong" button feeding the audit table; reports
reach it only through staff. Reviewer tooling in the CMS (a queue of judged checks to sample) is not built. The calibration
set from real consented working does not exist. These are the reasons step 0 lists them as preconditions.

