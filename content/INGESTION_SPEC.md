# Content ingestion spec

Status: current for v0.19.1; `tests/test_ingest_spec.py` keeps its examples true to the bank. Items can also be
written and edited in the CMS (docs/48), where the same validators run on every save.

How to write practice items, as humans or as an external LLM, so that they load, pass the content audit
and keep their provenance. The rules below are read from the code (`src/prepzy_check/cartridge.py`,
`english_reading.py`, `english_content.py`, `content_audit.py`, `review.py`), not from memory, and every
example is copied unchanged from the bank in this repository.

Three rules come before everything else.

1. **Original content only.** Do not paste or paraphrase items, passages or answer keys from any exam
   publisher, test-prep book, past paper or website. Write new passages and new numbers. Public datasets
   enter only through `python -m prepzy_check.tools import-dataset` (licence-gated, see `docs/26_PUBLIC_DATA.md`).
2. **Code decides the key, not the author.** A key that code can recompute (arithmetic, a table claim, a
   logic form) is recomputed at build or review time. A model's or a crowd's stated answer is never trusted.
3. **No claims about the real exam unless sourced.** Do not state exam facts (section lengths, scoring,
   item-type lists) in an item or in notes unless you give the official URL and the date you checked it;
   otherwise write "to be verified".

## 1. Where a batch goes and what happens to it

| Folder | Served to students? | Validated on load? | Use it for |
|---|---|---|---|
| `cartridges/<exam>/questions.jsonl` | yes | yes | the hand-written core bank (maths exams) |
| `cartridges/<exam>/generated/*.jsonl` | yes | yes | **machine output only**; English files are rebuilt by `scripts/build_english_banks.py` and compared byte for byte (`--check`), so never put hand-written rows here |
| `cartridges/<exam>/imported/*.jsonl` | yes | yes | approved external items |
| `cartridges/<exam>/review/*.jsonl` | **never** | no | a queue of dataset rows waiting for a verdict (section 6) |

The loader skips any row that contains a `review_status` other than `"approved"` and does not validate
it (`cartridge.py`, `load_cartridge`). A `draft` row is therefore invisible and unchecked. To check a
draft batch before it is filed, run the validator in section 8, which ignores `review_status`.

Recommended path for an external batch:

1. Write `BATCH.jsonl` (one JSON object per line, UTF-8, no trailing commas, no comments).
2. Set `"review_status": "draft"` on every row.
3. Run `PYTHONPATH=src python scripts/validate_ingest.py BATCH.jsonl --exam <cartridge id>` until it prints
   `0 with problems`.
4. A human reads every row (key, distractors, passage) and changes `review_status` to `"approved"`, or
   deletes the field, then copies the file to `cartridges/<exam>/imported/<name>.jsonl`.
5. Run the three project checks in section 8.

## 2. Fields shared by every item type

One JSON object per line. "Required" means the loader raises if the field is missing or empty.

| Field | Required | Type and rule |
|---|---|---|
| `id` | yes | string, unique across the cartridge (duplicates are an error). Use a new prefix per batch, for example `sat-rw-ext-0001`. |
| `exam` | English: yes; others: expected | exam name as in the neighbouring rows (`SAT`, `ACT`, `GRE`, `GMAT`, `IELTS`, `TOEFL`). The loader takes the exam from `cartridge.json`, but the English passage validator reads `item.exam` to decide how many options are needed (SAT/ACT/IELTS/TOEFL four, GRE/GMAT five). |
| `answer_format` | yes | one of the formats in section 3 and listed in the cartridge's `cartridge.json` `answer_formats`. |
| `content_area` | yes | one of the cartridge's `content_areas` (appendix A for English). |
| `skill` | yes | a skill id declared in `cartridge.json`, and its content area must equal this item's `content_area`. |
| `question` | yes | the stem. Keep stems distinct inside a bank; for repeated stems add the passage name. |
| `answer` | yes | shape depends on the format (section 3). |
| `solution` | yes | non-empty list of strings: the reasoning, one step per string. |
| `choices` | for choice formats | object `{"A": "...", "B": "..."}`; letters upper case; option texts unique. |
| `traps` | English: yes; others: strongly advised | list of trap objects (section 4). An English item without traps is an audit **error**. |
| `difficulty` | optional | `easy`, `medium` or `hard`. Anything else is an audit error. The review CLI and `relevel` may re-assign it. |
| `task_type` | optional | the specific exam task (for example `central_ideas`, `cr_weaken`), distinct from the broader skill. |
| `stimulus` | when the item has a passage, table, tiles, prompts, options or segments | object whose `type` selects the validator (section 3). |
| `evidence` | passage items | the evidence record (section 5). |
| `key_check` | some formats | machine-checkable restatement of the key (for example `{"type": "template_answer", "correct_text": "...", "template": "..."}`; section 3). |
| `provenance` | English: yes; advised everywhere | section 7. |
| `givens`, `key_values`, `aliases`, `tolerance`, `faster_method`, `identity_lines` | optional | maths items: `givens` is the question as equations the checker can solve, `key_values` the unknowns at the answer, `tolerance` an absolute tolerance for numeric answers. Without `givens` or a `key_check` a maths item draws the audit warning `no_machine_key`. |
| `review_status` | optional | section 6. |
| `review_note` | optional | free text for the reviewer. |

## 3. Item types

`answer_format` selects the answer shape and the extra checks. All shapes below are enforced in
`cartridge.py::_question`.

| `answer_format` | `answer` | Extra requirements (enforced) |
|---|---|---|
| `multiple_choice` | `{"choice": "B"}` | the letter must be one of `choices`. SAT Math uses four choices. |
| `multiple_choice_one` | `{"choice": "B"}` | as above. GRE/GMAT items use five choices (A-E). For a passage item the `entailment_v2` contract also requires exactly four choices (SAT, ACT, IELTS, TOEFL) or five (GRE, GMAT). |
| `multiple_choice_multi` | `{"choices": ["A", "C"]}` | every letter must be among `choices`. With `entailment_v2` the evidence keys must cover exactly these letters. |
| `quantitative_comparison` | `{"choice": "A"}` | letters are the four standard QC choices. |
| `data_sufficiency` | `{"choice": "C"}` | the five standard DS choices A-E; `ds.py` decides the key for generated items. |
| `numeric_entry`, `student_produced_response` | `{"value": "50"}` | a number or fraction as a string; `tolerance` optional. |
| `word_completion` | `{"parts": ["ing", ...]}` | `stimulus.type` = `cloze_passage`; `key_check` is a list with one `{"prefix","suffix","word"}` per gap, `prefix + suffix == word`, `suffix == parts[i]`, and the passage contains `[i] <prefix>____`. |
| `word_order` | `{"order": ["T3","T1",...]}` | `choices` are the tiles; the order uses every tile id once; `key_check.expected_text` equals the tiles joined by spaces in that order; `stimulus.type` = `word_tiles`. |
| `matching` | `{"pairs": {"P1": "B", ...}}` | `stimulus.prompts` is an object whose keys equal the `pairs` keys; every value is a displayed option letter. |
| `text_entry` | `{"text": "...", "aliases": [...]}` | `key_check` = `{"type": "text_entry", "accepted": [...]}` and `accepted` contains the answer text. |
| `text_completion` | `{"parts": [...], "aliases": [[...], ...]}` | one alias list per gap; `key_check.accepted` is one list per gap covering the part and its aliases; the stimulus type is `passage`, `reading_text`, `completion_form` or `listening_script`. |
| `multi_blank_choice` | `{"blanks": {"1": "B", ...}}` | `stimulus.options` has the same blank keys and each key is among its options. |
| `passage_select` | `{"span_id": "s3"}` | `stimulus.segments` is a list of `{"id", ...}` and contains `span_id`. |

When `stimulus.type` is `passage`, `reading_text` or `segmented_passage`, the item also runs the passage
evidence validator (`english_content.validate_reading_item`, and for the `entailment_v2` contract
`english_reading.validate_entailment_item`). Section 5 lists what it enforces.

A `key_check` of `{"type": "template_answer", "correct_text": "..."}` must equal the text of the keyed choice
(case and spacing ignored). `{"type": "synonym_pair", "pair": [a, b]}` (GRE sentence equivalence) must equal
the two keyed choice texts.

## 4. Traps and flaw labels

Every wrong option should be a labelled trap: the answer a student gives, the kind of mistake, the reason
the option fails, and the corrected step.

```json
{"answer": "A", "error_type": "misread", "why": "...", "corrected_step": "...", "misconception": "eng.reading.unsupported"}
```

| Field | Rule |
|---|---|
| `answer` | the wrong choice letter (or value). It must not equal the correct answer (audit error `trap_equals_answer`). |
| `error_type` | one of `concept`, `slip`, `misread`, `strategy` (loader error otherwise). |
| `why` | what is wrong with **this** option, in student language. For English items it must be item-specific: it must quote the option text, or contain a word stem (4+ letters, trailing letters trimmed by up to three) of one of the option's own words. Generic text such as "this does not follow" is the audit error `english_trap_not_specific`. Two options may not share an explanation. |
| `corrected_step` | what the step should have been (empty gives the warning `weak_trap_explanation`). |
| `trap_values` | optional numbers that appear only on the wrong path (maths). |
| `misconception` | id in `src/prepzy_check/misconceptions.py` (missing gives the warning `unmapped_trap`; an unknown id raises for entailment items). |

Misconception ids used by passage items:

| Flaw label (`evidence.flaws[..].type`) | Default misconception id | Meaning |
|---|---|---|
| `too_broad` | `eng.reading.too_broad` | claims more than the text supports |
| `too_narrow` | `eng.reading.too_narrow` | true but covers only a part of what was asked |
| `contradicted` | `eng.reading.contradicted` | the text says the opposite (needs a span) |
| `unsupported` | `eng.reading.unsupported` | plausible but nothing in the text supports it |
| `wrong_scope` | `eng.reading.wrong_scope` | answers a different question (needs a span) |

