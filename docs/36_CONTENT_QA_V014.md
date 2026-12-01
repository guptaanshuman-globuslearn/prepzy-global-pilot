# 36 · Content QA v0.14 (branch v14-content)

> **v0.22.1 (16 Nov 2026):** the review queue is now reviewed by the app itself: `python -m prepzy_check.tools auto-review --exam <exam>` (docs/58 section 4). Code decides; a model only translates; only exact solvers may reject; nothing needs `--human-verified`, which remains an optional override.


> Historical record (v0.14, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Four tasks: a two-defensible-answers review of every English item, longer SAT and GMAT Critical Reasoning
items, independent solving of all AQuA-RAT rows, and an ingestion pack. One reviewer (an AI model, Sonnet 5.5)
did everything below; **no human has reviewed any of it**. Commits: `2ee24fb` (task 1), `2923a58` (task 3),
`2dd6698` (task 2), `11ec5f6` (task 4), plus this report.

## Changed

### 1. English review (`2ee24fb`)

Every item in the six English cartridges was read as a strict test editor (one defensible answer? each
distractor's label true? answerable by word matching or by length alone? stem ambiguous?).

| Bank | Reviewed | Flagged | Fixed |
|---|---:|---:|---:|
| `sat_rw` | 162 | 74 | 74 |
| `gre_verbal` | 81 | 21 | 21 |
| `gmat_verbal` | 60 | 45 | 45 |
| `act_english` | 60 | 21 | 21 |
| `ielts_english` | 12 | 7 | 7 |
| `toefl_english` | 54 | 33 | 33 |
| **Total** | **429** | **201** | **201** |

Issue types (an item can carry several): `key_length_cue` 140, `answer_leak` 32, `evidence_span_truncated` 28,
`distractor_flaw_relabelled` 6, `title_mismatch` 5, `matching_identity_pairs` 4, `mislabelled_distractor` 3,
`distractor_wording` 2, `unsupported_key` 2, `two_defensible_answers` 2. The log is
`content/qa/english_review_v014.jsonl` (id, bank, issue_types, explanation, proposed_fix, before/after key,
status, fixed_in). All fixes are in the authoring sources (`english_*.py`, `english_content.py`,
`english_coverage.py`); generated JSONL was rebuilt with `scripts/build_english_banks.py`, never hand-edited.
Also fixed in code: `_sentences()` dropped the first character of some cited sentences (28 truncated
evidence quotes); the TOEFL build-a-sentence tiles used ids that gave away the order.

New audit check `key_length_cue` (warning when the key is at least 1.3 times the longest distractor and 50
characters or more) in `content_audit.py`, with tests that hold every bank at zero. The review found length
alone identified the key in 140 items, so this guard is the lasting part of the fix.

### 2. Longer SAT passages and GMAT Critical Reasoning (`2dd6698`)

* `src/prepzy_check/english_long_sat.py`: 42 new SAT R&W items (ids `sat-rw-long-*`): 6 each of central idea,
  inference, textual evidence, words in context, text structure/purpose, cross-text, plus 6 quantitative-evidence
  items whose tables are evaluated by code. Non-table passages run 70 to 121 words (mean 87); the table items
  add 2 to 3 sentences of context above the table.
* `src/prepzy_check/english_long_gmat.py`: 20 new GMAT CR items (ids `gmat-v-crl-*`): assumption 4, strengthen 4,
  weaken 4, evaluate 3, flaw 3, paradox 1, method 1. Each has a separate argument, a question stem, five
  options, one key citing the argument's own wording, and four labelled distractors (scope shift, reversal,
  overstatement, irrelevant detail).
* Both go through `reading_item` and `validate_entailment_item` (exact cited spans, 20 percent key/span stem
  overlap, no 5-word copy run, at least two flaw labels, trap `why` equal to the flaw note, table claims
  evaluated by code), then the content audit. Wired in `english_coverage.py`; banks rebuilt.
* All passages are original and invented for practice. The studies, figures and quotations in them are
  fictional.
* **Intended test change:** `tests/test_english_reading.py::test_gre_passages_are_separate_from_and_denser_than_sat`
  required GRE passages to average at least 2x the SAT average. SAT passages are now longer on purpose (mean
  about 60 words across the bank, up from about 40), so the margin is now 1.5x (measured 110 vs 60 words,
  ratio 1.84). The no-shared-wording and 90-word-minimum assertions are unchanged.

### 3. AQuA-RAT (`2923a58`)

`scripts/aqua_verify_v014.py` plus `scripts/aqua_v014/` (a core and seven batch files of small solvers, plain
Python and fractions; no crowd rationale used). It solved all 500 rows of `gre_quant/review/aqua_rat.jsonl`
and of `gmat_quant/review/aqua_rat.jsonl` (the two files hold the same 500 dataset rows, so the verdicts
match) and wrote `content/qa/aqua_verdicts_v014.jsonl` (1000 rows: id, computed answer, matches_key,
confidence, working, note).

| Per exam (500 rows) | Count |
|---|---:|
| Approved through the review CLI (code-verified by the CLI's own solver) | 7 |
| My solver agrees with the key, high confidence, still in review | 379 |
| My solver agrees with the key, medium confidence, still in review | 31 |
| My answer differs from the key and another option equals it | 13 |
| My answer differs from the key and no option equals it | 42 |
| Unsure (ill-posed, ambiguous or unsolved) | 28 |

The 55 mismatches are candidates for a wrong key or a broken question, not proven errors; a human must
confirm them. Rows 144, 395, 426, 441, 457 and 480 were first mis-solved by my code and corrected after a
second look, so treat "high" as a statement about my solver, not about the item.

**Why only 7 were approved.** The review CLI re-solves a row with its own solver (`verify_item`) and approves
without a human flag only when that solver verifies it; it handles only a few strict question shapes. The
brief said to approve only what my code verifies independently, and `--human-verified` is the human's
statement, which an AI reviewer cannot make for itself. So 410 rows whose key I reproduced stay in the queue
for a human, with my verdict file as the aid. Approvals added 7 rows to each of
`gre_quant/imported/aqua_rat.jsonl` and `gmat_quant/imported/aqua_rat.jsonl` and 7 lines to each
`review/decisions.jsonl` (reviewer string: "claude-content-qa-v014 (code-verified, no human sign-off)").
Approval also re-levels difficulty, which changed generated and imported files of those two cartridges.
Tests that used the first queue rows as fixtures (`tests/test_review_cli.py`, `tests/test_v012_data.py`) were
updated because those rows are now approved; this is an intended behaviour change, no assertion was removed.
`tests/test_aqua_verdicts_v014.py` checks the verdict file.

### 4. Ingestion pack (`11ec5f6`)

* `content/INGESTION_SPEC.md`: where files go and what the loader skips, common fields, every answer format
  with its enforced shape, traps and flaw labels, the `entailment_v2` contract and table claim kinds,
  provenance, review status and the review CLI, validation commands, an author checklist, English skill
  tables and 23 examples (one per item type plus the queue, decision and imported rows) copied unchanged from
  the bank.
* `scripts/validate_ingest.py BATCH.jsonl --exam <id>`: validates draft rows (the loader skips and never
  validates rows whose `review_status` is not approved) with the loader's and the audit's rules; writes nothing.
* `tests/test_ingest_spec.py`: every example in the spec equals a bank row; the validator accepts a clean row
  and rejects a broken one and a duplicate id.

## Verified

Run from `/home/claude/wt-content`, all with `PYTHONPATH=src`.

```
$ python scripts/build_english_banks.py --check
ok                                                   (exit 0)

$ python -m prepzy_check.tools content-audit      (English cartridges)
act_english: checked=60 errors=0 warnings=0
gmat_verbal: checked=80 errors=0 warnings=0
gre_verbal: checked=81 errors=0 warnings=0
ielts_english: checked=12 errors=0 warnings=0
sat_rw: checked=204 errors=0 warnings=0
toefl_english: checked=54 errors=0 warnings=0

$ python -m pytest -q
467 passed in 75.27s (0:01:15)

$ python scripts/aqua_verify_v014.py --summary    (per exam: key_correct high approved 7, key_correct high
  in_review 379, key_correct medium 31, key_wrong_other_option_is_correct 13, no_option_matches_computed_answer 42,
  unsure 28)
```

The brief expected 3 known failures in `tests/test_offbank_shapes.py`; they did not fail in this worktree
(467 passed). I did not touch that file or the engine files.

New-item counts in the rebuilt banks: SAT R&W 162 to 204 items; GMAT Verbal 60 to 80. Other banks unchanged
in size.

Sources checked:

* Digital SAT Reading and Writing item passages run 25 to 150 words: College Board,
  https://satsuite.collegeboard.org/sat/whats-on-the-test/reading-writing, fetched 2026-11-09 (the figure was
  taken from that fetch earlier in this task and was not re-fetched when writing this report).

## Assumed or open

* **GMAT CR types: to be verified.** I could not confirm the current GMAT Focus Edition Critical Reasoning
  task list from an official page. The seven types used (assumption, strengthen, weaken, evaluate, flaw,
  paradox, method) are the common description; the module docstring and the spec say so.
* **No human review.** The English review, the 62 new items, and every AQuA verdict are one model's work.
  Items marked fixed are fixed against this repository's validators and audit, which check structure and
  entailment cues, not whether a real test editor would accept the wording. A human editor should sample them.
* **AQuA queue:** 410 key-correct rows (379 high, 31 medium) await human approval with `--human-verified`;
  55 rows need a human to decide whether the key is wrong or the question is broken; 28 are unsure. Rows I
  could not solve are not evidence the key is wrong. The CLI cannot be given a code verdict from outside
  `verify_item`; widening its solver set is a separate change.
* **Same 500 rows in two exams.** `gre_quant` and `gmat_quant` hold identical dataset rows, so any approval
  duplicates the item across two banks.
* **Difficulty re-levelling** from approvals touched generated and imported files of `gre_quant` and
  `gmat_quant`.
* **Test change:** the GRE-versus-SAT passage-length margin went from 2x to 1.5x (section 2). If the
  coordinator wants the 2x margin back, the new SAT passages would have to be shortened or GRE passages
  lengthened.
* **Commit attribution:** `RULES.md` says to end commits with `Co-Authored-By: Claude Opus 5.5` and the
  session line; a later system instruction in this session said `Co-Authored-By: Claude Sonnet 5.5`. I used
  the Sonnet 5.5 line, my actual model, on all commits. The coordinator may want to amend.
* **Not done:** no new long-passage items for ACT, GRE, IELTS or TOEFL (not requested); no listening or
  speaking content; no audio.
