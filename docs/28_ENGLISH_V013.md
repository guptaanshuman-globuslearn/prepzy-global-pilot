# English content, v0.13 (branch `track-english`)

> Historical record (v0.13, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Scope: SAT Reading and Writing, ACT English and Reading, GRE Verbal, GMAT Verbal, plus the trap pass over
IELTS and TOEFL. Math code and the release record were not touched.

## 1. What changed

### E4. Reproducible English content
* `src/prepzy_check/english_bank.py` exposes a pure `build_english_files()` returning `{path: exact file text}`;
  `scripts/build_english_banks.py` writes it and `--check` verifies the tree matches.
* Hand-authored items live in builder modules (`english_items`, `english_conv`, `english_vocab`, `english_act`,
  `english_gmat`, `english_formats`, `english_read_*`, `english_grow_*`). Generated jsonl, manifests, the catalog
  and `content/english_blueprint.json` are outputs: edit builders, never the files.
* `tests/test_english_reproducible.py` compares parsed and byte equality of every generated file.
* `content/english_blueprint.json` counts are measured from the banks at build time.

### E2. Named, item-specific traps on every English item
* Every English item has traps mapped to a named `misconceptions.LIBRARY` entry (about 50 new `eng.*` ids).
* `content_audit` reports an English item with no traps as `english_item_without_traps`, an unmapped trap as
  `english_trap_unmapped`, a distractor with no trap as `english_distractor_without_trap`, and boilerplate or
  non-specific text as `english_trap_not_specific` / shared-why errors.
* Typed formats (word completion, word order, text entry, matching, multi-blank, select-in-passage) match a wrong
  response to its trap through `practice._typed_key`.

### E1. Reading rebuilt around what the key is entailed by (`entailment_v2`, `blanks_v2`)
* `src/prepzy_check/english_reading.py`: validator, claim evaluator and builders. Enforced at cartridge load and
  by `content_audit`:
  * the key cites exact passage spans and a written rationale; key and spans must share wording (lexical sanity
    check, not semantic NLI);
  * every distractor has a flaw type (`too_broad`, `too_narrow`, `contradicted`, `unsupported`, `wrong_scope`) and
    its own note; the trap text equals the note; `contradicted`, `too_narrow` and `wrong_scope` cite the span that
    exposes the flaw; at least two flaw types per item;
  * no option is a word-boundary phrase of the passage and none shares a 5-word run with it (so no item is
    answerable by copying a phrase);
  * quantitative items store a table; code evaluates the key claim (must be true) and every computable
    distractor claim (must be false);
  * cross-text keys must cite both texts; GRE multi-blank items (`blanks_v2`) forbid any option occurring in the
    passage.
* Focus coverage: central idea, inference, textual evidence, quantitative evidence, words in context,
  purpose/structure, cross-text, application, detail.
* GRE passages are separate from SAT passages (no shared 5-word run; at least twice as long; each turns on a
  contrast or concession).
* `content_audit` code `reading_literal_lookup` flags any v1 fact-lookup passage item in SAT/ACT/GRE/GMAT.
* The 30 SAT and 12 GRE v1 fact items (the same passages reused across two exams) and the 11 legacy SAT, 3 ACT
  and 5 GMAT lookup items were replaced.
* Intended test change: `test_passage_keys_have_exact_support_and_distractors_are_rejected` now validates v2
  items through the shared validator because the v1 lookup items it mutated no longer exist. Its mutations moved to
  `tests/test_english_reading.py` (bad span, missing/unknown flaw, missing span, verbatim option, shared 5-gram,
  unrelated key, trap mismatch, two true quantitative claims, false key, one-text cross-text, single flaw type,
  blank option in passage, `reading_literal_lookup`). No other existing test was weakened, skipped or deleted.

### E3. Bank growth (original text; every item has a named trap per distractor)
| Bank | Start | After E2 | Now | Target |
|---|---|---|---|---|
| SAT R&W | 76 | 88 | 162 | 162 |
| GRE Verbal | 39 | 39 | 81 | 81 |
| GMAT Verbal | 12 | 12 | 60 | 60 |
| ACT English and Reading | 24 | 24 | 60 | 60 |
| IELTS English | 12 | 12 | 12 | not in scope |
| TOEFL English | 54 | 54 | 54 | not in scope |

Per bank now: v2 reading items SAT 65, ACT 11, GRE 34, GMAT 25; trap coverage 100% (every item and every
distractor): SAT 486 traps over 34 misconceptions, ACT 180/27, GRE 321/10, GMAT 240/9.

## 2. Verified (exact commands and outputs)

```
$ python -m pytest -q
257 passed in 45.21s

$ PYTHONPATH=src python -m prepzy_check.tools content-audit      (English cartridges)
act_english: checked=60 errors=0 warnings=0
gmat_verbal: checked=60 errors=0 warnings=0
gre_verbal: checked=81 errors=0 warnings=0
ielts_english: checked=12 errors=0 warnings=0
sat_rw: checked=162 errors=0 warnings=0
toefl_english: checked=54 errors=0 warnings=0
(the non-English cartridges report 0 errors; their warnings pre-date this work)

$ PYTHONPATH=src python scripts/build_english_banks.py --check
ok
```

Three full mocks, no repeated item (`tests/test_english_banks.py`, also run by hand):
```
sat_rw questions served 162 unique 162      (3 mocks x 27 + 27)
gre_verbal questions served 81 unique 81    (3 mocks x 12 + 15)
```

Lexical guess check over the 109 single-answer v2 items (excluding words-in-context and data items): picking the
option that overlaps the passage most finds the key 25.7% of the time against a 22.6% chance rate; the test
fails above chance + 25 points.

Commits on `track-english` (oldest first):
```
8ff8ce2 feat(english): reproducible English content builder with exact-equality test
4e9b993 feat(english): trap every English item with named, item-specific misconceptions
daf2f44 feat(english): entailment-checked reading items for SAT, GRE, GMAT and ACT
a97c73b feat(english): grow SAT transitions, synthesis and conventions banks
95a3d6e feat(english): grow SAT reading to the 162-item three-mock target
52831e9 feat(english): grow GRE Verbal to the 81-item three-mock target
ddddc69 feat(english): grow GMAT Verbal to 60 items
b90227f feat(english): grow ACT English and Reading to 60 items
28498ed test(english): bank floors, three-mock no-repeat check and honest blueprint gaps
```

## 3. Assumed or open

* **The validator is lexical, not semantic.** It proves a key shares wording with cited spans, that distractors
  carry labelled flaws, and that nothing is copyable; it cannot prove that exactly one option is defensible. The
  flaw notes are authored claims that a human reviewer should spot-check. No outside reviewer has read these items.
* **Originality is by authorship, not by search.** All passages and items were written for this repo and are not
  paraphrases of official items by intent, but they were not machine-compared against official material.
* **Difficulty is author-assigned** (easy/medium/hard cycle), not calibrated on student data.
* **GMAT Critical Reasoning** was only extended (35 items); it still carries its argument in the question stem and
  has no entailment check. Moving it to a separate stimulus with `cr_*` focus is not done.
* **No mock format exists for GMAT or ACT**, so their 60-item banks are practice banks, not mocks.
* **Passage length and form**: SAT passages average about 40 words, GRE/GMAT about 85 to 130, ACT about 70 to
  80. Longer, multi-paragraph and paired ACT passages are not represented. Official lengths and weights are to be
  verified.
* **Graphics**: quantitative items use tables only; charts and graphs are not rendered.
* `web/app.html` does not render the `notes` stimulus (SAT synthesis) or the `reading_text` stimulus (GRE
  multi-blank); those items grade correctly through the API but need front-end work to display.
* **IELTS and TOEFL** lookup items (true/false/not given, matching, completion) are lookups by design and are out
  of scope for the no-copy rule; they received traps only.
* The SAT conventions bank (agreement, boundaries, tense, pronoun, modifier, punctuation) is 66 items, with
  punctuation and parallelism still thin relative to the official test.
* Exam-format facts used for sizing (section lengths, SAT/GRE mock shapes, current GMAT content areas, ACT
  reporting categories) are to be verified against each exam's current published specification.