Alternatives allowed through `evidence.misconception_alternatives` (a letter maps to a list): the Critical
Reasoning ids `eng.cr.irrelevant_detail`, `eng.cr.reverses_direction`, `eng.cr.scope_shift`,
`eng.cr.overstates`, and `eng.reading.wic.familiar_meaning` for a words-in-context option that gives a
familiar but wrong meaning. Other English skills have their own ids (`eng.sat.*`, `eng.act.*`, `eng.gre.*`,
`eng.ielts.*`, `eng.toefl.*`); list them with
`PYTHONPATH=src python -c "from prepzy_check import misconceptions as m; print(*[k for k in m.LIBRARY if k.startswith('eng.')], sep='\n')"`.

## 5. The `entailment_v2` evidence contract (passage items)

Used by SAT, ACT, GRE, GMAT, IELTS and TOEFL passage items. The record lives in `evidence`; the passage in
`stimulus` = `{"type": "passage", "title": "...", "passage": "..."}`.

```
evidence = {
  "contract": "entailment_v2",
  "focus": <one of the focus values below>,
  "keys":  {"<correct letter>": {"spans": ["<exact sentence(s) of the passage>"], "rationale": "<8+ words>"}},
  "flaws": {"<each wrong letter>": {"type": <flaw label>, "span": "<exact passage text or null>", "note": "<6+ words, unique>"}},
  "misconception_alternatives": {"<letter>": ["<misconception id>"]},          # optional
  "table": {...}, "claims": {...}                                              # quantitative items only
}
```

Focus values: `central_idea`, `detail`, `inference`, `purpose_structure`, `evidence_textual`,
`evidence_quantitative`, `words_in_context`, `cross_text`, `application`, `tone` (reading) and `cr_assumption`,
`cr_strengthen`, `cr_weaken`, `cr_evaluate`, `cr_flaw`, `cr_method`, `cr_paradox`, `cr_inference`
(Critical Reasoning: the passage is the argument, the question is separate).

What the validator enforces (an item that fails any of these raises and is rejected):

* `answer` is among the choices; single-answer items have exactly four (SAT, ACT, IELTS, TOEFL) or five
  (GRE, GMAT) choices; option texts are unique.
* `evidence.keys` covers exactly the keyed letters, and `evidence.flaws` covers exactly the other letters.
* Each key cites one or more `spans` that appear **verbatim** in the passage, with a rationale of at least
  eight words. The key text must not be a phrase of its span. Except for `words_in_context` and
  `evidence_quantitative`, at least 20 percent of the key's content-word stems (first five letters of words
  of four or more letters, stopwords removed) must also occur in the cited spans, so the key is entailed by
  them. For `cross_text` (passage = `Text 1\n...\n\nText 2\n...`) the key must cite spans from both texts.
* Each distractor has a flaw label from the table in section 4 and its own note. `contradicted`, `too_narrow`
  and `wrong_scope` must give a `span` that is in the passage. An item with three or more distractors uses at
  least two different flaw labels.
* The `traps` list mirrors the flaws one to one: same letter, `why` equal to the flaw `note`, and a
  misconception equal to the flaw's default id or one of its alternatives.
* **Anti-copy:** no option is a verbatim phrase of the passage, and no option shares a run of five or more
  consecutive words with the passage. A key that only repeats the passage is rejected; paraphrase.
* **Quantitative items** (`evidence_quantitative`): `evidence.table` = `{"title", "row_header", "columns": [...],
  "rows": {"Name": [numbers...]}}`; the passage must contain the exact text of the table in this form (title
  line, a header line `Row header | col | col`, then one line per row sorted by name, cells joined by ` | `,
  numbers printed with `:g`). `evidence.claims` maps option letters to claims evaluated by code. The key's
  claim must be true of the table, every claim attached to a distractor must be false, and at least one
  distractor must have a claim. Claim kinds: `{"kind": "gt"|"lt", "a": [row, col], "b": [row, col]}`;
  `{"kind": "pct_change", "a": [row, col], "b": [row, col], "value": 40, "tol": 1}`;
  `{"kind": "ratio", "a": ..., "b": ..., "value": 2.2, "tol": 0.05}`;
  `{"kind": "max_in_col"|"min_in_col", "col": "...", "row": "..."}`; `{"kind": "rises"|"falls", "row": "..."}`
  (across the columns); `{"kind": "gt_every", "a": "<row>", "b": "<row>"}`; `{"kind": "and", "all": [claims]}`.
* Provenance source must be `original_author` or `original_template`.

Older passage items (`evidence.fact_value`, `support_span`, `claims`, `contradiction_spans`, no `contract`
field) follow the v1 validator in `english_content.py`: the statement for a TRUE/YES answer must be verbatim
in the support span, a NOT GIVEN statement must use terms (five letters or more) absent from the passage, a
matching option must be verbatim in its span, and multi-select correct options must be verbatim passage
phrases while distractors are not. Prefer `entailment_v2` for new items.

Content audit rules that apply on top (all must report zero for a batch to be accepted):

