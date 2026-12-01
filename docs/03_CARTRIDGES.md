# 03 · Cartridges: the question banks

Status: current for v0.19.1.

A **cartridge** is one exam section packaged as plain files. The checker, practice, mocks and the learning
loop read everything exam-specific from it. You can extend the data without touching code.

```
cartridges/sat_math/
├── cartridge.json      what the section is: content areas, skills, answer formats
├── questions.jsonl     hand-written items: one JSON object per line (optional)
├── generated/*.jsonl   items written by templates and content builders (`tools generate`, `tools build-v15`, ...)
├── imported/*.jsonl    items from licensed public datasets (`datasets.py`), where a cartridge has them
└── review/             review decisions for imported items (not loaded as questions)
```

The loader (`cartridge.load_cartridge`) reads `questions.jsonl`, then `generated/*.jsonl`, then
`imported/*.jsonl`. A line that carries `review_status` is loaded only when it is `approved`.

Thirteen cartridges ship, for seven exams; four sections are open today (`catalog.LIVE`) and the rest are coming soon. Item counts are what `load_all` serves from the files in this
release (6,893 in total on 30 Nov 2026 (served: the serve gate withholds the rest), counted with `load_all`; 3,954 of them in the three open sections SAT Math, GRE Quant and GMAT Quant (GMAT Data Insights is coming soon, D15)); they move whenever content is added, so read the live number from
`GET /v1/cartridges` or the CMS coverage dashboard.

| Cartridge | Exam | Items | Answer formats |
|---|---|---|---|
| `sat_math` | SAT | 2,296 | multiple_choice · student_produced_response |
| `sat_rw` | SAT | 204 | multiple_choice_one |
| `act_math` | ACT | 802 | multiple_choice |
| `act_english` (English and Reading) | ACT | 150 | multiple_choice_one |
| `act_science` | ACT | 165 | multiple_choice |
| `gre_quant` | GRE | 1,832 | quantitative_comparison · multiple_choice_one · multiple_choice_multi · numeric_entry |
| `gre_verbal` | GRE | 171 | multiple_choice_one · multiple_choice_multi · multi_blank_choice · passage_select |
| `gmat_quant` | GMAT | 993 | multiple_choice_one |
| `gmat_verbal` | GMAT | 125 | multiple_choice_one |
| `gmat_di` (Data Insights) | GMAT | 338 | data_sufficiency · multiple_choice_one · multi_blank_choice |
| `lsat` (Logical Reasoning and Reading Comprehension) | LSAT | 592 | multiple_choice_one |
| `ielts_english` (Listening and Reading, Academic and General Training) | IELTS | 212 | multiple_choice_one · multiple_choice_multi · matching · text_completion · text_entry |
| `toefl_english` (Reading, Listening, Build a Sentence) | TOEFL | 180 | multiple_choice_one · word_completion · word_order |

> **Source.** Every item is original, written or generated for Prepzy in the style of each exam, or taken
> from a public dataset whose licence allows commercial use (`datasets.py` refuses the others). None is an
> official item of the College Board, ACT, ETS, GMAC, LSAC or the IELTS partners. Each cartridge's
> `source_note` states its sources.

**Live edits.** The files are the baseline, reviewed in git. A revision published in the CMS is an overlay
row (`content_published`) that replaces the file version of an item, or adds an item, in every running app
process without a restart (docs/48 section 4). `python -m prepzy_check.cms_content export --out <file>` writes
the overlays as JSONL so that a developer can fold them back into the files. An item that has been pulled
(`item_status`) stays in the file and is not served or graded.

## `cartridge.json`

```json
{
  "id": "sat_math",
  "name": "SAT Math (digital SAT)",
  "exam": "SAT",
  "version": "2026.11-ref1",
  "source_note": "where the questions come from and under what licence",
  "content_areas": ["Algebra", "Advanced Math", "Problem-Solving and Data Analysis",
                    "Geometry and Trigonometry"],
  "answer_formats": ["multiple_choice", "student_produced_response"],
  "skills": {
    "percentages": {"name": "Percentages", "content_area": "Problem-Solving and Data Analysis"}
  }
}
```

Every question's `content_area`, `skill` and `answer_format` must be declared here. The loader
rejects anything else with a message naming the file and line.

## A question (`questions.jsonl`, one per line, shown spread out here)

