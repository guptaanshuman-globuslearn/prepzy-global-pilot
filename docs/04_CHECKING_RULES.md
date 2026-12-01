# 04 · How a verdict is decided

Status: current for v0.19.1. All of this is in `src/prepzy_check/checker.py` (`_decide`) and
`key_check.py`. This page describes the rules for a check of written working; the code is short enough to
read alongside it. Answers given on screen in practice and mocks are graded against the same key by `practice.grade`,
with the format rules in the table below; a wrong choice is diagnosed by the trap it matches.

## The sources of evidence

| Source | What it proves | Strength |
|---|---|---|
| **Engine transition** (`engine/pipeline/verifier.py`) | Line N does not follow from line N−1. Shown with a number that makes one line true and the other false. | Proof |
| **Engine arithmetic** (`arithmetic.py`) and `check_numeric` | A pure calculation is false (`7 × 8 = 54`) | Proof |
| **Question givens** (engine, from the cartridge's `givens`) | Line 1 contradicts the question (`0.8P = 42` when the question is `0.8P = 40`) | Proof |
| **Key values** (`check_key_values`) | A line using the unknowns is false at the answer (`d = 12 + 5` when d = 13) | Proof |
| **Identity** (`check_identities`) | A claimed equivalent expression differs for some x (`x² − 9 = (x − 3)²` at x = 0) | Proof |
| **Final answer vs key** (`answers.check_answer`) | The final answer is wrong | Proof that the *answer* is wrong, not where the working went wrong |
| **Known trap** (`trap_location`) | The wrong answer matches a curated mistake, and a marker number first appears on line N | Strong hint, **not a proof** |
| **Engine suspicion** (released by the engine as `suspected_error`) | Probably wrong, but it depends on a convention (a dropped root, a domain) | Not a proof |
| **The model** (step judge, when one is configured) | Its opinion of lines the engine could not prove | Not a proof |

Lines can also be **proven true**: by the engine, by holding at the key values, or by being
true arithmetic. Proven-true lines are what let a later finding count as the *first* mistake.

## The decision table (`_decide`), in order

1. **Reading doubtful.** If a photo line read below 0.70 confidence decides the result:
   `confirm_reading`. The student confirms first; misreading is never blamed on them.
2. **Any proof of a wrong line:** `incorrect`, at the **earliest** proven line, `basis=proof`.
   - The engine's own released errors count.
   - An engine error it held back only because earlier lines were unproven counts too, if
     every earlier maths line is proven true by the engine or the key. Then it is the first.
   - **Exception:** a line that holds at the key values is never called wrong. The key encodes
     the question's conventions (lengths are positive, angles are in degrees). The engine's
     general rules do not know them.
3. **Final answer wrong, no line proven:** `incorrect`. Locate the step, best first:
   1. a known trap whose marker value appears: `known_trap` if `Policy.release_trap_location`,
      else `look_again` (default);
   2. the engine's suspected line: `look_again`;
   3. if every maths line before the answer is proven true, the answer line itself:
      `look_again` (a choice left out, or the wrong quantity reported);
   4. otherwise no location. The verdict stands; the tutor starts from the question.
4. **Final answer right:** `correct`.
5. **Question not in the cartridge (no key):** `correct` if the engine proved every line; else
   `needs_review`, with the engine's suspected line as `look_again` if it has one.
6. **No final answer found:** `no_answer`.

A model can only ever add to step 3.2 or step 5, and only as `look_again`. Nothing a model says
can create a `proof` or change the final-answer comparison. `tests/test_red_team.py` checks
this with a model that calls everything wrong, and one that calls everything right.

## Finding the final answer (`answers.find_answer`)

From the bottom up:

- **Answer lines:** `Answer: C`, `ans = 50`, `(B)`, `A, C`, `Final answer: 5/12`, `∴ 12`.
- **Otherwise the last line's right side**, if it is a number:
  - If the left side names a quantity (`P = 50`, `cos A = 4/5`, `60*4 = 240`), it is the answer.
  - If not (`4k = 80`, `3x + 5 = 20`), it is *tentative*. It counts only if its value is one the
    question knows: the key, an accepted form, a choice value or a trap. So restating the
    question is not mistaken for an answer.

## Answer formats

| Format | Used by | Correct when |
|---|---|---|
| `multiple_choice`, `multiple_choice_one` | every exam | The letter matches, or a value equals the correct choice's value (`P = 50` matches "$50") |
| `multiple_choice_multi` | GRE, IELTS | The set of letters is exactly the correct set (`A, B, C, D`) |
| `quantitative_comparison` | GRE | A / B / C / D, with GRE's fixed meanings (`answers.QC_MEANING`) |
| `student_produced_response` | SAT | The value equals the key exactly (`5/12`), or an `accept` form (`.4167`) |
| `numeric_entry` | GRE | Same as above. Set `tolerance` for rounded answers. |
| `data_sufficiency` | GMAT Data Insights | The letter matches the key, which `ds.py` computes by deciding each statement's sufficiency in code |
| `multi_blank_choice`, `passage_select` | GRE Verbal, GMAT Data Insights | Every blank or part matches the key; the selected sentence is the keyed one |
| `matching`, `text_completion`, `text_entry` | IELTS | Every pair matches; the text equals the key or an accepted form after normalisation |
| `word_completion`, `word_order` | TOEFL | Every completed word matches; the tiles are in the keyed order |

A check of written working (`answers.check_answer`) handles the first five formats; the others are answered on
screen and graded by `practice.grade`. The
full list is `ANSWER_FORMATS` in `cartridge.py`.

Values are compared with SymPy, so `14π`, `14*pi` and `14 pi` are equal, as are `3/4`, `0.75`
and `.75`. Written decimals that are a rounding of the exact value are accepted in arithmetic
lines (`5/12 = 0.4167`).

## Shortcuts are valid working

Backsolving, plugging in numbers and estimation count as valid working, because each is either true
arithmetic or a correct answer:

| Shortcut | Example | Why it passes |
|---|---|---|
| Backsolving | `50 - 0.2*50 = 40` · `Answer: C` | A true calculation, and the answer matches the key |
| Plugging in | `2^2 = 4` · `0.5^2 = 0.25` · `Answer: D` (QC) | True lines; QC answer matches |
| Estimation | `10*3.14 = 31.4` · `Answer: A` | Accepted as a rounding; answer matches |
| Recognising a pattern | `5, 12, 13 is a Pythagorean triple` · `Answer: A` | Prose can't be proven, so it can't be wrong; the answer matches |

`tests/test_checker.py` includes backsolving; none of these shortcuts is flagged.

## Error types

The engine's labels (sign, arithmetic, algebraic, …) map to four student-facing types in
`checker.ERROR_TYPE_MAP`:

- **slip**: sign, arithmetic, dropped term
- **misread**: copying
- **concept**: algebraic, wrong formula, conceptual, units
- **strategy**: incomplete

Key-value and identity proofs are labelled `concept` (the setup is wrong) unless a trap on the
same line says otherwise; false arithmetic is `slip`. The engine's finer label is kept in
`first_wrong_step.engine_error_type`.

## Topic attribution

The skill comes from the cartridge question that was matched, never from a model. Attribution
accuracy is therefore question-matching accuracy; the release benchmark reports it per slice for
off-bank questions.