* a passage item whose key can be found by literal lookup is the error `reading_literal_lookup`;
* `key_length_cue` (warning, treated as a failure in this repository's tests): in a single-answer English item
  with four or more options, the key must not be at least 1.3 times as long as the longest distractor when it
  is 50 characters or more;
* `missing_provenance`, `english_item_without_traps`, `english_trap_not_specific`, `trap_equals_answer`,
  `bad_difficulty`, `key_not_in_choices`, `choice_cardinality`, `empty_solution`, `empty_question`.

Length targets by exam: the SAT item passage is written to 25-150 words (College Board, "Digital SAT Reading
and Writing", https://satsuite.collegeboard.org/sat/whats-on-the-test/reading-writing, checked 2026-11-09).
The ranges used for model-drafted passages are in `english_content.passage_items` (ACT 60-260, GRE 60-260,
GMAT 80-300, IELTS 80-300, TOEFL 60-250 words); they are authoring targets for this bank, not exam facts.
The current Critical Reasoning task list of the GMAT Focus Edition is **to be verified** against an official
source; the types used here are assumption, strengthen, weaken, evaluate, flaw, method and paradox.

## 6. Review status and the review queue

* `review_status: "approved"`: served. The review CLI writes this on approval.
* Any other value (`draft`, `reviewed`, `rejected`) or a file under `review/`: **not served** and not validated
  by the loader.
* A row with no `review_status` field is served (bank rows written by builders do not carry one).

Dataset rows that need a key check wait in `cartridges/<exam>/review/<dataset>.jsonl` with the shape in the
review-queue example below (`question`, `choices`, `answer`, `rationale`, `review_status: "draft"`,
`review_note`, `provenance`). The CLI works on that shape only.

```
PYTHONPATH=src python -m prepzy_check.tools review --exam gre_quant --list
PYTHONPATH=src python -m prepzy_check.tools review --exam gre_quant --approve ID --skill <skill id>
PYTHONPATH=src python -m prepzy_check.tools review --exam gre_quant --approve ID --skill <skill id> --human-verified --reviewer "Name"
PYTHONPATH=src python -m prepzy_check.tools review --exam gre_quant --reject ID --reason "why"
```

`--list` re-solves each row with code and prints `CODE-VERIFIED`, `KEY CONTRADICTED BY CODE` or
`needs --human-verified`. A code-verified row is approved with `--approve`. A row the code cannot solve needs
a human who has solved it independently and passes `--human-verified`. A row whose key code **contradicts** is
refused even with `--human-verified`. Approval moves the row to `imported/<dataset>.jsonl`, appends to
`review/decisions.jsonl` (never rewritten) and re-levels difficulty. Rejected rows go to `review/rejected.jsonl`.

## 7. Provenance

An object. Required for English items and advised for all.

| Field | Rule |
|---|---|
| `source` | `original_author` (written by a person or model for this bank), `original_template` (built by a template in this repository), or `licensed` (a public dataset with a licence id). English passage items accept only the first two. |
| `template` | for template items: the template id, for example `sat.rw.cross_text.original.v2`. |
| `provider`, `model`, `method` | for `original_author` items drafted by a model: who or what wrote the draft and how it was checked (for example `llm_draft_plus_code_fact_ledger`). A model's own key is never accepted; keys come from code or a human. |
| `licence_id`, `dataset`, `row`, `attribution` | for `licensed` rows from `import-dataset`; copy the licence and attribution exactly. |

If you cannot say where a passage came from and that it is original, do not submit it.

## 8. Validation commands

Run from the repository root (every command needs `PYTHONPATH=src`).

```
# 1. A candidate batch, before filing it (ignores review_status; writes nothing; exit 0 = clean)
PYTHONPATH=src python scripts/validate_ingest.py BATCH.jsonl --exam sat_rw

# 2. After filing it under cartridges/<exam>/imported/: load every cartridge and audit every item
PYTHONPATH=src python -m prepzy_check.tools content-audit
#    must show errors=0 for the cartridge (English cartridges must also show warnings=0)

# 3. English builder output is unchanged (only matters if you edited an english_*.py source)
PYTHONPATH=src python scripts/build_english_banks.py --check

# 4. The test suite (about 90 seconds)
PYTHONPATH=src python -m pytest -q
```

## 9. Checklist for authors (common reasons a row is rejected)

* The key restates a sentence of the passage. Paraphrase; keep stems shared with the cited sentence.
* An option copies five or more words in a row from the passage (including from a table's title).
* The key is much longer or more detailed than every distractor. Make the options similar in length.
* A distractor is also defensible. Read each one as a strict test editor: exactly one answer must survive.
* A trap `why` is generic. Name the option's own content in it.
* A flaw type that needs a span (`contradicted`, `too_narrow`, `wrong_scope`) has none, or the span is not an
  exact substring of the passage (check capital letters and punctuation).
* `skill` and `content_area` disagree (the skill decides the area).
* A table claim is evaluated differently by you and by the code. The code wins; fix the item.
* The batch depends on a fact about the real exam. Cite the official URL with the date you checked it, or
  write "to be verified".

## Appendix A. English cartridges: content areas and skills

**`sat_rw`** (exam `SAT`)

- content areas: `Information and Ideas`; `Craft and Structure`; `Expression of Ideas`; `Standard English Conventions`
- skills (skill id -> content area): `sat.rw.subject_verb_agreement` -> Standard English Conventions; `sat.rw.sentence_boundaries` -> Standard English Conventions; `sat.rw.verb_tense` -> Standard English Conventions; `sat.rw.pronoun_agreement` -> Standard English Conventions; `sat.rw.modifier_placement` -> Standard English Conventions; `sat.rw.info_ideas` -> Information and Ideas; `sat.rw.central_ideas` -> Information and Ideas; `sat.rw.command_evidence_text` -> Information and Ideas; `sat.rw.command_evidence_quant` -> Information and Ideas; `sat.rw.inferences` -> Information and Ideas; `sat.rw.words_context` -> Craft and Structure; `sat.rw.text_structure` -> Craft and Structure; `sat.rw.cross_text` -> Craft and Structure; `sat.rw.rhetorical_synthesis` -> Expression of Ideas; `sat.rw.transitions` -> Expression of Ideas; `sat.rw.punctuation` -> Standard English Conventions

**`gmat_verbal`** (exam `GMAT`)

- content areas: `Reading Comprehension`; `Critical Reasoning`
- skills (skill id -> content area): `gmat.verbal.rc.main_idea` -> Reading Comprehension; `gmat.verbal.rc.detail` -> Reading Comprehension; `gmat.verbal.rc.inference` -> Reading Comprehension; `gmat.verbal.rc.structure` -> Reading Comprehension; `gmat.verbal.rc.application` -> Reading Comprehension; `gmat.verbal.cr.assumption` -> Critical Reasoning; `gmat.verbal.cr.strengthen` -> Critical Reasoning; `gmat.verbal.cr.weaken` -> Critical Reasoning; `gmat.verbal.cr.evaluate` -> Critical Reasoning; `gmat.verbal.cr.flaw` -> Critical Reasoning; `gmat.verbal.cr.method` -> Critical Reasoning; `gmat.verbal.cr.paradox` -> Critical Reasoning

**`gre_verbal`** (exam `GRE`)

- content areas: `Reading Comprehension`; `Text Completion`; `Sentence Equivalence`
- skills (skill id -> content area): `gre.verbal.reading_comprehension` -> Reading Comprehension; `gre.verbal.text_completion` -> Text Completion; `gre.verbal.sentence_equivalence` -> Sentence Equivalence

**`act_english`** (exam `ACT`)

- content areas: `Production of Writing`; `Knowledge of Language`; `Conventions of Standard English`; `Reading: Key Ideas and Details`; `Reading: Craft and Structure`; `Reading: Integration of Knowledge and Ideas`
- skills (skill id -> content area): `act.english.topic_development` -> Production of Writing; `act.english.organization` -> Production of Writing; `act.english.precision_concision` -> Knowledge of Language; `act.english.style_tone` -> Knowledge of Language; `act.english.sentence_formation` -> Conventions of Standard English; `act.english.punctuation` -> Conventions of Standard English; `act.english.usage` -> Conventions of Standard English; `act.reading.key_ideas` -> Reading: Key Ideas and Details; `act.reading.craft_structure` -> Reading: Craft and Structure; `act.reading.integration` -> Reading: Integration of Knowledge and Ideas

**`ielts_english`** (exam `IELTS`)

- content areas: `Reading`
- skills (skill id -> content area): `ielts.reading.multiple_choice` -> Reading; `ielts.reading.true_false_not_given` -> Reading; `ielts.reading.yes_no_not_given` -> Reading; `ielts.reading.matching_information` -> Reading; `ielts.reading.matching_headings` -> Reading; `ielts.reading.matching_features` -> Reading; `ielts.reading.matching_endings` -> Reading; `ielts.reading.sentence_completion` -> Reading; `ielts.reading.summary_completion` -> Reading; `ielts.reading.diagram_labels` -> Reading; `ielts.reading.short_answer` -> Reading

**`toefl_english`** (exam `TOEFL`)

- content areas: `Reading`; `Writing`
- skills (skill id -> content area): `toefl.reading.complete_the_words` -> Reading; `toefl.writing.build_sentence` -> Writing; `toefl.reading.read_in_daily_life` -> Reading; `toefl.reading.read_academic_passage` -> Reading


## Appendix B. One valid example per item type

### `multiple_choice` (SAT Math, four choices)

Copied unchanged from `cartridges/sat_math/questions.jsonl` (id `sat-alg-001`).

```json
{
  "id": "sat-alg-001",
  "content_area": "Algebra",
  "skill": "linear_equations_one_variable",
  "answer_format": "multiple_choice",
  "question": "If 3x + 5 = 20, what is the value of x?",
  "choices": {
    "A": "3",
    "B": "5",
    "C": "25/3",
    "D": "15"
  },
  "answer": {
    "choice": "B"
  },
  "key_values": {
    "x": 5
  },
  "givens": [
    "3*x + 5 = 20"
  ],
  "solution": [
    "3x + 5 = 20",
    "3x = 15 (subtract 5 from both sides)",
    "x = 5",
    "Answer: B"
  ],
  "faster_method": "Try the choices: 3(5) + 5 = 20, so B.",
  "traps": [
    {
      "answer": "C",
      "error_type": "slip",
      "why": "5 was added to 20 instead of subtracted when it moved across the = sign.",
      "corrected_step": "3x = 20 - 5 = 15",
      "trap_values": [
        25
      ],
      "misconception": "lin.move_term_keeps_sign"
    },
    {
      "answer": "D",
      "error_type": "strategy",
      "why": "The working stopped at 3x = 15; the question asks for x, so divide by 3.",
      "corrected_step": "x = 15/3 = 5",
      "misconception": "lin.stopped_early"
    }
  ],
  "difficulty": "easy",
  "provenance": {
    "source": "original_author",
    "source_id": "legacy-repository-seed:sat-alg-001",
    "notes": "Pre-existing original seed item in the v0.9.2 repository; not sourced from an official or published exam question."
  }
}
```

### `student_produced_response` (SAT Math)

Copied unchanged from `cartridges/sat_math/questions.jsonl` (id `sat-alg-002`).

```json
{
  "id": "sat-alg-002",
  "content_area": "Algebra",
  "skill": "linear_systems",
  "answer_format": "student_produced_response",
  "question": "x + y = 10 and x - y = 4. What is the value of x?",
  "answer": {
    "value": "7"
  },
  "key_values": {
    "x": 7,
    "y": 3
  },
  "solution": [
    "Add the two equations: 2x = 14",
    "x = 7"
  ],
  "faster_method": "Adding the equations removes y in one step: 2x = 14.",
  "traps": [
    {
      "answer": "3",
      "error_type": "misread",
      "why": "That is the value of y; the question asks for x.",
      "corrected_step": "x = 10 - 3 = 7",
      "misconception": "sys.solved_other_variable"
    },
    {
      "answer": "6",
      "error_type": "slip",
      "why": "When the equations were added, 10 + 4 became 12 instead of 14.",
      "corrected_step": "2x = 14",
      "trap_values": [
        12
      ]
    }
  ],
  "difficulty": "hard",
  "provenance": {
    "source": "original_author",
    "source_id": "legacy-repository-seed:sat-alg-002",
    "notes": "Pre-existing original seed item in the v0.9.2 repository; not sourced from an official or published exam question."
  }
}
```

### `quantitative_comparison` (GRE Quant)

Copied unchanged from `cartridges/gre_quant/questions.jsonl` (id `gre-ari-001`).

```json
{
  "id": "gre-ari-001",
  "content_area": "Arithmetic",
  "skill": "fractions_percents",
  "answer_format": "quantitative_comparison",
  "question": "Quantity A: 3/8 of 64. Quantity B: 5/12 of 60.",
  "choices": {
    "A": "Quantity A is greater",
    "B": "Quantity B is greater",
    "C": "The two quantities are equal",
    "D": "The relationship cannot be determined from the information given"
  },
  "answer": {
    "choice": "B"
  },
  "solution": [
    "Quantity A: 3/8 × 64 = 24",
    "Quantity B: 5/12 × 60 = 25",
    "25 > 24, so Quantity B is greater. Answer: B"
  ],
  "faster_method": "64/8 = 8 and 60/12 = 5, so compare 3 × 8 = 24 with 5 × 5 = 25.",
  "traps": [
    {
      "answer": "A",
      "error_type": "slip",
      "why": "5/12 of 60 is 25; 60/12 = 5, then 5 × 5 = 25.",
      "corrected_step": "5/12 × 60 = 25",
      "trap_values": [
        20
      ]
    }
  ],
  "difficulty": "medium",
  "provenance": {
    "source": "original_author",
    "source_id": "legacy-repository-seed:gre-ari-001",
    "notes": "Pre-existing original seed item in the v0.9.2 repository; not sourced from an official or published exam question."
  }
}
```

### `numeric_entry` (GRE Quant)

Copied unchanged from `cartridges/gre_quant/questions.jsonl` (id `gre-ari-002`).

```json
{
  "id": "gre-ari-002",
  "content_area": "Arithmetic",
  "skill": "integers_divisibility",
  "answer_format": "numeric_entry",
  "question": "What is the remainder when 247 is divided by 9?",
  "answer": {
    "value": "4"
  },
  "solution": [
    "9 × 27 = 243",
    "247 - 243 = 4"
  ],
  "faster_method": "Digit sum: 2 + 4 + 7 = 13, and 13 leaves remainder 4 on division by 9.",
  "traps": [
    {
      "answer": "13",
      "error_type": "strategy",
      "why": "9 × 26 = 234 leaves 13, but 13 is more than 9: one more 9 fits, so the remainder is 4.",
      "corrected_step": "9 × 27 = 243"
    }
  ],
  "difficulty": "hard",
  "provenance": {
    "source": "original_author",
    "source_id": "legacy-repository-seed:gre-ari-002",
    "notes": "Pre-existing original seed item in the v0.9.2 repository; not sourced from an official or published exam question."
  }
}
```

### `multiple_choice_multi` (GRE Quant)

Copied unchanged from `cartridges/gre_quant/questions.jsonl` (id `gre-ari-004`).

```json
{
  "id": "gre-ari-004",
  "content_area": "Arithmetic",
  "skill": "primes_factors",
  "answer_format": "multiple_choice_multi",
  "question": "Which of the following are prime factors of 210? Indicate all such numbers.",
  "choices": {
    "A": "2",
    "B": "3",
    "C": "5",
    "D": "7",
    "E": "9"
  },
  "answer": {
    "choices": [
      "A",
      "B",
      "C",
      "D"
    ]
  },
  "solution": [
    "210 = 2 × 105",
    "105 = 3 × 35",
    "35 = 5 × 7",
    "210 = 2 × 3 × 5 × 7",
    "Answer: A, B, C, D (9 is not prime)"
  ],
  "traps": [],
  "difficulty": "hard",
  "provenance": {
    "source": "original_author",
    "source_id": "legacy-repository-seed:gre-ari-004",
    "notes": "Pre-existing original seed item in the v0.9.2 repository; not sourced from an official or published exam question."
  }
}
```

### `data_sufficiency` (GMAT Data Insights)

Copied unchanged from `cartridges/gmat_di/questions.jsonl` (id `gmat-ds-001`).

```json
{
  "id": "gmat-ds-001",
  "content_area": "Data Sufficiency",
  "skill": "ds_algebra",
  "answer_format": "data_sufficiency",
  "question": "What is the value of x? (1) 3x + 2 = 17 (2) x + y = 12",
  "choices": {
    "A": "Statement (1) ALONE is sufficient, but statement (2) alone is not sufficient.",
    "B": "Statement (2) ALONE is sufficient, but statement (1) alone is not sufficient.",
    "C": "BOTH statements TOGETHER are sufficient, but NEITHER statement ALONE is sufficient.",
    "D": "EACH statement ALONE is sufficient.",
    "E": "Statements (1) and (2) TOGETHER are NOT sufficient."
  },
  "answer": {
    "choice": "A"
  },
  "solution": [
    "Statement (1) alone: x = 5, sufficient.",
    "Statement (2) alone: x is not fixed, not sufficient.",
    "Answer: A"
  ],
  "traps": [
    {
      "answer": "C",
      "error_type": "strategy",
      "why": "Check each statement alone first: one of them is already sufficient.",
      "corrected_step": "Statement (1) alone: x = 5, sufficient.",
      "misconception": "ds.combined_too_early"
    },
    {
      "answer": "D",
      "error_type": "strategy",
      "why": "Only one statement fixes the value; the other leaves it open.",
      "corrected_step": "Statement (1) alone: x = 5, sufficient.",
      "misconception": "ds.overcounted_sufficiency"
    },
    {
      "answer": "E",
      "error_type": "strategy",
      "why": "Combining the statements does fix the value.",
      "corrected_step": "Statement (1) alone: x = 5, sufficient.",
      "misconception": "ds.missed_together"
    }
  ],
  "ds": {
    "unknown": "x",
    "s1": [
      "3*x + 2 = 17"
    ],
    "s2": [
      "x + y = 12"
    ],
    "constraints": []
  },
  "difficulty": "medium",
  "provenance": {
    "source": "original_author",
    "source_id": "legacy-repository-seed:gmat-ds-001",
    "notes": "Pre-existing original seed item in the v0.9.2 repository; not sourced from an official or published exam question."
  }
}
```

### English `multiple_choice_one` without a passage (SAT R&W, Standard English Conventions)

Copied unchanged from `cartridges/sat_rw/generated/coverage2026.jsonl` (id `sat-rw-transition-01`).

```json
{
  "answer": {
    "choice": "D"
  },
  "answer_format": "multiple_choice_one",
  "choices": {
    "A": "For example",
    "B": "Similarly",
    "C": "Nevertheless",
    "D": "Therefore"
  },
  "content_area": "Expression of Ideas",
  "difficulty": "medium",
  "exam": "SAT",
  "id": "sat-rw-transition-01",
  "key_check": {
    "correct_text": "Therefore",
    "template": "sat.transitions.original.v2",
    "type": "template_answer"
  },
  "provenance": {
    "source": "original_template",
    "template": "sat.transitions.original.v2"
  },
  "question": "The first sample was contaminated. ___, the researchers repeated the analysis with a new sample.",
  "skill": "sat.rw.transitions",
  "solution": [
    "The second sentence is the result of the first, so the transition is 'Therefore'.",
    "Name the logical relationship between the two sentences, then pick the transition that signals it."
  ],
  "task_type": "transitions",
  "traps": [
    {
      "answer": "B",
      "corrected_step": "The second sentence is the result of the first, so the transition is 'Therefore'.",
      "error_type": "concept",
      "misconception": "eng.sat.transition.wrong_relation",
      "why": "'Similarly' signals a parallel case, but repeating the analysis is a consequence of the contamination."
    },
    {
      "answer": "C",
      "corrected_step": "The second sentence is the result of the first, so the transition is 'Therefore'.",
      "error_type": "concept",
      "misconception": "eng.sat.transition.wrong_relation",
      "why": "'Nevertheless' signals a surprising contrast; repeating a contaminated analysis is the expected response."
    },
    {
      "answer": "A",
      "corrected_step": "The second sentence is the result of the first, so the transition is 'Therefore'.",
      "error_type": "concept",
      "misconception": "eng.sat.transition.wrong_relation",
      "why": "'For example' introduces an illustration, and the repeated analysis does not illustrate contamination."
    }
  ]
}
```

### English passage item, `entailment_v2`, textual evidence (SAT R&W, 60-150 word passage)

Copied unchanged from `cartridges/sat_rw/generated/coverage2026.jsonl` (id `sat-rw-long-inference-01`).

```json
{
  "answer": {
    "choice": "D"
  },
  "answer_format": "multiple_choice_one",
  "choices": {
    "A": "white streetlights probably draw moths away from the flowers they would otherwise visit.",
    "B": "amber lighting makes flowers more attractive to the moths that feed on them at night.",
    "C": "the two roads probably differ in some feature other than their lighting color.",
    "D": "the light's color, not the roads' other features, probably explains the larger moth count near white lamps."
  },
  "content_area": "Information and Ideas",
  "difficulty": "medium",
  "evidence": {
    "contract": "entailment_v2",
    "flaws": {
      "A": {
        "note": "Circling the lamps is one observation, but the conclusion about white streetlights must explain the difference between the two roads.",
        "span": "circling the lamp posts instead of feeding on nearby flowers",
        "type": "too_narrow"
      },
      "B": {
        "note": "The study never measures flower attraction, so a claim about amber lighting and flowers has no support.",
        "span": null,
        "type": "unsupported"
      },
      "C": {
        "note": "The roads were alike in every other measured respect, so a difference besides lighting contradicts the text.",
        "span": "the roads were alike in every other measured respect",
        "type": "contradicted"
      }
    },
    "focus": "inference",
    "keys": {
      "D": {
        "rationale": "Equal roads and triple the moths near white lamps point to the light itself as the cause.",
        "spans": [
          "Over a summer, traps near the white lights collected roughly three times as many moths, and many of those moths were found circling the lamp posts instead of feeding on nearby flowers.",
          "Because the roads were alike in every other measured respect, the entomologists concluded that ___"
        ]
      }
    }
  },
  "exam": "SAT",
  "id": "sat-rw-long-inference-01",
  "key_check": {
    "correct_text": "the light's color, not the roads' other features, probably explains the larger moth count near white lamps.",
    "template": "sat.inference.entailment.v2",
    "type": "template_answer"
  },
  "provenance": {
    "source": "original_template",
    "template": "sat.inference.entailment.v2"
  },
  "question": "Which choice most logically completes the text? (Passage: Long passage: Streetlight color)",
  "skill": "sat.rw.inferences",
  "solution": [
    "Equal roads and triple the moths near white lamps point to the light itself as the cause.",
    "The cited evidence is: Over a summer, traps near the white lights collected roughly three times as many moths, and many of those moths were found circling the lamp posts instead of feeding on nearby flowers."
  ],
  "stimulus": {
    "passage": "Entomologists surveyed moths along two roads with identical vegetation and traffic. One road was lit by white streetlights; the other was lit by amber lights that emit far less blue and ultraviolet light. Over a summer, traps near the white lights collected roughly three times as many moths, and many of those moths were found circling the lamp posts instead of feeding on nearby flowers. Because the roads were alike in every other measured respect, the entomologists concluded that ___",
    "title": "Long passage: Streetlight color",
    "type": "passage"
  },
  "task_type": "inference",
  "traps": [
    {
      "answer": "B",
      "corrected_step": "Equal roads and triple the moths near white lamps point to the light itself as the cause. Evidence: “Over a summer, traps near the white lights collected roughly three times as many moths, and many of those moths were found circling the lamp posts instead of feeding on nearby flowers.”",
      "error_type": "concept",
      "misconception": "eng.reading.unsupported",
      "why": "The study never measures flower attraction, so a claim about amber lighting and flowers has no support."
    },
    {
      "answer": "A",
      "corrected_step": "Equal roads and triple the moths near white lamps point to the light itself as the cause. Evidence: “Over a summer, traps near the white lights collected roughly three times as many moths, and many of those moths were found circling the lamp posts instead of feeding on nearby flowers.”",
      "error_type": "concept",
      "misconception": "eng.reading.too_narrow",
      "why": "Circling the lamps is one observation, but the conclusion about white streetlights must explain the difference between the two roads."
    },
    {
      "answer": "C",
      "corrected_step": "Equal roads and triple the moths near white lamps point to the light itself as the cause. Evidence: “Over a summer, traps near the white lights collected roughly three times as many moths, and many of those moths were found circling the lamp posts instead of feeding on nearby flowers.”",
      "error_type": "misread",
      "misconception": "eng.reading.contradicted",
      "why": "The roads were alike in every other measured respect, so a difference besides lighting contradicts the text."
    }
  ]
}
```

### English passage item, `entailment_v2`, quantitative evidence with a table (SAT R&W)

Copied unchanged from `cartridges/sat_rw/generated/coverage2026.jsonl` (id `sat-rw-long-quant-01`).

```json
{
  "answer": {
    "choice": "A"
  },
  "answer_format": "multiple_choice_one",
  "choices": {
    "A": "Eastside visits rose by half, from 40 thousand to 60 thousand, while Harbor's rose by about 4 percent.",
    "B": "Harbor visits doubled between 2021 and 2024, making Harbor the fastest-growing branch of all.",
    "C": "Eastside grew because the branch added a new children's reading room in the spring of 2023.",
    "D": "Northgate visits grew by 25 percent, from 50 thousand in 2021 to nearly 63 thousand in 2024."
  },
  "content_area": "Information and Ideas",
  "difficulty": "medium",
  "evidence": {
    "claims": {
      "A": {
        "all": [
          {
            "a": [
              "Eastside",
              "2021"
            ],
            "b": [
              "Eastside",
              "2024"
            ],
            "kind": "pct_change",
            "tol": 1.0,
            "value": 50
          },
          {
            "a": [
              "Harbor",
              "2021"
            ],
            "b": [
              "Harbor",
              "2024"
            ],
            "kind": "pct_change",
            "tol": 0.5,
            "value": 4
          }
        ],
        "kind": "and"
      },
      "B": {
        "a": [
          "Harbor",
          "2024"
        ],
        "b": [
          "Harbor",
          "2021"
        ],
        "kind": "ratio",
        "tol": 0.05,
        "value": 2.0
      },
      "D": {
        "a": [
          "Northgate",
          "2021"
        ],
        "b": [
          "Northgate",
          "2024"
        ],
        "kind": "pct_change",
        "tol": 1.0,
        "value": 25
      }
    },
    "contract": "entailment_v2",
    "flaws": {
      "B": {
        "note": "Harbor rose from 75 thousand to 78 thousand, so doubling Harbor's visits contradicts the table.",
        "span": "Table A. Visits to three branch libraries, 2021 and 2024 (thousands)",
        "type": "contradicted"
      },
      "C": {
        "note": "The table gives visit counts only and cannot show that a children's reading room caused Eastside to grow.",
        "span": null,
        "type": "unsupported"
      },
      "D": {
        "note": "Northgate fell from 50 thousand to 40 thousand, so a 25 percent increase for Northgate contradicts the table.",
        "span": "Table A. Visits to three branch libraries, 2021 and 2024 (thousands)",
        "type": "contradicted"
      }
    },
    "focus": "evidence_quantitative",
    "keys": {
      "A": {
        "rationale": "Eastside rose from 40 to 60, which is 50 percent, and Harbor rose only from 75 to 78, about 4 percent.",
        "spans": [
          "Table A. Visits to three branch libraries, 2021 and 2024 (thousands)"
        ]
      }
    },
    "table": {
      "columns": [
        "2021",
        "2024"
      ],
      "row_header": "Branch",
      "rows": {
        "Eastside": [
          40,
          60
        ],
        "Harbor": [
          75,
          78
        ],
        "Northgate": [
          50,
          40
        ]
      },
      "title": "Table A. Visits to three branch libraries, 2021 and 2024 (thousands)"
    }
  },
  "exam": "SAT",
  "id": "sat-rw-long-quant-01",
  "key_check": {
    "correct_text": "Eastside visits rose by half, from 40 thousand to 60 thousand, while Harbor's rose by about 4 percent.",
    "template": "sat.command_of_quantitative_evidence.entailment.v2",
    "type": "template_answer"
  },
  "provenance": {
    "source": "original_template",
    "template": "sat.command_of_quantitative_evidence.entailment.v2"
  },
  "question": "Which choice most effectively uses data from the table to support the claim that one branch's visits grew much faster than the others'?",
  "skill": "sat.rw.command_evidence_quant",
  "solution": [
    "Eastside rose from 40 to 60, which is 50 percent, and Harbor rose only from 75 to 78, about 4 percent.",
    "The cited evidence is: Table A. Visits to three branch libraries, 2021 and 2024 (thousands)"
  ],
  "stimulus": {
    "passage": "A county library system tracked yearly visits at three branches to decide where to extend opening hours. Staff expected the busiest branch in 2021 to remain the busiest, but the figures for 2024 showed a different pattern. The board asked for a short summary of how each branch's visits changed between the two years so that hours could be matched to demand.\n\nTable A. Visits to three branch libraries, 2021 and 2024 (thousands)\nBranch | 2021 | 2024\nEastside | 40 | 60\nHarbor | 75 | 78\nNorthgate | 50 | 40",
    "title": "Long data item 1",
    "type": "passage"
  },
  "task_type": "command_of_quantitative_evidence",
  "traps": [
    {
      "answer": "D",
      "corrected_step": "Eastside rose from 40 to 60, which is 50 percent, and Harbor rose only from 75 to 78, about 4 percent. Evidence: “Table A. Visits to three branch libraries, 2021 and 2024 (thousands)”",
      "error_type": "misread",
      "misconception": "eng.reading.contradicted",
      "why": "Northgate fell from 50 thousand to 40 thousand, so a 25 percent increase for Northgate contradicts the table."
    },
    {
      "answer": "B",
      "corrected_step": "Eastside rose from 40 to 60, which is 50 percent, and Harbor rose only from 75 to 78, about 4 percent. Evidence: “Table A. Visits to three branch libraries, 2021 and 2024 (thousands)”",
      "error_type": "misread",
      "misconception": "eng.reading.contradicted",
      "why": "Harbor rose from 75 thousand to 78 thousand, so doubling Harbor's visits contradicts the table."
    },
    {
      "answer": "C",
      "corrected_step": "Eastside rose from 40 to 60, which is 50 percent, and Harbor rose only from 75 to 78, about 4 percent. Evidence: “Table A. Visits to three branch libraries, 2021 and 2024 (thousands)”",
      "error_type": "concept",
      "misconception": "eng.reading.unsupported",
      "why": "The table gives visit counts only and cannot show that a children's reading room caused Eastside to grow."
    }
  ]
}
```

### English passage item, `entailment_v2`, cross-text (SAT R&W)

Copied unchanged from `cartridges/sat_rw/generated/coverage2026.jsonl` (id `sat-rw-long-cross-text-connection-01`).

```json
{
  "answer": {
    "choice": "D"
  },
  "answer_format": "multiple_choice_one",
  "choices": {
    "A": "By claiming that hallway conversations have never produced any useful ideas in the history of business.",
    "B": "By agreeing with Marsh that remote work reduces the number of patents that a company files.",
    "C": "By arguing that every company should move to remote work to increase collaboration among staff.",
    "D": "By pointing out that patent filings held up at their firm, yet cautioning that younger companies might differ."
  },
  "content_area": "Craft and Structure",
  "difficulty": "medium",
  "evidence": {
    "contract": "entailment_v2",
    "flaws": {
      "A": {
        "note": "The researchers do not discuss hallway conversations at all, so this sweeping claim has no basis in Text 2.",
        "span": null,
        "type": "unsupported"
      },
      "B": {
        "note": "Patent filings held steady at the firm, so the researchers would not agree that remote work reduces them.",
        "span": "Patent filings held steady",
        "type": "contradicted"
      },
      "C": {
        "note": "The researchers caution that younger firms may not benefit, so they would not recommend universal remote work.",
        "span": "younger firms may not be so fortunate",
        "type": "contradicted"
      }
    },
    "focus": "cross_text",
    "keys": {
      "D": {
        "rationale": "Steady patents challenge Marsh's prediction, yet the researchers limit their conclusion to firms like theirs.",
        "spans": [
          "Companies that keep staff in offices will therefore generate more new products over time than companies that do not.",
          "Patent filings held steady, and cross-team collaboration, measured by shared documents, rose.",
          "The researchers caution that the firm already had strong collaborative habits and that younger firms may not be so fortunate."
        ]
      }
    }
  },
  "exam": "SAT",
  "id": "sat-rw-long-cross-text-connection-01",
  "key_check": {
    "correct_text": "By pointing out that patent filings held up at their firm, yet cautioning that younger companies might differ.",
    "template": "sat.cross_text_connection.entailment.v2",
    "type": "template_answer"
  },
  "provenance": {
    "source": "original_template",
    "template": "sat.cross_text_connection.entailment.v2"
  },
  "question": "Based on the texts, how would the researchers in Text 2 most likely respond to Marsh's claim in Text 1?",
  "skill": "sat.rw.cross_text",
  "solution": [
    "Steady patents challenge Marsh's prediction, yet the researchers limit their conclusion to firms like theirs.",
    "The cited evidence is: Companies that keep staff in offices will therefore generate more new products over time than companies that do not."
  ],
  "stimulus": {
    "passage": "Text 1\nEconomist Lena Marsh argues that remote work harms innovation. Ideas, she says, often arise from chance conversations in hallways and shared kitchens, and once workers scatter to their homes those encounters disappear. Companies that keep staff in offices will therefore generate more new products over time than companies that do not.\n\nText 2\nResearchers at a software firm tracked patents filed by teams before and after the firm went remote. Patent filings held steady, and cross-team collaboration, measured by shared documents, rose. The researchers caution that the firm already had strong collaborative habits and that younger firms may not be so fortunate.",
    "title": "Long passage: Remote work and ideas",
    "type": "passage"
  },
  "task_type": "cross_text_connection",
  "traps": [
    {
      "answer": "B",
      "corrected_step": "Steady patents challenge Marsh's prediction, yet the researchers limit their conclusion to firms like theirs. Evidence: “Companies that keep staff in offices will therefore generate more new products over time than companies that do not.”",
      "error_type": "misread",
      "misconception": "eng.reading.contradicted",
      "why": "Patent filings held steady at the firm, so the researchers would not agree that remote work reduces them."
    },
    {
      "answer": "C",
      "corrected_step": "Steady patents challenge Marsh's prediction, yet the researchers limit their conclusion to firms like theirs. Evidence: “Companies that keep staff in offices will therefore generate more new products over time than companies that do not.”",
      "error_type": "misread",
      "misconception": "eng.reading.contradicted",
      "why": "The researchers caution that younger firms may not benefit, so they would not recommend universal remote work."
    },
    {
      "answer": "A",
      "corrected_step": "Steady patents challenge Marsh's prediction, yet the researchers limit their conclusion to firms like theirs. Evidence: “Companies that keep staff in offices will therefore generate more new products over time than companies that do not.”",
      "error_type": "concept",
      "misconception": "eng.reading.unsupported",
      "why": "The researchers do not discuss hallway conversations at all, so this sweeping claim has no basis in Text 2."
    }
  ]
}
```

### GMAT Critical Reasoning item (`entailment_v2` with a `cr_*` focus)

Copied unchanged from `cartridges/gmat_verbal/generated/coverage2026.jsonl` (id `gmat-v-crl-01`).

```json
{
  "answer": {
    "choice": "B"
  },
  "answer_format": "multiple_choice_one",
  "choices": {
    "A": "The loyalty program will keep raising the bakery's sales for as long as it continues to run.",
    "B": "No other change in those months, such as population growth nearby, produced the bakery's higher sales.",
    "C": "The free loaves given away under the program cost the bakery less than the extra sales earned.",
    "D": "Customers who joined the loyalty program bought no more bread than they had before joining.",
    "E": "The bakery charged lower prices for bread than the other bakeries in the neighborhood did."
  },
  "content_area": "Critical Reasoning",
  "difficulty": "medium",
  "evidence": {
    "contract": "entailment_v2",
    "flaws": {
      "A": {
        "note": "The argument concerns the six months already observed, so it does not require sales to keep rising indefinitely.",
        "span": null,
        "type": "too_broad"
      },
      "C": {
        "note": "Profit from the free loaves is irrelevant, because the conclusion is about what caused the sales increase and not about its profit.",
        "span": null,
        "type": "unsupported"
      },
      "D": {
        "note": "If members bought no more bread, the program could not explain the sales increase, so this option denies what the owner needs.",
        "span": "sales rose by 12 percent",
        "type": "contradicted"
      },
      "E": {
        "note": "Prices at other bakeries are a comparison with competitors, not a requirement for the program to have caused the sales increase.",
        "span": "The owner concludes that the loyalty program caused the increase in sales",
        "type": "wrong_scope"
      }
    },
    "focus": "cr_assumption",
    "keys": {
      "B": {
        "rationale": "The owner's causal claim fails if some other change in those months explains the higher sales.",
        "spans": [
          "sales rose by 12 percent compared with the same months of the previous year",
          "the loyalty program caused the increase in sales"
        ]
      }
    },
    "misconception_alternatives": {
      "A": [
        "eng.cr.overstates"
      ],
      "C": [
        "eng.cr.irrelevant_detail"
      ],
      "D": [
        "eng.cr.reverses_direction"
      ],
      "E": [
        "eng.cr.scope_shift"
      ]
    }
  },
  "exam": "GMAT",
  "id": "gmat-v-crl-01",
  "key_check": {
    "correct_text": "No other change in those months, such as population growth nearby, produced the bakery's higher sales.",
    "template": "gmat.verbal.cr_assumption.original.v2",
    "type": "template_answer"
  },
  "provenance": {
    "source": "original_template",
    "template": "gmat.verbal.cr_assumption.original.v2"
  },
  "question": "The conclusion above depends on which of the following assumptions? (Passage: CR argument: Bakery loyalty)",
  "skill": "gmat.verbal.cr.assumption",
  "solution": [
    "The owner's causal claim fails if some other change in those months explains the higher sales.",
    "The cited evidence is: sales rose by 12 percent compared with the same months of the previous year"
  ],
  "stimulus": {
    "passage": "A neighborhood bakery introduced a loyalty program in which customers earn a free loaf for every ten purchases. In the six months after the program began, the bakery's sales rose by 12 percent compared with the same months of the previous year. The owner concludes that the loyalty program caused the increase in sales.",
    "title": "CR argument: Bakery loyalty",
    "type": "passage"
  },
  "task_type": "cr_assumption",
  "traps": [
    {
      "answer": "E",
      "corrected_step": "The owner's causal claim fails if some other change in those months explains the higher sales. Evidence: “sales rose by 12 percent compared with the same months of the previous year”",
      "error_type": "concept",
      "misconception": "eng.cr.scope_shift",
      "why": "Prices at other bakeries are a comparison with competitors, not a requirement for the program to have caused the sales increase."
    },
    {
      "answer": "D",
      "corrected_step": "The owner's causal claim fails if some other change in those months explains the higher sales. Evidence: “sales rose by 12 percent compared with the same months of the previous year”",
      "error_type": "misread",
      "misconception": "eng.cr.reverses_direction",
      "why": "If members bought no more bread, the program could not explain the sales increase, so this option denies what the owner needs."
    },
    {
      "answer": "A",
      "corrected_step": "The owner's causal claim fails if some other change in those months explains the higher sales. Evidence: “sales rose by 12 percent compared with the same months of the previous year”",
      "error_type": "concept",
      "misconception": "eng.cr.overstates",
      "why": "The argument concerns the six months already observed, so it does not require sales to keep rising indefinitely."
    },
    {
      "answer": "C",
      "corrected_step": "The owner's causal claim fails if some other change in those months explains the higher sales. Evidence: “sales rose by 12 percent compared with the same months of the previous year”",
      "error_type": "misread",
      "misconception": "eng.cr.irrelevant_detail",
      "why": "Profit from the free loaves is irrelevant, because the conclusion is about what caused the sales increase and not about its profit."
    }
  ]
}
```

### `multiple_choice_multi` with `entailment_v2` (GRE Reading Comprehension, select all that apply)

Copied unchanged from `cartridges/gre_verbal/generated/coverage2026.jsonl` (id `gre-rc-multi-01`).

```json
{
  "answer": {
    "choices": [
      "B",
      "C"
    ]
  },
  "answer_format": "multiple_choice_multi",
  "choices": {
    "A": "Prices that were rounded to the nearest whole coin.",
    "B": "Debts attributed to a person who had no dealings with the firm.",
    "C": "Entries that were altered after they were first written."
  },
  "content_area": "Reading Comprehension",
  "difficulty": "hard",
  "evidence": {
    "contract": "entailment_v2",
    "flaws": {
      "A": {
        "note": "Rounding of prices is never mentioned among the features of the account books.",
        "span": null,
        "type": "unsupported"
      }
    },
    "focus": "inference",
    "keys": {
      "B": {
        "rationale": "The passage lists debts recorded under an outsider's name as the second oddity.",
        "spans": [
          "recorded under the name of a third party who had never traded with the firm"
        ]
      },
      "C": {
        "rationale": "The passage lists after-the-fact revision as an oddity that simple bookkeeping does not explain.",
        "spans": [
          "entries were frequently revised after the fact"
        ]
      }
    }
  },
  "exam": "GRE",
  "id": "gre-rc-multi-01",
  "key_check": {
    "correct_texts": [
      "Entries that were altered after they were first written.",
      "Debts attributed to a person who had no dealings with the firm."
    ],
    "template": "gre.reading_comprehension.multiple_select.entailment.v2",
    "type": "choice_text_set"
  },
  "provenance": {
    "source": "original_template",
    "template": "gre.reading_comprehension.multiple_select.entailment.v2"
  },
  "question": "Consider each of the choices separately and select all that apply. According to the passage, which of the following is a feature of the Genoese account books that the author considers hard to explain as simple bookkeeping?",
  "skill": "gre.verbal.reading_comprehension",
  "solution": [
    "The passage lists after-the-fact revision as an oddity that simple bookkeeping does not explain.",
    "The passage lists debts recorded under an outsider's name as the second oddity."
  ],
  "stimulus": {
    "passage": "Economic historians have long treated medieval merchant ledgers as neutral records of transactions, mining them for price series and trade volumes. That practice assumes the ledgers were kept to describe what happened. A careful reading of several Genoese account books, however, suggests a different purpose: entries were frequently revised after the fact, and debts that remained unpaid for years were sometimes recorded under the name of a third party who had never traded with the firm. The pattern is hard to reconcile with simple bookkeeping. It is more consistent with accounts maintained to persuade a future reader, perhaps a magistrate or a business partner, that the firm's dealings had been orderly. If so, historians must ask not only what a ledger records but for whom it was written.",
    "title": "GRE passage: ledgers",
    "type": "passage"
  },
  "task_type": "reading_comprehension.multiple_select",
  "traps": [
    {
      "answer": "A",
      "corrected_step": "The passage lists after-the-fact revision as an oddity that simple bookkeeping does not explain. Evidence: “entries were frequently revised after the fact”",
      "error_type": "concept",
      "misconception": "eng.reading.unsupported",
      "why": "Rounding of prices is never mentioned among the features of the account books."
    }
  ]
}
```

### `multi_blank_choice` (GRE Text Completion)

Copied unchanged from `cartridges/gre_verbal/generated/coverage2026.jsonl` (id `gre-tc-multi-01`).

```json
{
  "answer": {
    "blanks": {
      "1": "B",
      "2": "A"
    }
  },
  "answer_format": "multi_blank_choice",
  "content_area": "Text Completion",
  "difficulty": "medium",
  "evidence": {
    "clues": {
      "1": {
        "rationale": "A small sample and a refusal to claim more explain why the researchers stayed careful about the early results.",
        "span": "with only a small sample, they declined to describe the results as anything more than"
      },
      "2": {
        "rationale": "Waiting for a larger study means the researchers treat the current results as early and open to revision.",
        "span": "until a larger study could be completed"
      }
    },
    "contract": "blanks_v2",
    "flaws": {
      "1": {
        "A": {
          "note": "'Indifferent' is not suggested; the researchers took care over the results.",
          "type": "unsupported"
        },
        "C": {
          "note": "'Jubilant' is the opposite of remaining cautious about a small sample.",
          "type": "contradicted"
        }
      },
      "2": {
        "B": {
          "note": "'Definitive' conflicts with waiting for a larger study to be completed.",
          "type": "contradicted"
        },
        "C": {
          "note": "'Embellished' concerns decoration of results, not their status pending a larger study.",
          "type": "wrong_scope"
        }
      }
    }
  },
  "exam": "GRE",
  "id": "gre-tc-multi-01",
  "key_check": {
    "support_spans": {
      "1": "with only a small sample, they declined to describe the results as anything more than",
      "2": "until a larger study could be completed"
    },
    "type": "multi_blank_key"
  },
  "provenance": {
    "source": "original_template",
    "template": "gre.gre_text_completion_multi_blank.blanks.v2"
  },
  "question": "Select one entry for each blank that best completes the text in the text titled “Provisional findings”.",
  "skill": "gre.verbal.text_completion",
  "solution": [
    "Blank 1: guarded. A small sample and a refusal to claim more explain why the researchers stayed careful about the early results.",
    "Blank 2: preliminary. Waiting for a larger study means the researchers treat the current results as early and open to revision."
  ],
  "stimulus": {
    "options": {
      "1": {
        "A": "indifferent",
        "B": "guarded",
        "C": "jubilant"
      },
      "2": {
        "A": "preliminary",
        "B": "definitive",
        "C": "embellished"
      }
    },
    "passage": "The first measurements seemed to favor the proposal, yet the researchers remained (1) ______ : with only a small sample, they declined to describe the results as anything more than (2) ______ until a larger study could be completed.",
    "title": "Provisional findings",
    "type": "reading_text"
  },
  "task_type": "gre_text_completion_multi_blank",
  "traps": [
    {
      "answer": "1:A,2:A",
      "corrected_step": "Blank 1: guarded. A small sample and a refusal to claim more explain why the researchers stayed careful about the early results.",
      "error_type": "concept",
      "misconception": "eng.reading.unsupported",
      "why": "'Indifferent' is not suggested; the researchers took care over the results."
    },
    {
      "answer": "1:C,2:A",
      "corrected_step": "Blank 1: guarded. A small sample and a refusal to claim more explain why the researchers stayed careful about the early results.",
      "error_type": "misread",
      "misconception": "eng.reading.contradicted",
      "why": "'Jubilant' is the opposite of remaining cautious about a small sample."
    },
    {
      "answer": "1:B,2:B",
      "corrected_step": "Blank 2: preliminary. Waiting for a larger study means the researchers treat the current results as early and open to revision.",
      "error_type": "misread",
      "misconception": "eng.reading.contradicted",
      "why": "'Definitive' conflicts with waiting for a larger study to be completed."
    },
    {
      "answer": "1:B,2:C",
      "corrected_step": "Blank 2: preliminary. Waiting for a larger study means the researchers treat the current results as early and open to revision.",
      "error_type": "misread",
      "misconception": "eng.reading.wrong_scope",
      "why": "'Embellished' concerns decoration of results, not their status pending a larger study."
    }
  ]
}
```

### `passage_select` (GRE Reading Comprehension)

Copied unchanged from `cartridges/gre_verbal/generated/coverage2026.jsonl` (id `gre-rc-select-01`).

```json
{
  "answer": {
    "span_id": "S2"
  },
  "answer_format": "passage_select",
  "content_area": "Reading Comprehension",
  "difficulty": "medium",
  "exam": "GRE",
  "id": "gre-rc-select-01",
  "key_check": {
    "required_phrase": "independent instrument",
    "type": "passage_selection"
  },
  "provenance": {
    "source": "original_template",
    "template": "gre.gre_select_in_passage.v1"
  },
  "question": "Select the sentence that provides direct evidence that the result was independently replicated.",
  "skill": "gre.verbal.reading_comprehension",
  "solution": [
    "Segment S2 contains the relevant phrase: independent instrument"
  ],
  "stimulus": {
    "segments": [
      {
        "id": "S1",
        "text": "The first paragraph introduces a long-standing debate about the source of the unusual readings."
      },
      {
        "id": "S2",
        "text": "The researchers repeated the measurements using an independent instrument and obtained the same pattern."
      },
      {
        "id": "S3",
        "text": "The final paragraph lists several questions that remain unresolved."
      },
      {
        "id": "S4",
        "text": "An earlier team repeated the experiment once with the same instrument and reported a different pattern."
      },
      {
        "id": "S5",
        "text": "Some readers wonder whether the instrument itself produced the unusual readings."
      }
    ],
    "title": "Original passage",
    "type": "segmented_passage"
  },
  "task_type": "gre_select_in_passage",
  "traps": [
    {
      "answer": "S1",
      "corrected_step": "Segment S2 contains the relevant phrase: independent instrument",
      "error_type": "misread",
      "misconception": "eng.reading.wrong_scope",
      "why": "S1 only introduces a debate; it does not report any replication."
    },
    {
      "answer": "S3",
      "corrected_step": "Segment S2 contains the relevant phrase: independent instrument",
      "error_type": "misread",
      "misconception": "eng.reading.wrong_scope",
      "why": "S3 lists unresolved questions, which is the opposite of direct evidence that the result was replicated."
    },
    {
      "answer": "S4",
      "corrected_step": "Segment S2 contains the relevant phrase: independent instrument",
      "error_type": "misread",
      "misconception": "eng.reading.contradicted",
      "why": "S4 describes a repetition with the same instrument that found a different pattern, so it is neither independent nor a replication of the result."
    },
    {
      "answer": "S5",
      "corrected_step": "Segment S2 contains the relevant phrase: independent instrument",
      "error_type": "misread",
      "misconception": "eng.reading.wrong_scope",
      "why": "S5 raises doubt about the instrument; it reports no second measurement that agrees with the first."
    }
  ]
}
```

### `matching` (IELTS Reading)

Copied unchanged from `cartridges/ielts_english/generated/coverage2026.jsonl` (id `ielts-read-match-info-01`).

```json
{
  "answer": {
    "pairs": {
      "1": "A",
      "2": "B",
      "3": "C"
    }
  },
  "answer_format": "matching",
  "choices": {
    "A": "archive volunteers",
    "B": "review team",
    "C": "project team",
    "D": "visiting residents"
  },
  "content_area": "Reading",
  "difficulty": "medium",
  "evidence": {
    "support_spans": {
      "1": "The archive volunteers checked each map's date and place name.",
      "2": "The review team examined whether descriptions helped users find records.",
      "3": "The project team recommended periodic review of the catalogue."
    }
  },
  "exam": "IELTS",
  "id": "ielts-read-match-info-01",
  "key_check": {
    "support_spans": {
      "1": "The archive volunteers checked each map's date and place name.",
      "2": "The review team examined whether descriptions helped users find records.",
      "3": "The project team recommended periodic review of the catalogue."
    },
    "type": "matching_evidence"
  },
  "provenance": {
    "source": "original_template",
    "template": "ielts.ielts_matching_information.v1"
  },
  "question": "Match each detail to the group responsible for it.",
  "skill": "ielts.reading.matching_information",
  "solution": [
    "1 matches A: The archive volunteers checked each map's date and place name.",
    "2 matches B: The review team examined whether descriptions helped users find records.",
    "3 matches C: The project team recommended periodic review of the catalogue."
  ],
  "stimulus": {
    "passage": "The archive volunteers checked each map's date and place name. The review team examined whether descriptions helped users find records. The project team recommended periodic review of the catalogue.",
    "prompts": {
      "1": "verified the basic details of each map",
      "2": "assessed whether the descriptions were useful to searchers",
      "3": "advised that the catalogue be revisited from time to time"
    },
    "title": "Original reading text",
    "type": "reading_text"
  },
  "task_type": "ielts_matching_information",
  "traps": [
    {
      "answer": "1:B,2:A,3:C",
      "corrected_step": "1 matches A: The archive volunteers checked each map's date and place name.",
      "error_type": "strategy",
      "misconception": "eng.ielts.matching.keyword_match",
      "why": "Checking dates and place names is credited to the archive volunteers; the review team examined whether descriptions helped users, so prompts 1 and 2 are swapped."
    },
    {
      "answer": "1:A,2:C,3:B",
      "corrected_step": "1 matches A: The archive volunteers checked each map's date and place name.",
      "error_type": "strategy",
      "misconception": "eng.ielts.matching.keyword_match",
      "why": "'Review' appears in both 'review team' and 'periodic review', but the project team made the recommendation and the review team judged the descriptions."
    }
  ]
}
```

### `text_entry` (IELTS Reading)

Copied unchanged from `cartridges/ielts_english/generated/coverage2026.jsonl` (id `ielts-read-sentence-01`).

```json
{
  "answer": {
    "aliases": [],
    "text": "district"
  },
  "answer_format": "text_entry",
  "content_area": "Reading",
  "difficulty": "medium",
  "evidence": {
    "support_span": "The archive retained uncertain dates in a separate field while grouping related records by district."
  },
  "exam": "IELTS",
  "id": "ielts-read-sentence-01",
  "key_check": {
    "accepted": [
      "district"
    ],
    "type": "text_entry"
  },
  "provenance": {
    "source": "original_template",
    "template": "ielts.ielts_sentence_completion.v1"
  },
  "question": "Complete the sentence: The archive grouped related records by ___.",
  "skill": "ielts.reading.sentence_completion",
  "solution": [
    "The answer is stated in this sentence: The archive retained uncertain dates in a separate field while grouping related records by district."
  ],
  "stimulus": {
    "passage": "A community archive developed a digital catalogue to help residents locate historic maps. Volunteers first checked each map's date and place name. The archive retained uncertain dates in a separate field while grouping related records by district. A review found that users located requested maps more quickly when descriptions included both a place and a historical period. The project team recommends periodic review because new records may change how collections are grouped.",
    "title": "Original reading text",
    "type": "reading_text"
  },
  "task_type": "ielts_sentence_completion",
  "traps": [
    {
      "answer": "historical period",
      "corrected_step": "The answer is stated in this sentence: The archive retained uncertain dates in a separate field while grouping related records by district.",
      "error_type": "misread",
      "misconception": "eng.reading.detail_substitution",
      "why": "'historical period' belongs to the finding about helpful descriptions; the grouping of related records was by 'district'."
    }
  ]
}
```

### `text_completion` (IELTS Reading summary)

Copied unchanged from `cartridges/ielts_english/generated/coverage2026.jsonl` (id `ielts-read-summary-01`).

```json
{
  "answer": {
    "aliases": [
      [
        "district"
      ],
      [
        "periodic"
      ]
    ],
    "parts": [
      "district",
      "periodic"
    ]
  },
  "answer_format": "text_completion",
  "content_area": "Reading",
  "difficulty": "medium",
  "evidence": {
    "support_spans": [
      "The archive retained uncertain dates in a separate field while grouping related records by district.",
      "The project team recommends periodic review"
    ]
  },
  "exam": "IELTS",
  "id": "ielts-read-summary-01",
  "key_check": {
    "accepted": [
      [
        "district",
        "district"
      ],
      [
        "periodic",
        "periodic"
      ]
    ],
    "type": "text_completion"
  },
  "provenance": {
    "source": "original_template",
    "template": "ielts.ielts_summary_completion.v1"
  },
  "question": "Complete the summary with words from the passage: The archive grouped related records by (1) ____, and the project team recommends (2) ____ review of the catalogue.",
  "skill": "ielts.reading.summary_completion",
  "solution": [
    "Gap 1: district is supported by: The archive retained uncertain dates in a separate field while grouping related records by district.",
    "Gap 2: periodic is supported by: The project team recommends periodic review"
  ],
  "stimulus": {
    "passage": "A community archive developed a digital catalogue to help residents locate historic maps. Volunteers first checked each map's date and place name. The archive retained uncertain dates in a separate field while grouping related records by district. A review found that users located requested maps more quickly when descriptions included both a place and a historical period. The project team recommends periodic review because new records may change how collections are grouped.",
    "title": "Original reading text",
    "type": "reading_text"
  },
  "task_type": "ielts_summary_completion",
  "traps": [
    {
      "answer": "historical|periodic",
      "corrected_step": "Gap 1: district is supported by: The archive retained uncertain dates in a separate field while grouping related records by district.",
      "error_type": "misread",
      "misconception": "eng.reading.detail_substitution",
      "why": "The first gap is how records were grouped, which the passage gives as 'district', not 'historical'."
    },
    {
      "answer": "district|historical",
      "corrected_step": "Gap 1: district is supported by: The archive retained uncertain dates in a separate field while grouping related records by district.",
      "error_type": "misread",
      "misconception": "eng.reading.detail_substitution",
      "why": "The second gap needs the kind of review the team recommends, 'periodic'; 'historical' belongs to the description of maps."
    }
  ]
}
```

### `word_completion` (TOEFL Complete the Words)

Copied unchanged from `cartridges/toefl_english/generated/seed2026.jsonl` (id `toefl-cw-001`).

```json
{
  "answer": {
    "parts": [
      "rded",
      "uced",
      "ging",
      "rchers",
      "ements",
      "ations",
      "ther",
      "ared",
      "tions",
      "pment"
    ]
  },
  "answer_format": "word_completion",
  "content_area": "Reading",
  "difficulty": "medium",
  "exam": "TOEFL",
  "id": "toefl-cw-001",
  "key_check": [
    {
      "prefix": "reco",
      "suffix": "rded",
      "word": "recorded"
    },
    {
      "prefix": "red",
      "suffix": "uced",
      "word": "reduced"
    },
    {
      "prefix": "chan",
      "suffix": "ging",
      "word": "changing"
    },
    {
      "prefix": "Resea",
      "suffix": "rchers",
      "word": "Researchers"
    },
    {
      "prefix": "measur",
      "suffix": "ements",
      "word": "measurements"
    },
    {
      "prefix": "observ",
      "suffix": "ations",
      "word": "observations"
    },
    {
      "prefix": "whe",
      "suffix": "ther",
      "word": "whether"
    },
    {
      "prefix": "appe",
      "suffix": "ared",
      "word": "appeared"
    },
    {
      "prefix": "loca",
      "suffix": "tions",
      "word": "locations"
    },
    {
      "prefix": "equi",
      "suffix": "pment",
      "word": "equipment"
    }
  ],
  "provenance": {
    "source": "original_template",
    "template": "toefl.complete_words.v1"
  },
  "question": "Complete the missing letter groups in the paragraph, in numbered order.",
  "skill": "toefl.reading.complete_the_words",
  "solution": [
    "1. recorded (missing letters: rded)",
    "2. reduced (missing letters: uced)",
    "3. changing (missing letters: ging)",
    "4. Researchers (missing letters: rchers)",
    "5. measurements (missing letters: ements)",
    "6. observations (missing letters: ations)",
    "7. whether (missing letters: ther)",
    "8. appeared (missing letters: ared)",
    "9. locations (missing letters: tions)",
    "10. equipment (missing letters: pment)"
  ],
  "stimulus": {
    "passage": "The research station at North Valley began monitoring local bird populations after nearby residents reported unusual seasonal changes. The team first [1] reco____ conditions at the same hour each day, which [2] red____ variation caused by [3] chan____ routines. [4] Resea____ then compared the [5] measur____ with archived [6] observ____ and checked [7] whe____ the pattern [8] appe____ across several [9] loca____. They also documented [10] equi____ failures so that missing readings would not be mistaken for real changes. At the end of the project, the team published its methods and explained which conclusions remained uncertain.",
    "type": "cloze_passage"
  },
  "task_type": "complete_the_words",
  "traps": [
    {
      "answer": "recorded|reduced|changing|researchers|measurements|observations|whether|appeared|locations|equipment",
      "corrected_step": "Type only the missing letters of each word, in gap order; gap 1 is 'reco' + 'rded'.",
      "error_type": "slip",
      "misconception": "eng.toefl.cloze.retyped_prefix",
      "why": "Entering the whole word ('recorded') instead of its missing letters ('rded') repeats the prefix 'reco' already printed in gap 1, and the same slip repeats up to 'equipment'."
    },
    {
      "answer": "uced|ging|rchers|ements|ations|ther|ared|tions|pment|rded",
      "corrected_step": "Type only the missing letters of each word, in gap order; gap 1 is 'reco' + 'rded'.",
      "error_type": "slip",
      "misconception": "eng.toefl.cloze.gap_order_shift",
      "why": "Answers are scored in gap order; shifting every answer one gap to the left puts 'uced' in gap 1, where 'recorded' needs 'rded', and the last gap ('equipment') then receives 'rded'."
    }
  ]
}
```

### `word_order` (TOEFL Build a Sentence)

Copied unchanged from `cartridges/toefl_english/generated/seed2026.jsonl` (id `toefl-bs-001`).

```json
{
  "answer": {
    "order": [
      "T4",
      "T3",
      "T1",
      "T2"
    ]
  },
  "answer_format": "word_order",
  "choices": {
    "T1": "moved its equipment",
    "T2": "to higher ground.",
    "T3": "the field team",
    "T4": "Because the river level rose overnight,"
  },
  "content_area": "Writing",
  "difficulty": "easy",
  "exam": "TOEFL",
  "id": "toefl-bs-001",
  "key_check": {
    "expected_text": "Because the river level rose overnight, the field team moved its equipment to higher ground."
  },
  "provenance": {
    "source": "original_template",
    "template": "toefl.build_sentence.v1"
  },
  "question": "Arrange the word groups to form one complete, grammatical sentence.",
  "skill": "toefl.writing.build_sentence",
  "solution": [
    "Because the river level rose overnight, the field team moved its equipment to higher ground."
  ],
  "stimulus": {
    "instruction": "Use every tile exactly once.",
    "type": "word_tiles"
  },
  "task_type": "build_sentence",
  "traps": [
    {
      "answer": "T3,T1,T2,T4",
      "corrected_step": "Build the sentence in this order: Because the river level rose overnight, the field team moved its equipment to higher ground.",
      "error_type": "concept",
      "misconception": "eng.toefl.order.clause_misplaced",
      "why": "Moving the opening clause 'Because the river level rose overnight' to the end leaves 'the field team moved its equipment to higher ground.' as the main clause and turns the subordinate clause into an afterthought without its comma."
    },
    {
      "answer": "T4,T1,T3,T2",
      "corrected_step": "Build the sentence in this order: Because the river level rose overnight, the field team moved its equipment to higher ground.",
      "error_type": "concept",
      "misconception": "eng.toefl.order.verb_before_subject",
      "why": "Putting 'moved its equipment' before 'the field team' places the verb phrase ahead of its subject, so 'Because the river level rose overnight, moved its equipment the field team to higher ground.' is not a grammatical statement."
    }
  ]
}
```

### Review-queue row (dataset import awaiting a human or code verdict; never served)

Copied unchanged from `cartridges/gre_quant/review/aqua_rat.jsonl` (id `gre-quant-aqua-00000`).

```json
{
  "id": "gre-quant-aqua-00000",
  "question": "Three birds are flying at a fast rate of 900 kilometers per hour. What is their speed in miles per minute? [1km = 0.6 miles]",
  "choices": {
    "A": "32400",
    "B": "6000",
    "C": "600",
    "D": "60000",
    "E": "10"
  },
  "answer": {
    "choice": "A"
  },
  "rationale": "To calculate the equivalent of miles in a kilometer\n0.6 kilometers = 1 mile\n900 kilometers = (0.6)*900 = 540 miles\nIn 1 hour there are 60 minutes\nSpeed in miles/minutes = 60 * 540 = 32400\nCorrect answer - A",
  "review_status": "draft",
  "review_note": "AQuA-RAT is crowd-sourced; verify the key and assign a skill",
  "provenance": {
    "source": "licensed",
    "licence_id": "Apache-2.0:aqua_rat",
    "dataset": "aqua_rat",
    "row": 0,
    "attribution": "AQuA-RAT, Ling et al. 2017, DeepMind, Apache 2.0"
  }
}
```

### Decision row (append-only audit trail written by the review CLI)

Copied unchanged from `cartridges/gre_quant/review/decisions.jsonl` (id `gre-quant-aqua-00218`).

```json
{
  "id": "gre-quant-aqua-00218",
  "decision": "approved",
  "reviewer": "claude-content-qa-v014 (code-verified, no human sign-off)",
  "at": "2026-11-09T09:32:16Z",
  "method": "code",
  "skill": "fractions_percents",
  "verification": {
    "status": "verified",
    "method": "simple_interest_days",
    "detail": "code computed 35.0685 = option A"
  },
  "reason": null
}
```

### Approved imported row (what the CLI writes after approval; served)

Copied unchanged from `cartridges/gre_quant/imported/aqua_rat.jsonl` (id `gre-quant-aqua-00218`).

```json
{
  "id": "gre-quant-aqua-00218",
  "content_area": "Arithmetic",
  "skill": "fractions_percents",
  "answer_format": "multiple_choice_one",
  "question": "What is the interest due after 40 days for Rs. 3200 at 10% interest per year?",
  "choices": {
    "A": "35.07",
    "B": "36.21",
    "C": "35.52",
    "D": "34",
    "E": "34.25"
  },
  "answer": {
    "choice": "A"
  },
  "solution": [
    "interest = 3200 × 10/100 × 40/365 (365-day year) = 35.0685",
    "Answer: A"
  ],
  "review_status": "approved",
  "provenance": {
    "source": "licensed",
    "licence_id": "Apache-2.0:aqua_rat",
    "dataset": "aqua_rat",
    "row": 218,
    "attribution": "AQuA-RAT, Ling et al. 2017, DeepMind, Apache 2.0",
    "verified_by": "code",
    "reviewer": "claude-content-qa-v014 (code-verified, no human sign-off)",
    "reviewed_at": "2026-11-09T09:32:16Z",
    "verification": {
      "status": "verified",
      "method": "simple_interest_days",
      "detail": "code computed 35.0685 = option A"
    }
  },
  "difficulty": "easy"
}
```