```json
{
  "id": "sat-psd-001",
  "content_area": "Problem-Solving and Data Analysis",
  "skill": "percentages",
  "answer_format": "multiple_choice",
  "question": "A jacket costs $40 after a 20% discount. What was its original price?",
  "choices": {"A": "$32", "B": "$48", "C": "$50", "D": "$60"},
  "answer": {"choice": "C"},

  "givens": ["0.8*P = 40"],
  "key_values": {"P": 50},
  "aliases": {"P": ["p"]},

  "solution": ["Let P be the original price.", "After 20% off, the price is 0.8P.",
               "0.8P = 40", "P = 40/0.8 = 50", "Answer: C"],
  "faster_method": "Backsolve: 20% off $50 is $50 - $10 = $40, so C.",

  "traps": [
    {"answer": "B", "error_type": "concept",
     "why": "The 20% was taken of the sale price ($40) instead of the original price.",
     "corrected_step": "0.8P = 40",
     "trap_values": [8]}
  ]
}
```

| Field | Required | Used for |
|---|---|---|
| `id`, `content_area`, `skill`, `answer_format`, `question`, `solution` | yes | identity, metrics by area, topic attribution, the explanation |
| `answer` | yes | `{"choice": "C"}`, `{"choices": ["A","C"]}` (select all), or `{"value": "5/12", "accept": ["0.4166", ".4167"]}` |
| `choices` | MC / QC | letters to text; a typed value equal to a choice counts as that choice |
| `givens` | no | the question as maths (SymPy syntax). The engine checks line 1 against it. |
| `key_values` | no | each unknown's value at the answer (`{"P": 50}`, `{"f(3)": 5}`). Any line using only these names must be true at them. **Set it only when the unknown has one value in all valid working.** For a quadratic with two roots, leave it out. |
| `aliases` | no | other names students use for an unknown. Only add names that cannot mean something else in this question. |
| `identity_lines` | no | `true` for "which expression is equivalent to…?": every `A = B` line must hold for all x |
| `traps` | no | known wrong answers. `answer` is a letter or value; `error_type` is concept / slip / misread / strategy; `why`; `corrected_step`; optional `trap_values` (numbers that appear **only** on that wrong path) |
| `faster_method`, `tolerance`, `difficulty` | no | explanation; numeric tolerance (default exact); metadata |
| `task_type` | no | the specific exam task, narrower than the skill |
| `stimulus`, `set_id`, `set_pos` | no | a passage, table, chart data or recording shared by a set of questions that are served together, and the question's position in the set |
| `evidence`, `key_check` | no | machine-checkable support for the key of a verbal or data item (supporting spans, computed values); validated by the content audit and by the CMS on every save |
| `provenance` | no | where the item came from (author kind, source, licence, generation job) |

### Writing good traps and key values

- A `trap_value` must never appear in valid working. For example, `1.25` (a trap for
  "125%") also appeared in the correct shortcut `80 × 1.25 = 100`. That pointed at the wrong
  line, which is why trap locations are "take another look" by default.
- `key_values` names should be the letters students actually use (`x`, `P`, `d`, `k`). A wrong
  alias can turn a student's different, valid choice of variable into a false "proof".
- Run `python -m pytest tests/test_cartridges.py` and `python -m prepzy_check.tools content-audit` after
  editing: the first loads every cartridge, the second must report zero errors (CI enforces both).

## How search works

`Cartridge.search(text)` ranks questions by TF-IDF cosine over words and numbers in the question
text. Numbers count twice, because two questions with the same words and different numbers are
different questions. `best_match` returns a question only if:

- its score is at least 0.6 (`Policy.match_threshold`); and
- it leads the runner-up by at least 0.1.

A wrong match would check the student against the wrong answer key, which is worse than no
match. With no match, the working is still checked by the engine, without a key. Usually that
gives `needs_review` unless every line is proven.

The rule to keep, whatever sits behind `search`: an ambiguous match is no match.

## Adding an exam

1. Make a folder under `cartridges/` and write `cartridge.json` with its areas, skills and formats.
   If you need a new answer format, add it to `ANSWER_FORMATS` in `cartridge.py` and handle it
   in `answers.check_answer`.
2. Write `questions.jsonl`, or a builder that writes `generated/*.jsonl`.
3. Restart. `load_all()` picks up every folder that has a `cartridge.json`.
4. An exam that students can choose also needs its entry in `content/exam_specs.json`, its mock format in
   `mocks.py`, and its place in the app's exam list and the public site (`site_content.py`).
