# 30 · LSAT logic expansion and the AQuA review CLI (v0.13, branch track-lsat)

> **v0.22.1 (16 Nov 2026):** the review queue is now reviewed by the app itself: `python -m prepzy_check.tools auto-review --exam <exam>` (docs/58 section 4). Code decides; a model only translates; only exact solvers may reject; nothing needs `--human-verified`, which remains an optional override.


> Historical record (v0.13, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Two features, one commit each, plus this report. Base commit `03618e4`.

## 1. What changed

### LSAT conditional reasoning (commit `feat(lsat)`)

| | Before (base `03618e4`) | After |
|---|---|---|
| Generators (templates) | 1 (`cond`) | 8 |
| Skills | 1 | 4, each with 2 generators |
| Question shapes | 3 | 48 distinct `logic.shape` values in the bank |
| Scenarios | 32 clause triples (docs/26 said 8; stale) | 46 five-atom scenarios in 33 domains, plus 14 class pairs for All/No/Only |
| Bank items | 96 rows, 96 distinct question texts (docs said 24) | 400 rows, 400 distinct question texts |
| LSAT misconceptions | 4 (1 never used) | 14, every one appears in the bank |

Skills and generators (all in `src/prepzy_check/logic.py`; wording in `logic_scenes.py`):

* `conditional_reasoning`: `cond` (modus tollens, affirm a middle fact, deny an antecedent branch,
  exclusion, "only if" premises, could-be-true) and `chain` (3 or 4 conditionals; fact at the
  start, the end negated, or in the middle; must-be-true and could-be-true).
* `conditional_translation`: `trans` ("only if", "if" reversed, "provided that", "unless" in both
  orders, All / No / Only, "not both") and `equiv` (which statement is logically equivalent).
* `necessary_sufficient`: `nsid` (identify the necessary or the sufficient condition) and `nsrel`
  (describe the relationship: necessary, sufficient, both, neither).
* `argument_form`: `flaw` (name the formal fallacy: affirming the consequent / necessary-sufficient
  swap, denying the antecedent, chain run backwards, unlinked chain, illicit negation) and
  `parallel` (pick the argument with the same logical form; 3 valid and 5 invalid forms).

How keys and traps are decided (code, never typed):

* Premises and options are propositional formulas over 5 atoms. A must-be-true key is the single
  option entailed over all 32 assignments; a could-be-true key is the single consistent option; a
  translation or equivalence key is the single option equivalent to the stem; a necessary or
  sufficient key is the single entailed conditional; a flaw or parallel key is the single option
  whose argument family equals the stem's.
* Every labelled trap is classified by structure: `inference_patterns` / `classify_inference`
  (affirming the consequent or swap by the link's wording, denying the antecedent along inverse
  edges, broken chain at depth two or more, otherwise "possible but not certain" or "contradicts
  the premises"), `argument_family` (converse, inverse, chain_back, unlinked, illicit, valid forms)
  and explicit error definitions per translation. A label is accepted only if the classifier returns
  exactly that error and no other (ambiguous options are never used as labelled traps).
* Each item stores its formulas in `logic`; `logic.reverify(item)` re-proves key and labels from the
  stored item alone. `_finish` calls it on every item at build time, so an invalid item cannot be
  produced (it raises). Tests call it again on the JSON round-tripped items.
* New misconceptions (with stages and drills, in `ERRORS`): `unless_misread`, `negation_dropped`,
  `illicit_negation`, `converse_as_equivalent`, `half_negation`, `possible_not_certain`,
  `contradicts_premises`, `biconditional_assumed`, `unlinked_chain`, `misnamed_flaw`.
* Learning loop (docs/25): every skill has at least two templates, so the transfer step always has
  a different template. Each declared (template, misconception) pair appears in at least 20% of
  items (tested), because `learning._choose` draws 60 candidates per request and needs about three
  twins; `chain` therefore no longer declares `denying_antecedent` (it cannot occur there).
* Also touched: `templates_more.py` (8 template registrations), `concepts.py` (key idea per new
  skill), `cartridges/lsat/cartridge.json` (4 skills, version 2026.11-v0.13).
* Bank regeneration: the old `seed7.jsonl` was deleted first and rebuilt with the prescribed
  command, because `tools generate` merges by id and would have kept 46 obsolete items. No
  non-LSAT cartridge changed (`git status` showed only `cartridges/lsat/*`; nothing had to be
  reverted).

### Review CLI for AQuA-RAT (commit `feat(review)`)

`python -m prepzy_check.tools review --exam gre_quant [--list | --approve ID | --reject ID --reason TEXT]`
with optional `--human-verified`, `--skill SKILL`, `--reviewer NAME` (default `PREPZY_REVIEWER`,
then the OS user; no name means refusal). Code is in `src/prepzy_check/review.py`; `tools.py` only
adds the command and flags.

* Approval first re-solves the question from its text (`verify_item`): add, percent of / percent of
  percent, simple interest by days (365-day year), units digit, percent reduction, and plain
  arithmetic expressions, all through `datasets.safe_eval`. The rationale is never used.
  `verified` approves; `contradicted` is refused even with `--human-verified`; `unverifiable`
  needs `--human-verified` and the item is tagged `verified_by: "human"`, `human_verified: true`.
* The approved item must validate against the cartridge, must not duplicate a served question, and
  needs a skill (from the solver or `--skill`). It is written to `imported/aqua_rat.jsonl` with
  `review_status: "approved"`, reviewer, UTC time and the verification record, difficulty is
  re-levelled like other imports, and it leaves `review/aqua_rat.jsonl`.
* `review/decisions.jsonl` (append-only) records id, decision, reviewer, time, method, skill,
  reason and verification. Rejected items move to `review/rejected.jsonl`. The tool never flips
  a decision. Repeats are no-ops; an approval interrupted after the import completes on re-run.
* `review/` is never served (loader unchanged; tests plant an "approved" row there to prove it).

## 2. Verified (exact commands and outputs, run in /home/claude/wt-lsat)

```
$ PYTHONPATH=src python -m prepzy_check.tools generate --per-template 50 --seed 7 | tail -1
lsat: 400 items -> /home/claude/wt-lsat/cartridges/lsat/generated/seed7.jsonl
$ git status --short            # after generating, before committing
 M cartridges/lsat/cartridge.json
 M cartridges/lsat/generated/seed7.jsonl
 M src/prepzy_check/concepts.py
 M src/prepzy_check/logic.py
 M src/prepzy_check/templates_more.py
?? src/prepzy_check/logic_scenes.py
?? tests/test_lsat_logic.py
$ PYTHONPATH=src python -m pytest -q
283 passed in 49.37s
$ PYTHONPATH=src python -m prepzy_check.tools content-audit | grep -c ERROR
0
$ PYTHONPATH=src python -m prepzy_check.tools content-audit | grep ^lsat
lsat: checked=400 errors=0 warnings=400
```

(The 400 warnings are `no_machine_key`: LSAT items carry formulas in `logic`, not `givens`; the base
bank had the same warning for all 96 items.)

New tests: `tests/test_lsat_logic.py` (51 tests) and `tests/test_review_cli.py` (15 tests). Highlights:

* 250 seeds per generator: `reverify` returns no problems, key grades correct, every trap grades wrong
  and names its misconception, five distinct options.
* Independent truth tables (a separate evaluator that compiles formulas to Python) agree with every
  stored key for `cond`, `chain`, `trans`, `equiv`, `nsrel`; every `flaw` argument has a counterexample.
* The verifier is not vacuous: tampered keys, exchanged labels and duplicated key formulas are rejected.
* The committed bank equals `generate("lsat", per_template=50, seed=7)` exactly: 400 rows, 400 distinct
  question texts, 48 shapes, 46 of 46 scenarios and 14 of 14 class pairs present, all three difficulties.
* 725 manual learning-loop runs (25 students x every template x every declared misconception) all reached
  `mastered` through a different template; the same path is a parametrised test per (template, misconception).
* Review: queue of 500 AQuA rows -> 7 code-verified, 1 contradicted, 492 need a human. Row
  `gre-quant-aqua-00400` ("Find 25/12*5", keyed 0.4167; code computes 10.4167) is contradicted; row
  `gre-quant-aqua-00000` has a self-consistent but wrong rationale and is correctly NOT code-verified.

Demo of the CLI on a scratch copy (real queue untouched; a test asserts it still has 500 draft rows):

```
$ ... review --exam gre_quant --list | tail -1
gre_quant: 500 pending (7 code-verified, 1 key contradicted by code, 492 need a human); decided so far: 0 approved, 0 rejected
$ ... --approve gre-quant-aqua-00457
approved gre-quant-aqua-00457 (verified by code) -> c/gre_quant/imported/aqua_rat.jsonl
$ ... --approve gre-quant-aqua-00457
gre-quant-aqua-00457 is already approved (no change)
$ ... --approve gre-quant-aqua-00400 --human-verified --skill averages
REFUSED: code computed 10.4167; the key (B: 0.4167) differs. Code outranks a human flag; reject this item or correct the source row.
$ ... --approve gre-quant-aqua-00239
REFUSED: code cannot verify this item (no code solver applies to this question). Check the key yourself and re-run with --human-verified to approve it.
$ ... --approve gre-quant-aqua-00239 --human-verified --skill word_problems_arithmetic
approved gre-quant-aqua-00239 (verified by human) -> c/gre_quant/imported/aqua_rat.jsonl
$ ... --reject gre-quant-aqua-00400 --reason "keyed 0.4167, true value 10.4167"
rejected gre-quant-aqua-00400
```

Benchmark, LSAT only (`benchmark.run` on `generate("lsat", per_template=40, seed=9)`, 1412 cases): bank slice
0/1412 wrong verdicts, 0/320 false alarms, 100% misconception named, gate PASS (the base bank slice gate
was False on the same measurement). The off-bank slice FAILs for LSAT (100% abstention: the checker has no
text reader for logic, so it abstains by design); it failed at the base commit too.

## 3. Assumed or open

* No review items were approved in the repository: approving is a human decision. Only 8 of 500 AQuA rows
  are code-checkable with the current solvers; the other 492 need `--human-verified`, which is weaker
  evidence and is tagged as such. More solvers (MathQA programs) are the way to raise coverage.
* The solvers use fixed conventions: simple interest uses a 365-day year; decimals in options match when
  they equal the computed value rounded to the option's own decimal places. A question that intends another
  convention would show up as `contradicted` (safe side: refused, never silently approved).
* Skill assignment is the reviewer's job unless the solver suggests one (percent items only).
* Approving an item re-levels difficulty across the whole skill, which can rewrite `difficulty` on lines of
  `generated/` and `imported/` files of that cartridge (same behaviour as `import-dataset`).
* `misnamed_flaw` labels every wrong option of a `flaw` item: "the option names a fallacy the argument does
  not commit". It is verified (the argument's real family differs), but it is one coarse misconception, not
  one per fallacy. `affirming_consequent` and `necessary_sufficient_swap` are the same logic in two wordings;
  an item never offers both.
* Conditionals are stipulated rules over generic scenarios; "provided that" is read as the sufficient
  condition and "unless" as "if not". Class statements (All / No / Only) are modelled over one arbitrary
  individual. Natural-language readings that LSAT sometimes treats as ambiguous are not tested.
* Replaced content: the 96 earlier LSAT bank items (modal "it is possible that" keys) are gone; item ids
  `lsat-gen-cond-7-0001..0050` now point to different questions. Nothing in the repository stores those ids
  except the bank itself.
* Still human work: LSAT Reading Comprehension and informal argument questions (assumption, strengthen,
  weaken, flaw in prose) cannot be proven by code.
* Cartridge `source_note` and docs/26 were updated; README.md and CHANGELOG.md were not touched (owned by
  other agents), so they do not yet mention v0.13.
